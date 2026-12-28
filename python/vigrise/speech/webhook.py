"""Verification of webhooks sent by the Speech API, which follow Standard Webhooks: HMAC-SHA256 over
`<id>.<timestamp>.<body>` with the base64 decoded secret, sent as space-separated `v1,<base64>` entries."""

from datetime import datetime
from typing import Mapping, Optional, Union

from .._common.webhook import SECRET_PREFIX, header, parse_body, verify_signature
from .errors import SpeechError
from .dto import Job, WebhookEvent


class WebhookVerificationError(SpeechError):
  """A webhook was refused; `reason` is one of headers, timestamp, secret, signature or payload."""

  def __init__(self, reason: str, message: str):
    super().__init__(message)
    self.reason = reason


def verify_webhook_signature(
  secret: str,
  headers: Mapping[str, str],
  raw_body: Union[str, bytes],
  tolerance: float = 300,
  now: Optional[datetime] = None,
) -> None:
  """Checks the signature headers of a webhook against the raw body; `tolerance` is in seconds."""
  verify_signature(secret, headers, raw_body, tolerance, now, WebhookVerificationError)


def verify_webhook(
  secret: str,
  headers: Mapping[str, str],
  raw_body: Union[str, bytes],
  tolerance: float = 300,
  now: Optional[datetime] = None,
) -> WebhookEvent:
  """Verifies a webhook and parses its event. `raw_body` is the request body as received, before any JSON parsing."""
  verify_webhook_signature(secret, headers, raw_body, tolerance, now)
  kind, timestamp, data = parse_body(raw_body, WebhookVerificationError)
  try:
    job = Job.from_dict(data)
  except (ValueError, KeyError, TypeError) as error:
    raise WebhookVerificationError(
      "payload", f"the webhook body is not an event: {error}"
    ) from None
  return WebhookEvent(
    id=header(headers, "webhook-id", WebhookVerificationError),
    type=kind,
    timestamp=timestamp,
    data=job,
  )


__all__ = [
  "SECRET_PREFIX",
  "WebhookVerificationError",
  "verify_webhook",
  "verify_webhook_signature",
]
