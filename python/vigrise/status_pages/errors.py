from typing import Any, Dict, Optional

from .._common.envelope import parse_error_envelope


class StatusPagesError(Exception):
  """Base of every error the Status Pages client raises."""


class StatusPagesServiceError(StatusPagesError):
  """The service answered with an error envelope, such as `SlugTaken`."""

  def __init__(
    self,
    status: int,
    code: str,
    message: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
  ):
    super().__init__(f"{code} ({status}): {message}")
    self.status = status
    self.code = code
    self.message = message
    # The resource an answer refers to.
    self.resource_id = resource_id
    # The other fields of the envelope, such as `quota` on limit refusals.
    self.details = details or {}


class StatusPagesTransportError(StatusPagesError):
  """The request could not be sent, or the answer could not be read."""


class StatusPagesSigningError(StatusPagesError):
  """The request could not be signed."""


def error_from_response(status: int, body: bytes) -> StatusPagesServiceError:
  """The error an error response carries: `{"error": {"code", "message", ...}}`, or the status when the body is not that envelope."""
  envelope = parse_error_envelope(body)
  if envelope is not None:
    return StatusPagesServiceError(
      status,
      envelope.code or "UnknownError",
      envelope.message,
      envelope.resource_id,
      envelope.details,
    )
  return StatusPagesServiceError(status, "UnknownError", body.decode("utf-8", "replace"))
