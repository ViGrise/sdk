from typing import Any, Dict, Optional

from .._common.envelope import excerpt, parse_error_envelope


class SiteProtectionError(Exception):
  """Base of every error the management client raises."""


class SiteProtectionServiceError(SiteProtectionError):
  """The service answered with an error envelope, such as `LimitExceeded`."""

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


class SiteProtectionTransportError(SiteProtectionError):
  """The request could not be sent, or the answer could not be read."""


class SiteProtectionSigningError(SiteProtectionError):
  """The request could not be signed."""


def error_from_response(status: int, body: bytes) -> SiteProtectionServiceError:
  """The error an error response carries: `{"error": {"code", "message", ...}}`, or the status when the body is not that envelope."""
  envelope = parse_error_envelope(body)
  if envelope is not None:
    return SiteProtectionServiceError(
      status,
      envelope.code or "UnknownError",
      envelope.message,
      envelope.resource_id,
      envelope.details,
    )
  return SiteProtectionServiceError(status, "UnknownError", excerpt(body))
