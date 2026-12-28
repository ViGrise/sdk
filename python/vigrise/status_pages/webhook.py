"""Verification of webhooks sent by ViGrise Status Pages, which follow Standard Webhooks: HMAC-SHA256
over `<id>.<timestamp>.<body>` with the base64 decoded secret, sent as space-separated `v1,<base64>`
entries."""

from datetime import datetime
from typing import Mapping, Optional, Union

from .._common.webhook import SECRET_PREFIX, header, parse_body, verify_signature
from .dto import IncidentEventData, MaintenanceEventData, SubscriptionConfirmData, WebhookEvent
from .errors import StatusPagesError


class WebhookVerificationError(StatusPagesError):
  """A webhook was refused; `reason` is one of headers, timestamp, secret, signature or payload."""

  def __init__(self, reason: str, message: str):
    super().__init__(message)
    self.reason = reason


_INCIDENT_TYPES = ("incident.created", "incident.updated", "incident.resolved")
_MAINTENANCE_TYPES = tuple(
  f"maintenance.{step}" for step in ("scheduled", "started", "updated", "completed", "cancelled")
)
_DATA = {
  "subscription.confirm": SubscriptionConfirmData,
  **{kind: IncidentEventData for kind in _INCIDENT_TYPES},
  **{kind: MaintenanceEventData for kind in _MAINTENANCE_TYPES},
}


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
  event_id = header(headers, "webhook-id", WebhookVerificationError)
  if kind in _DATA:
    try:
      data = _DATA[kind].from_dict(data)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
      raise WebhookVerificationError(
        "payload", f"the webhook body is not an event: {error}"
      ) from None
  return WebhookEvent(id=event_id, type=kind, timestamp=timestamp, data=data)


__all__ = [
  "SECRET_PREFIX",
  "WebhookVerificationError",
  "verify_webhook",
  "verify_webhook_signature",
]
