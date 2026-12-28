"""Verification of Standard Webhooks signatures: HMAC-SHA256 over `<id>.<timestamp>.<body>` with the
base64 decoded secret, sent as space-separated `v1,<base64>` entries."""

import base64
import binascii
import hmac
import json
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Callable, Mapping, Optional, Tuple, Union

from ..auth.sts import parse_timestamp

SECRET_PREFIX = "whsec_"


# Builds the error a service raises from the reason and the message.
Refuse = Callable[[str, str], Exception]


def header(headers: Mapping[str, str], name: str, refuse: Refuse) -> str:
  for key, value in headers.items():
    if key.lower() == name:
      if value:
        return value
  raise refuse("headers", f"the {name} header is missing")


def verify_signature(
  secret: str,
  headers: Mapping[str, str],
  raw_body: Union[str, bytes],
  tolerance: float,
  now: Optional[datetime],
  refuse: Refuse,
) -> None:
  """Checks the signature headers of a webhook against the raw body; `tolerance` is in seconds."""
  webhook_id = header(headers, "webhook-id", refuse)
  timestamp = header(headers, "webhook-timestamp", refuse)
  signatures = header(headers, "webhook-signature", refuse)
  try:
    seconds = int(timestamp)
  except ValueError:
    raise refuse("timestamp", "the webhook timestamp is not a number") from None
  current = (now or datetime.now(timezone.utc)).timestamp()
  if abs(int(current) - seconds) > tolerance:
    raise refuse("timestamp", "the webhook timestamp is outside the tolerance")
  encoded = secret[len(SECRET_PREFIX) :] if secret.startswith(SECRET_PREFIX) else secret
  try:
    key = base64.b64decode(encoded, validate=True)
  except (binascii.Error, ValueError):
    raise refuse("secret", "the webhook secret is not base64") from None
  body = raw_body.encode() if isinstance(raw_body, str) else raw_body
  expected = hmac.new(key, f"{webhook_id}.{timestamp}.".encode() + body, sha256).digest()
  matched = False
  for entry in signatures.split():
    if not entry.startswith("v1,"):
      continue
    try:
      candidate = base64.b64decode(entry[3:], validate=True)
    except (binascii.Error, ValueError):
      continue
    matched |= hmac.compare_digest(candidate, expected)
  if not matched:
    raise refuse("signature", "no webhook signature matches")


def parse_body(raw_body: Union[str, bytes], refuse: Refuse) -> Tuple[str, datetime, Any]:
  """The type, time and data of a webhook whose signature was checked."""
  try:
    body = json.loads(raw_body)
    return body["type"], parse_timestamp(body["timestamp"]), body["data"]
  except (ValueError, KeyError, TypeError, AttributeError) as error:
    raise refuse("payload", f"the webhook body is not an event: {error}") from None
