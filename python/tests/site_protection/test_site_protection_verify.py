import json
import os
import subprocess
import sys
import threading
import time
from datetime import timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from vigrise.auth import Credentials
from vigrise.site_protection import (
  CaptchaUnavailable,
  SiteProtectionClient,
  averify_captcha,
  verify_captcha,
)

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


def _trickled_headers(handler):
  for byte in b"HTTP/1.0 200 OK\r\ncontent-length: 2\r\n\r\n{}":
    handler.wfile.write(bytes([byte]))
    time.sleep(0.1)


def _late_headers_and_body(handler):
  """Each pause stays inside the timeout of one read; together they exceed it."""
  body = json.dumps(NOTHING["body"]).encode()
  time.sleep(0.3)
  handler.wfile.write(b"HTTP/1.0 200 OK\r\ncontent-length: %d\r\n\r\n" % len(body))
  time.sleep(0.3)
  handler.wfile.write(body)


@pytest.fixture(params=[_trickled_headers, _late_headers_and_body], ids=["headers", "late"])
def slow_server(request):
  answer = request.param

  class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
      self.rfile.read(int(self.headers["content-length"]))
      try:
        answer(self)
      except OSError:
        pass

    def log_message(self, *args):
      pass

  server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
  server.daemon_threads = True
  server.block_on_close = False
  threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
  yield f"http://127.0.0.1:{server.server_port}"
  server.shutdown()
  server.server_close()


async def test_the_timeout_bounds_the_whole_of_each_attempt(slow_server, verify):
  before = set(threading.enumerate())
  started = time.monotonic()
  with pytest.raises(CaptchaUnavailable) as raised:
    await verify(SECRET, "token", endpoint=slow_server, timeout=0.4)
  assert time.monotonic() - started < 1.15
  assert str(raised.value) == "the captcha service did not answer in time"
  assert raised.value.__context__ is None
  left = [thread for thread in set(threading.enumerate()) - before if "captcha" in thread.name]
  assert left == []


def test_an_error_of_a_transport_reaches_the_caller():
  def handler(request):
    raise RuntimeError("broken transport")

  with pytest.raises(RuntimeError, match="broken transport"):
    verify_captcha(SECRET, "token", transport=httpx.MockTransport(handler))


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


def test_the_address_comes_from_the_argument_then_the_service_then_the_shared_variable(monkeypatch):
  asked = []

  def handler(request):
    asked.append(request.url.host)
    return httpx.Response(200, json=NOTHING["body"])

  def call(endpoint=None):
    verify_captcha(SECRET, "token", endpoint=endpoint, transport=httpx.MockTransport(handler))
    client = SiteProtectionClient(endpoint, Credentials("VGAKTEST", "secret"))
    return asked.pop(), client._sender.endpoint

  monkeypatch.setenv("VIGRISE_ENDPOINT_URL_SITE_PROTECTION", "https://service.test/")
  monkeypatch.setenv("VIGRISE_ENDPOINT_URL", "https://shared.test")
  assert call("https://given.test") == ("given.test", "https://given.test")
  assert call() == ("service.test", "https://service.test")
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL_SITE_PROTECTION")
  assert call() == ("shared.test", "https://shared.test")
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL")
  default = "site-protection-api.vigrise.com"
  assert call() == (default, f"https://{default}")


# A process of its own, where no earlier call has prepared anything.
_COLD = """
import json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from vigrise.site_protection import CaptchaUnavailable, verify_captcha

class Handler(BaseHTTPRequestHandler):
  def do_POST(self):
    self.rfile.read(int(self.headers["content-length"]))
    body = json.dumps({"success": False, "error-codes": []}).encode()
    self.send_response(200)
    self.send_header("content-length", str(len(body)))
    self.end_headers()
    self.wfile.write(body)

  def log_message(self, *args):
    pass

class Server(ThreadingHTTPServer):
  daemon_threads = True
  block_on_close = False
  request_queue_size = 512

server = Server(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}"
"""


def _run_cold(script):
  root = str(Path(__file__).parents[2])
  env = {**os.environ, "PYTHONPATH": root, "NO_PROXY": "*", "PYTHONDONTWRITEBYTECODE": "1"}
  return subprocess.run(
    [sys.executable, "-c", _COLD + script], env=env, capture_output=True, text=True, timeout=60
  )


def test_many_first_calls_at_once_all_get_an_answer():
  process = _run_cold("""
outcomes = []
gate = threading.Barrier(100)

def call():
  gate.wait()
  try:
    outcomes.append(verify_captcha("sps_x", "token", endpoint=url).success)
  except CaptchaUnavailable as error:
    outcomes.append(str(error))

calls = [threading.Thread(target=call) for _ in range(100)]
for thread in calls:
  thread.start()
for thread in calls:
  thread.join()
time.sleep(0.3)
left = sum("captcha" in thread.name for thread in threading.enumerate())
print(outcomes.count(False), left)
""")
  assert (process.returncode, process.stdout) == (0, "100 0\n"), process.stderr[-2000:]


@pytest.mark.skipif(not hasattr(os, "fork"), reason="needs fork")
def test_a_child_forked_during_a_first_call_can_verify():
  process = _run_cold("""
import os, signal, httpx

build, building = httpx.create_ssl_context, threading.Event()

def slow_build(*args, **kwargs):
  building.set()
  time.sleep(0.5)
  return build(*args, **kwargs)

httpx.create_ssl_context = slow_build
first = threading.Thread(target=verify_captcha, args=("sps_x", "token"), kwargs={"endpoint": url})
first.start()
building.wait()
child = os.fork()
if child == 0:
  signal.alarm(10)
  httpx.create_ssl_context = build
  # The server thread stays with the parent, which serves the child too.
  os._exit(0 if not verify_captcha("sps_x", "token", endpoint=url).success else 1)
_, status = os.waitpid(child, 0)
first.join()
print(status)
""")
  assert (process.returncode, process.stdout) == (0, "0\n"), process.stderr[-2000:]


async def test_a_transport_of_the_caller_stays_open(verify):
  closed = []

  class Transport(httpx.BaseTransport, httpx.AsyncBaseTransport):
    def handle_request(self, http_request):
      return httpx.Response(200, json=NOTHING["body"])

    async def handle_async_request(self, http_request):
      return self.handle_request(http_request)

    def close(self):
      closed.append("close")

    async def aclose(self):
      closed.append("aclose")

  transport = Transport()
  for _ in range(2):
    await verify(SECRET, "token", transport=transport)
  assert closed == []
