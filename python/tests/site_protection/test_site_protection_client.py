import inspect
import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from vigrise.auth import Credentials
from vigrise.site_protection import (
  AsyncSiteProtectionClient,
  CaptchaMode,
  CaptchaOptions,
  SiteProtectionClient,
  SiteProtectionError,
  SiteProtectionServiceError,
  SiteProtectionTransportError,
)

VECTORS = json.loads(
  (Path(__file__).parents[3] / "test-vectors" / "site-protection" / "requests.json").read_text()
)
OBJECTS = VECTORS["objects"]
CREDENTIALS = Credentials("VGAKTEST", "secret")
HOSTS = ["shop.example"]

# The method of each vector and the arguments its request stands for.
CALLS = {
  "list_sites": ("list_sites", (), {"cursor": "a/b c", "limit": 10}),
  "create_site": (
    "create_site",
    ("Shop", HOSTS),
    {
      "development": True,
      "captcha": CaptchaOptions("non-interactive", ["background", "slider"], "strict", "refuse"),
      "idempotency_key": "key-1",
    },
  ),
  "create_site_again": ("create_site", ("Shop", HOSTS), {"idempotency_key": "key-1"}),
  "get_site": ("get_site", ("site/1",), {}),
  "update_site": (
    "update_site",
    ("site_1",),
    {"name": "Shop 2", "hostnames": HOSTS, "development": False},
  ),
  "update_captcha": (
    "update_captcha",
    ("site_1",),
    {"mode": CaptchaMode.INVISIBLE, "strictness": "relaxed", "at_high_risk": "challenge"},
  ),
  "default_types": ("update_captcha", ("site_1",), {"types": None}),
  "delete_site": ("delete_site", ("site_1",), {}),
  "rotate_secret": ("rotate_secret", ("site_1",), {"previous_expires_in": 0}),
  "rotate_secret_default": ("rotate_secret", ("site_1",), {}),
  "end_secret": ("end_secret", ("site_1", "sec_1"), {}),
  "statistics": ("statistics", ("site_1",), {"from_": date(2026, 12, 1), "to": date(2026, 12, 30)}),
  "audit_events": ("audit_events", ("site_1",), {"limit": 100}),
  "usage": ("usage", (), {}),
}


def answer(name, status):
  if name == "none":
    return httpx.Response(status)
  if name.startswith("list:"):
    body = {"items": [OBJECTS[name[5:]]], "next_cursor": VECTORS["next_cursor"]}
  else:
    body = OBJECTS[name]
  return httpx.Response(status, json=body)


@pytest.fixture(params=[SiteProtectionClient, AsyncSiteProtectionClient], ids=["sync", "async"])
def make_client(request):
  def build(handler):
    seen = []

    def record(http_request):
      seen.append(http_request)
      return handler(http_request)

    client = request.param(
      endpoint="https://sites.test", credentials=CREDENTIALS, transport=httpx.MockTransport(record)
    )
    return client, seen

  return build


async def call(client, name, /, *args, **kwargs):
  result = getattr(client, name)(*args, **kwargs)
  return await result if inspect.isawaitable(result) else result


async def test_every_shared_vector_is_sent_and_its_answer_read(make_client):
  replies = []
  client, seen = make_client(lambda request: replies[-1])
  answers = {}
  for case in VECTORS["requests"]:
    operation = case["operation"]
    method, args, kwargs = CALLS[operation]
    replies.append(answer(case["answer"], case["status"]))
    answers[operation] = await call(client, method, *args, **kwargs)
    request = seen[-1]
    sent = (request.method, request.url.raw_path.decode())
    assert sent == (case["method"], case["target"]), operation
    assert (json.loads(request.content) if request.content else None) == case["body"], operation
    assert request.headers.get("idempotency-key") == case.get("idempotency_key"), operation
    assert "/site-protection/" in request.headers["authorization"], operation

  site = answers["get_site"]
  assert (site.site_key, site.state, site.captcha.types) == ("spk_1", "active", None)
  assert site.created_at == datetime(2026, 12, 29, 10, tzinfo=timezone.utc)
  assert (site.secrets[0].last_four, site.secrets[0].expires_at) == ("x7Qa", None)
  assert answers["list_sites"].next_cursor == "next-1"
  statistics = answers["statistics"]
  assert (statistics.from_, statistics.days[0].day) == (date(2026, 12, 1), date(2026, 12, 30))
  assert statistics.days[0].types[0].fast == 2
  assert statistics.days[0].refused["timeout-or-duplicate"] == 3
  assert statistics.days[0].refused_challenges == 4
  usage = answers["usage"]
  assert (usage.sites.limit, usage.verifications.month, usage.verifications.limit) == (
    3,
    "2026-12",
    None,
  )
  event = answers["audit_events"].data[0]
  assert (event.actor_vrn, event.source_identity) == ("operator", None)
  assert event.details.values == {"at_high_risk": "refuse"}
  assert answers["create_site_again"].secret is None
  for operation in ["create_site", "rotate_secret"]:
    assert answers[operation].secret == "sps_shown_once"
    assert "sps_shown_once" not in repr(answers[operation])


async def test_a_refusal_keeps_the_code_and_the_quota(make_client):
  error = {"code": "LimitExceeded", "message": "too many sites", "quota": "sites"}
  client, _ = make_client(lambda request: httpx.Response(429, json={"error": error}))
  with pytest.raises(SiteProtectionServiceError) as raised:
    await call(client, "create_site", "Shop", HOSTS)
  assert (raised.value.status, raised.value.code) == (429, "LimitExceeded")
  assert raised.value.details == {"quota": "sites"}


@pytest.mark.parametrize(
  "body",
  [
    '{"site":{},"secret":"sps_cut',
    '{"site":"sps_cut","secret":null}',
    "<html>sps_cut</html>",
    "{}",
    "null",
  ],
)
async def test_an_unreadable_answer_is_an_error_without_the_secret_of_its_body(make_client, body):
  client, _ = make_client(lambda request: httpx.Response(201, text=body))
  for method, args in [("create_site", ("Shop", HOSTS)), ("list_sites", ()), ("usage", ())]:
    with pytest.raises(SiteProtectionTransportError) as raised:
      await call(client, method, *args)
    # A chained parser error would hold the body.
    assert raised.value.__cause__ is None and raised.value.__context__ is None
    assert "sps_cut" not in f"{raised.value} {raised.value!r}"


async def test_an_id_that_would_change_the_route_sends_nothing(make_client):
  client, seen = make_client(lambda request: httpx.Response(204))
  for bad in ["", ".", ".."]:
    with pytest.raises(SiteProtectionError):
      await call(client, "end_secret", "site_1", bad)
    with pytest.raises(SiteProtectionError):
      await call(client, "delete_site", bad)
  assert seen == []


@pytest.mark.parametrize(
  "status, body", [(200, "<html>Sign in</html>"), (200, "{}"), (202, ""), (303, "")]
)
async def test_a_delete_is_done_on_204_alone(make_client, status, body):
  headers = {"location": "/login"} if status == 303 else {}
  client, _ = make_client(lambda request: httpx.Response(status, text=body, headers=headers))
  for method, args in [("delete_site", ("site_1",)), ("end_secret", ("site_1", "sec_1"))]:
    with pytest.raises(SiteProtectionTransportError):
      await call(client, method, *args)


async def test_a_new_secret_is_part_of_the_answer_that_creates_or_rotates(make_client):
  site = OBJECTS["site"]
  replies = [{"site": site}]
  client, _ = make_client(lambda request: httpx.Response(201, json=replies[-1]))
  with pytest.raises(SiteProtectionTransportError):
    await call(client, "create_site", "Shop", HOSTS)
  for body in [{"site": site}, {"site": site, "secret": None}]:
    replies.append(body)
    with pytest.raises(SiteProtectionTransportError):
      await call(client, "rotate_secret", "site_1")


@pytest.mark.parametrize(
  "body", [{"items": "x"}, {"items": [None]}, {"days": "x"}, {"days": [None]}]
)
async def test_a_wrong_type_is_an_unreadable_answer(make_client, body):
  client, _ = make_client(
    lambda request: httpx.Response(200, json={"from": "2026-12-01", "to": "2026-12-30", **body})
  )
  method = "audit_events" if "items" in body else "statistics"
  with pytest.raises(SiteProtectionTransportError):
    await call(client, method, "site_1")
