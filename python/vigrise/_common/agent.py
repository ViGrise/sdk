"""How the SDK names itself on the wire."""

import urllib.request
from importlib.metadata import PackageNotFoundError, version
from typing import Mapping

try:
  _VERSION = version("vigrise")
except PackageNotFoundError:  # A source tree on the path, without an installed distribution.
  _VERSION = "unknown"

USER_AGENT = f"vigrise-sdk-python/{_VERSION}"

# The default headers of every `httpx` client the SDK creates.
HEADERS = {"user-agent": USER_AGENT}


def urllib_request(
  url: str, *, data: bytes, headers: Mapping[str, str], method: str
) -> urllib.request.Request:
  """Builds every request sent with `urllib`; it names the SDK unless the headers name an agent."""
  if not any(name.lower() == "user-agent" for name in headers):
    headers = {**headers, **HEADERS}
  return urllib.request.Request(url, data=data, headers=dict(headers), method=method)
