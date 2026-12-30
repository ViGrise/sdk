import asyncio
import json
import threading
import time
from datetime import timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from vigrise.site_protection import CaptchaUnavailable, averify_captcha, verify_captcha

VECTORS = json.loads(
  (Path(__file__).parents[3] / "test-vectors" / "site-protection" / "verify.json").read_text()
)
SECRET = VECTORS["secret"]
NOTHING = {"status": 200, "body": {"success": False, "error-codes": []}}


@pytest.fixture
def fake():
  """Starts a server that answers as the replies say, repeating the last one."""
  servers = []

  def start(replies):
    seen = []

    class Handler(BaseHTTPRequestHandler):
      def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        seen.append((self.path, self.headers, body))
        reply = replies[min(len(seen), len(replies)) - 1]
        if reply.get("drop"):
          return
        if reply.get("slow"):
          time.sleep(3)
          return
        payload = (reply["text"] if "text" in reply else json.dumps(reply["body"])).encode()
        self.send_response(reply["status"])
        if "location" in reply:
          self.send_header("location", reply["location"])
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

      def log_message(self, *args):
        pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.block_on_close = False
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    servers.append(server)
    return f"http://127.0.0.1:{server.server_port}", seen

  yield start
  for server in servers:
    server.shutdown()
    server.server_close()


@pytest.fixture(params=["sync", "async"])
def verify(request):
  async def call(secret, response, **options):
    if request.param == "async":
      return await averify_captcha(secret, response, **options)
    return verify_captcha(secret, response, **options)

  return call


def as_vector(answer):
  if not answer.success:
    assert not answer
    return {"success": False, "error_codes": answer.error_codes}
  assert answer
  solved = answer.challenge_ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
  return {
    "success": True,
    "challenge_ts": solved,
    "hostname": answer.hostname,
    "action": answer.action,
    "cdata": answer.cdata,
  }


@pytest.mark.parametrize("case", VECTORS["cases"], ids=[case["name"] for case in VECTORS["cases"]])
async def test_a_shared_vector(fake, verify, case):
  url, seen = fake(case["replies"])
  expected = case.get("expected", {})
  try:
    answer = await verify(
      SECRET,
      case["response"],
      remote_ip=case.get("remote_ip"),
      idempotency_key=case.get("idempotency_key"),
      expected_action=expected.get("action"),
      expected_hostname=expected.get("hostname"),
      endpoint=url,
      timeout=0.4,
    )
    outcome = as_vector(answer)
  except CaptchaUnavailable as error:
    # A chained error would carry the request, which holds the secret.
    assert error.__cause__ is None and error.__context__ is None
    assert SECRET not in f"{error} {error!r}"
    outcome = {"unavailable": True}
    if error.status is not None:
      outcome["status"] = error.status
  assert outcome == case["result"]
  assert len(seen) == case["requests"]
  if not seen:
    return
  path, headers, first = seen[0]
  assert path == "/v1/captcha/siteverify"
  assert "authorization" not in headers
  key = first["idempotency_key"]
  if case.get("idempotency_key"):
    assert key == case["idempotency_key"]
  else:
    assert 16 <= len(key) <= 128 and key.isprintable() and key.isascii() and " " not in key
  body = {"secret": SECRET, "response": case["response"], "idempotency_key": key}
  if "remote_ip" in case:
    body["remoteip"] = case["remote_ip"]
  assert [request[2] for request in seen] == [body] * len(seen)


async def test_each_call_makes_a_key_of_its_own(fake, verify):
  url, seen = fake([NOTHING])
  for _ in range(2):
    await verify(SECRET, "token", endpoint=url)
  assert seen[0][2]["idempotency_key"] != seen[1][2]["idempotency_key"]


async def test_an_attempt_waits_two_seconds_by_default(fake, verify):
  url, seen = fake([{"slow": True}, NOTHING])
  started = time.monotonic()
  await verify(SECRET, "token", endpoint=url)
  assert 1.9 < time.monotonic() - started < 2.9
  assert len(seen) == 2


async def test_the_timeout_bounds_an_answer_that_trickles(verify):
  """A server that sends a byte now and then stays inside each read timeout."""
  listener = await asyncio.get_running_loop().run_in_executor(None, _trickle)
  started = time.monotonic()
  with pytest.raises(CaptchaUnavailable):
    await verify(SECRET, "token", endpoint=listener.url, timeout=0.4)
  assert time.monotonic() - started < 1.5
  listener.shutdown()
  listener.server_close()


def _trickle():
  class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
      self.rfile.read(int(self.headers["content-length"]))
      self.send_response(200)
      self.send_header("content-length", "100")
      self.end_headers()
      try:
        for _ in range(100):
          self.wfile.write(b" ")
          time.sleep(0.1)
      except OSError:
        pass

    def log_message(self, *args):
      pass

  server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
  server.daemon_threads = True
  server.block_on_close = False
  server.url = f"http://127.0.0.1:{server.server_port}"
  threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
  return server


def test_the_default_host_and_no_call_for_an_empty_response(monkeypatch):
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL", raising=False)
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL_SITE_PROTECTION", raising=False)
  urls = []

  def handler(request):
    urls.append(str(request.url))
    return httpx.Response(200, json=NOTHING["body"])

  transport = httpx.MockTransport(handler)
  assert verify_captcha(SECRET, None, transport=transport).error_codes == ["missing-input-response"]
  assert urls == []
  verify_captcha(SECRET, "token", transport=transport)
  assert urls == ["https://site-protection-api.vigrise.com/v1/captcha/siteverify"]
