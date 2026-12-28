import base64
import hashlib
import hmac
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from vigrise.status_pages import (
  ComponentStatus,
  IncidentEventData,
  MaintenanceEventData,
  MaintenanceState,
  StatusPagesError,
  SubscriptionConfirmData,
  WebhookVerificationError,
  verify_webhook,
)

SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
NOW = datetime(2026, 12, 29, 10, 0, 1, tzinfo=timezone.utc)
MESSAGES = json.loads(
  (Path(__file__).parents[3] / "test-vectors" / "status-pages" / "messages.json").read_text()
)["messages"]


def signed_headers(body):
  timestamp = int(NOW.timestamp())
  key = base64.b64decode(SECRET[len("whsec_") :])
  mac = hmac.new(key, f"evt_1.{timestamp}.{body}".encode(), hashlib.sha256).digest()
  return {
    "Webhook-Id": "evt_1",
    "Webhook-Timestamp": str(timestamp),
    "Webhook-Signature": "v1," + base64.b64encode(mac).decode(),
  }


@pytest.mark.parametrize("message", MESSAGES, ids=lambda message: message["type"])
def test_every_message_type_has_its_typed_data(message):
  body = json.dumps(message)
  event = verify_webhook(SECRET, signed_headers(body), body, now=NOW)
  assert (event.id, event.type) == ("evt_1", message["type"])
  assert event.timestamp == datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
  data = event.data
  if event.type == "subscription.confirm":
    assert isinstance(data, SubscriptionConfirmData)
    assert data.confirm_url == message["data"]["confirm_url"]
  elif event.type.startswith("incident."):
    assert isinstance(data, IncidentEventData)
    assert data.page.name == "Acme"
    assert data.incident.components[0].status == ComponentStatus.PARTIAL_OUTAGE
    assert data.incident.updates[0].body == "Looking"
  elif event.type.startswith("maintenance."):
    assert isinstance(data, MaintenanceEventData)
    assert data.maintenance.state == MaintenanceState.SCHEDULED
    assert data.maintenance.components[0].name == "API"
  else:
    assert data == message["data"]


@pytest.mark.parametrize("message", MESSAGES, ids=lambda message: message["type"])
def test_repr_holds_no_link_that_carries_a_token(message):
  data = dict(message["data"])
  for name in ("confirm_url", "unsubscribe_url"):
    if name in data or message["type"] == "component.added_later":
      data[name] = "https://acme.pages.test/subscriptions/t0ken"
  body = json.dumps({**message, "data": data})
  event = verify_webhook(SECRET, signed_headers(body), body, now=NOW)
  assert "t0ken" not in repr(event)
  assert "t0ken" not in repr(event.data) or isinstance(event.data, dict)


def test_a_changed_body_is_refused_with_an_error_of_this_client():
  body = json.dumps(MESSAGES[1])
  with pytest.raises(WebhookVerificationError) as raised:
    verify_webhook(SECRET, signed_headers(body), body.replace("inc_1", "inc_2"), now=NOW)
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
