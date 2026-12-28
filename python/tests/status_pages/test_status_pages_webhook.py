import base64
import hashlib
import hmac
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from vigrise.status_pages import StatusPagesError, WebhookVerificationError, verify_webhook

SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
BODY = json.dumps(
  {"type": "incident.created", "timestamp": "2026-12-29T10:00:00Z", "data": {"id": "inc_1"}}
)
NOW = datetime(2026, 12, 29, 10, 0, 1, tzinfo=timezone.utc)


def signed_headers():
  timestamp = int(NOW.timestamp())
  key = base64.b64decode(SECRET[len("whsec_") :])
  mac = hmac.new(key, f"evt_1.{timestamp}.{BODY}".encode(), hashlib.sha256).digest()
  return {
    "Webhook-Id": "evt_1",
    "Webhook-Timestamp": str(timestamp),
    "Webhook-Signature": "v1," + base64.b64encode(mac).decode(),
  }


def test_a_verified_webhook_becomes_an_event():
  event = verify_webhook(SECRET, signed_headers(), BODY, now=NOW)
  assert (event.id, event.type, event.data) == ("evt_1", "incident.created", {"id": "inc_1"})
  assert event.timestamp == datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)


def test_a_changed_body_is_refused_with_an_error_of_this_client():
  with pytest.raises(WebhookVerificationError) as raised:
    verify_webhook(SECRET, signed_headers(), BODY.replace("inc_1", "inc_2"), now=NOW)
  assert raised.value.reason == "signature"
  assert isinstance(raised.value, StatusPagesError)


def test_webhook_verification_needs_no_httpx():
  root = str(Path(__file__).parents[2])
  code = (
    "import sys; sys.modules['httpx'] = None\nfrom vigrise.status_pages import verify_webhook\n"
  )
  result = subprocess.run(
    [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {root!r})\n" + code],
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
