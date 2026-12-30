"""What every client sends as its name, and what it reports when a proxy in front of a service
refuses the request with a page of its own."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from vigrise.accounts import AsyncOAuth2Client, IdTokenVerifier, Jwks, OAuth2Client
from vigrise.auth import Credentials
from vigrise.auth.sts import assume_role
from vigrise.site_protection import (
  AsyncSiteProtectionClient,
  SiteProtectionClient,
  averify_captcha,
  verify_captcha,
)
from vigrise.speech import AsyncSpeechClient, SpeechClient
from vigrise.status_pages import AsyncStatusPagesClient, StatusPagesClient
from vigrise.storage import AsyncStorageClient, StorageClient

VERSION = re.search(
  r'^version = "([^"]+)"', (Path(__file__).parents[1] / "pyproject.toml").read_text(), re.M
)[1]
AGENT = f"vigrise-sdk-python/{VERSION}"
CREDENTIALS = Credentials("VGAKTEST", "secret")
# Longer than what an error quotes.
PAGE = "error code: 1010 " + "x" * 300
# An unsigned RS256 token, enough to make a verifier fetch the keys.
TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6ImsifQ.e30.c2ln"


@pytest.fixture
def proxy():
  """A server that refuses every request; yields its address and the agents it saw."""
  agents = []

  class Handler(BaseHTTPRequestHandler):
    def refuse(self):
      self.rfile.read(int(self.headers["content-length"] or 0))
      agents.append(self.headers["user-agent"])
      payload = PAGE.encode()
      self.send_response(403)
      self.send_header("content-type", "text/plain")
      self.send_header("content-length", str(len(payload)))
      self.end_headers()
      self.wfile.write(payload)

    do_GET = do_POST = refuse

    def log_message(self, *args):
      pass

  server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
  threading.Thread(target=server.serve_forever, daemon=True).start()
  yield f"http://127.0.0.1:{server.server_port}", agents
  server.shutdown()
  server.server_close()


def quoted(message):
  assert "403" in message
  assert PAGE[:200] in message
  assert PAGE[:201] not in message


def exchange(client_class, url):
  return client_class(url, "id", redirect_uri="http://app").exchange_code("code", "verifier")


SYNC = {
  "site protection": lambda url: SiteProtectionClient(url, CREDENTIALS).usage(),
  "captcha": lambda url: verify_captcha("sps_x", "token", endpoint=url),
  "speech": lambda url: SpeechClient(url, CREDENTIALS).list_voices(),
  "storage": lambda url: StorageClient(url, CREDENTIALS).list_buckets(),
  "status pages": lambda url: StatusPagesClient(url, CREDENTIALS).get_page("pg_1"),
  "role sessions": lambda url: assume_role("r", "web", endpoint=url, credentials=CREDENTIALS),
  "code exchange": lambda url: exchange(OAuth2Client, url),
  "signing keys": lambda url: IdTokenVerifier("i", "id", Jwks.remote(url)).verify(TOKEN),
}

ASYNC = {
  "site protection": lambda url: AsyncSiteProtectionClient(url, CREDENTIALS).usage(),
  "captcha": lambda url: averify_captcha("sps_x", "token", endpoint=url),
  "speech": lambda url: AsyncSpeechClient(url, CREDENTIALS).list_voices(),
  "storage": lambda url: AsyncStorageClient(url, CREDENTIALS).list_buckets(),
  "status pages": lambda url: AsyncStatusPagesClient(url, CREDENTIALS).get_page("pg_1"),
  "code exchange": lambda url: exchange(AsyncOAuth2Client, url),
  "signing keys": lambda url: IdTokenVerifier("i", "id", Jwks.remote(url)).averify(TOKEN),
}


@pytest.mark.parametrize("name", SYNC)
def test_a_client_names_the_sdk_and_quotes_an_answer_that_is_not_ours(proxy, name):
  url, agents = proxy
  with pytest.raises(Exception) as raised:
    SYNC[name](url)
  assert agents == [AGENT]
  if name == "captcha":
    assert "403" in str(raised.value) and PAGE[:20] not in str(raised.value)
  else:
    quoted(str(raised.value))


@pytest.mark.parametrize("name", ASYNC)
async def test_an_async_client_does_the_same(proxy, name):
  url, agents = proxy
  with pytest.raises(Exception) as raised:
    await ASYNC[name](url)
  assert agents == [AGENT]
  if name == "captcha":
    assert "403" in str(raised.value) and PAGE[:20] not in str(raised.value)
  else:
    quoted(str(raised.value))


@pytest.fixture
def answering():
  """Starts a server that answers every request with 400 and the body; returns its address."""
  servers = []

  def start(body):
    class Handler(BaseHTTPRequestHandler):
      def refuse(self):
        self.rfile.read(int(self.headers["content-length"] or 0))
        self.send_response(400)
        self.send_header("content-length", str(len(body.encode())))
        self.end_headers()
        self.wfile.write(body.encode())

      do_GET = do_POST = refuse

      def log_message(self, *args):
        pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    servers.append(server)
    return f"http://127.0.0.1:{server.server_port}"

  yield start
  for server in servers:
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("name", ["speech", "storage", "role sessions", "code exchange"])
def test_a_foreign_body_cannot_start_a_line_or_drive_a_terminal(answering, name):
  with pytest.raises(Exception) as raised:
    SYNC[name](answering("denied\r\nERROR forged\x1b[2J"))
  message = str(raised.value)
  assert "denied  ERROR forged [2J" in message
  assert message.isprintable(), repr(message)


@pytest.mark.parametrize(
  "body",
  [
    {"error": "invalid_grant", "error_description": "d" * 400},
    {"error": {"code": "AccessDenied", "message": "d" * 400}},
  ],
  ids=["accounts", "platform"],
)
def test_an_error_of_accounts_or_platform_is_quoted_in_full(answering, body):
  with pytest.raises(Exception) as raised:
    SYNC["code exchange"](answering(json.dumps(body)))
  assert "d" * 400 in str(raised.value)
