"""The error envelope of the service APIs: `{"error": {"code", "message", ...}}`."""

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class ErrorEnvelope:
  code: Optional[str]
  message: str
  # The resource an answer refers to.
  resource_id: Optional[str]
  # The fields besides `code`, `message` and `resource_id`.
  details: Dict[str, Any]


def parse_error_envelope(body: bytes) -> Optional[ErrorEnvelope]:
  """The envelope a response body carries; None when the body is not one."""
  try:
    envelope = json.loads(body).get("error")
  except (ValueError, AttributeError):
    return None
  if not isinstance(envelope, dict):
    return None
  details = dict(envelope)
  code = details.pop("code", None)
  message = details.pop("message", "")
  resource_id = details.pop("resource_id", None)
  return ErrorEnvelope(code if isinstance(code, str) else None, message, resource_id, details)


# The longest quote of a body that is not one of the services' own, in characters.
_QUOTED = 200

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def _is_ours(text: str) -> bool:
  """Whether a body is an error of Accounts (`{"error": "..."}`) or of Platform and the services
  (`{"error": {...}}`)."""
  try:
    error = json.loads(text).get("error")
  except (ValueError, AttributeError):
    return False
  return isinstance(error, (str, dict))


def excerpt(body: bytes) -> str:
  """An answer's body as an error quotes it, on one line: the whole of our own errors and the
  start of any other."""
  text = body.decode("utf-8", "replace").strip()
  return _CONTROL.sub(" ", text if _is_ours(text) else text[:_QUOTED])
