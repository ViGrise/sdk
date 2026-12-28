"""What every client sends as its name, and what it reports when a proxy in front of a service
refuses the request with a page of its own."""

import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from vigrise.accounts import AsyncOAuth2Client, IdTokenVerifier, Jwks, OAuth2Client
from vigrise.auth import Credentials
from vigrise.auth.sts import assume_role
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
  "speech": lambda url: SpeechClient(url, CREDENTIALS).list_voices(),
  "storage": lambda url: StorageClient(url, CREDENTIALS).list_buckets(),
  "status pages": lambda url: StatusPagesClient(url, CREDENTIALS).get_page("pg_1"),
  "role sessions": lambda url: assume_role("r", "web", endpoint=url, credentials=CREDENTIALS),
  "code exchange": lambda url: exchange(OAuth2Client, url),
  "signing keys": lambda url: IdTokenVerifier("i", "id", Jwks.remote(url)).verify(TOKEN),
}

ASYNC = {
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
  quoted(str(raised.value))


@pytest.mark.parametrize("name", ASYNC)
async def test_an_async_client_does_the_same(proxy, name):
  url, agents = proxy
  with pytest.raises(Exception) as raised:
    await ASYNC[name](url)
  assert agents == [AGENT]
  quoted(str(raised.value))
