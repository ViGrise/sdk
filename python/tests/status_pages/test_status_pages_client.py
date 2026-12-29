import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from vigrise.auth import Credentials
from vigrise.status_pages import (
  AffectedComponent,
  AsyncStatusPagesClient,
  ComponentPlacement,
  ComponentStatus,
  DomainProblem,
  MetricPoint,
  ProviderLink,
  StatusPagesClient,
  StatusPagesError,
  StatusPagesServiceError,
  StatusPagesTransportError,
  StatusSource,
)

VECTORS = json.loads(
  (Path(__file__).parents[3] / "test-vectors" / "status-pages" / "requests.json").read_text()
)
OBJECTS = VECTORS["objects"]
CREDENTIALS = Credentials("VGAKTEST", "secret")
AT = datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
LATER = datetime(2026, 12, 29, 11, 0, tzinfo=timezone.utc)
P = "pg_1"
KEY = "key-1"

# The operation of each vector and the arguments its request stands for.
CALLS = {
  "list_pages": ((), {"cursor": "a/b c", "limit": 10}),
  "create_page": (
    ("Acme", "acme"),
    {
      "description": "Our systems",
      "language": "vi",
      "time_zone": "Asia/Ho_Chi_Minh",
      "visibility": "private",
      "support_url": "https://acme.test/help",
      "auto_incidents": False,
      "idempotency_key": KEY,
    },
  ),
  "get_page": (("pg/1",), {}),
  "update_page": ((P,), {"name": "Acme 2", "support_url": None}),
  "delete_page": ((P,), {}),
  "publish_page": ((P,), {}),
  "unpublish_page": ((P,), {}),
  "delete_page_logo": ((P,), {}),
  "list_component_groups": ((P,), {}),
  "create_component_group": ((P, "Core"), {"idempotency_key": KEY}),
  "update_component_group": ((P, "grp_1"), {"name": "Edge"}),
  "delete_component_group": ((P, "grp_1"), {}),
  "list_components": ((P,), {"limit": 100}),
  "create_component": (
    (P, "API"),
    {
      "description": "Public API",
      "group_id": "grp_1",
      "show_uptime": False,
      "provider": ProviderLink("cloud", "dns"),
      "idempotency_key": KEY,
    },
  ),
  "get_component": ((P, "cmp_1"), {}),
  "update_component": ((P, "cmp_1"), {"group_id": None, "provider": None}),
  "delete_component": ((P, "cmp_1"), {}),
  "set_component_status": ((P, "cmp_1", ComponentStatus.MAJOR_OUTAGE), {}),
  "return_component_status_to_automatic": ((P, "cmp_1", None), {}),
  "order_components": (
    (P,),
    {
      "groups": ["grp_1"],
      "components": [ComponentPlacement("cmp_2", "grp_1"), ComponentPlacement("cmp_1", None)],
    },
  ),
  "list_incidents": ((P,), {"state": "open"}),
  "create_incident": (
    (P,),
    {
      "title": "Errors",
      "impact": "major",
      "state": "investigating",
      "body": "Looking",
      "components": [AffectedComponent("cmp_1", ComponentStatus.PARTIAL_OUTAGE)],
      "notify": False,
      "started_at": AT,
      "idempotency_key": KEY,
    },
  ),
  "get_incident": ((P, "inc_1"), {}),
  "update_incident": ((P, "inc_1"), {"impact": "minor"}),
  "delete_incident": ((P, "inc_1"), {}),
  "create_incident_update": (
    (P, "inc_1"),
    {"state": "resolved", "body": "Fixed", "notify": True, "idempotency_key": KEY},
  ),
  "edit_incident_update": ((P, "inc_1", "upd_1", "Fixed now"), {}),
  "list_maintenances": ((P,), {}),
  "create_maintenance": (
    (P,),
    {
      "title": "Upgrade",
      "starts_at": AT,
      "ends_at": LATER,
      "component_ids": ["cmp_1"],
      "body": "Planned",
      "notify": False,
      "idempotency_key": KEY,
    },
  ),
  "get_maintenance": ((P, "mnt_1"), {}),
  "update_maintenance": ((P, "mnt_1"), {"ends_at": AT.replace(hour=12)}),
  "delete_maintenance": ((P, "mnt_1"), {}),
  "create_maintenance_update": (
    (P, "mnt_1", "Halfway"),
    {"notify": True, "idempotency_key": KEY},
  ),
  "start_maintenance": ((P, "mnt_1"), {}),
  "complete_maintenance": ((P, "mnt_1"), {}),
  "cancel_maintenance": ((P, "mnt_1"), {}),
  "list_incident_templates": ((P,), {}),
  "create_incident_template": (
    (P,),
    {
      "name": "Outage",
      "title": "API down",
      "impact": "critical",
      "state": "investigating",
      "body": "We look",
      "component_ids": ["cmp_1"],
      "idempotency_key": KEY,
    },
  ),
  "update_incident_template": ((P, "tpl_1"), {"component_ids": []}),
  "delete_incident_template": ((P, "tpl_1"), {}),
  "list_monitors": ((P,), {}),
  "create_monitor": (
    (P,),
    {
      "name": "Health",
      "component_id": "cmp_1",
      "url": "https://acme.test/health",
      "method": "HEAD",
      "expected_status": ["2xx", "301"],
      "body_contains": "ok",
      "headers": {"authorization": "Bearer t", "x-api-key": "k"},
      "interval_seconds": 60,
      "timeout_ms": 5000,
      "degraded_above_ms": 800,
      "enabled": False,
      "idempotency_key": KEY,
    },
  ),
  "get_monitor": ((P, "mon_1"), {}),
  "update_monitor": (
    (P, "mon_1"),
    {"body_contains": None, "degraded_above_ms": None, "headers": {}},
  ),
  "delete_monitor": ((P, "mon_1"), {}),
  "list_check_results": ((P, "mon_1"), {"limit": 2}),
  "list_metrics": ((P,), {}),
  "create_metric": (
    (P, "Latency", "monitor"),
    {"monitor_id": "mon_1", "unit": "ms", "visible": False, "idempotency_key": KEY},
  ),
  "update_metric": ((P, "met_1"), {"visible": True, "position": 2}),
  "delete_metric": ((P, "met_1"), {}),
  "put_metric_points": ((P, "met_1", [MetricPoint(AT, 1.5)]), {}),
  "get_metric_points": ((P, "met_1"), {"from_": AT, "to": LATER, "step_seconds": 300}),
  "list_subscribers": ((P,), {}),
  "create_subscriber": (
    (P, "email", "reader@example.com"),
    {"component_ids": ["cmp_1"], "idempotency_key": KEY},
  ),
  "delete_subscriber": ((P, "sub_1"), {}),
  "rotate_subscriber_secret": ((P, "sub_2"), {}),
  "list_domains": ((P,), {}),
  "create_domain": ((P, "status.example.com"), {"idempotency_key": KEY}),
  "delete_domain": ((P, "dom_1"), {}),
  "check_domain": ((P, "dom_1"), {}),
  "list_audience_groups": ((P,), {}),
  "create_audience_group": (
    (P, "Partners"),
    {"component_ids": ["cmp_1"], "idempotency_key": KEY},
  ),
  "update_audience_group": ((P, "aud_1"), {"name": "Resellers"}),
  "delete_audience_group": ((P, "aud_1"), {}),
  "list_visitors": ((P,), {}),
  "create_visitor": (
    (P,),
    {"email_domain": "example.com", "audience_group_ids": ["aud_1"], "idempotency_key": KEY},
  ),
  "update_visitor": ((P, "vis_1"), {"audience_group_ids": []}),
  "delete_visitor": ((P, "vis_1"), {}),
  "list_providers": ((), {}),
  "list_audit_events": ((P,), {}),
  "get_usage": ((P,), {}),
}


def answer(name):
  if name.startswith("list:"):
    return httpx.Response(
      200, json={"items": [OBJECTS[name[5:]]], "next_cursor": VECTORS["next_cursor"]}
    )
  if name == "providers":
    return httpx.Response(200, json={"items": [OBJECTS["provider"]]})
  if name == "none":
    return httpx.Response(204)
  return httpx.Response(200, json=OBJECTS[name])


@pytest.fixture(params=[StatusPagesClient, AsyncStatusPagesClient], ids=["sync", "async"])
def make_client(request):
  """Builds a client of the class under test around a handler; returns (client, requests seen)."""

  def build(handler):
    seen = []

    def record(http_request):
      seen.append(http_request)
      return handler(http_request)

    client = request.param(
      endpoint="https://status.test", credentials=CREDENTIALS, transport=httpx.MockTransport(record)
    )
    return client, seen

  return build


async def call(client, name, /, *args, **kwargs):
  result = getattr(client, name)(*args, **kwargs)
  return await result if inspect.isawaitable(result) else result


async def test_every_shared_vector_is_sent_and_its_answer_read(make_client):
  replies = []
  client, seen = make_client(lambda request: replies[-1])
  for case in VECTORS["requests"]:
    operation = case["operation"]
    args, kwargs = CALLS[operation]
    method = (
      "set_component_status" if operation == "return_component_status_to_automatic" else operation
    )
    replies.append(answer(case["answer"]))
    await call(client, method, *args, **kwargs)
    request = seen[-1]
    target = request.url.raw_path.decode()
    assert (request.method, target) == (case["method"], case["target"]), operation
    body = json.loads(request.content) if request.content else None
    assert body == case["body"], operation
    if body is not None:
      assert request.headers["content-type"] == "application/json", operation
    assert request.headers.get("idempotency-key") == case.get("idempotency_key"), operation
    assert "/status-pages/vgr4_request" in request.headers["authorization"], operation
  assert len(seen) == len(VECTORS["requests"])


async def test_a_logo_is_sent_as_its_bytes(make_client):
  client, seen = make_client(lambda r: answer("page"))
  page = await call(client, "set_page_logo", P, b"\x89PNG", "image/png")
  request = seen[-1]
  assert (request.method, request.url.path) == ("PUT", "/v1/pages/pg_1/logo")
  assert (request.headers["content-type"], request.content) == ("image/png", b"\x89PNG")
  assert page.id == P


async def test_answers_become_typed_objects(make_client):
  replies = [answer("list:component")]
  client, _ = make_client(lambda r: replies[-1])
  components = await call(client, "list_components", P)
  component = components.data[0]
  assert components.next_cursor == "next-1"
  assert component.status == ComponentStatus.DEGRADED
  assert component.status_source == StatusSource.PERSON
  assert component.group_id is None
  assert component.provider == ProviderLink("cloud", "dns")
  assert (component.uptime_90d, component.created_at) == (99.5, AT)

  replies.append(answer("incident"))
  incident = await call(client, "get_incident", P, "inc_1")
  assert incident.components == [AffectedComponent("cmp_1", ComponentStatus.PARTIAL_OUTAGE)]
  assert (incident.resolved_at, incident.updates[0].created_at) == (None, AT)

  assert incident.updates_count == 5
  replies.append(answer("maintenance"))
  assert (await call(client, "get_maintenance", P, "mnt_1")).updates_count == 5

  replies.append(answer("usage"))
  usage = await call(client, "get_usage", P)
  assert (usage.components.limit, usage.monitors.limit) == (10, None)

  replies.append(answer("domain"))
  domain = await call(client, "check_domain", P, "dom_1")
  assert (domain.problem, domain.cname_target) == (DomainProblem.PROXIED, "acme.pages.test")

  assert domain.current_target == "old.pages.test"

  for sent in ["certificate", "provider"]:
    replies.append(httpx.Response(200, json={**OBJECTS["domain"], "problem": sent}))
    domain = await call(client, "check_domain", P, "dom_1")
    assert domain.problem is DomainProblem[sent.upper()]

  replies.append(answer("monitor"))
  monitor = await call(client, "get_monitor", P, "mon_1")
  assert (monitor.interval_seconds, monitor.effective_interval_seconds) == (60, 300)

  replies.append(answer("points"))
  series = await call(client, "get_metric_points", P, "met_1")
  assert (series.step_seconds, series.points) == (300, [MetricPoint(AT, 1.5)])

  replies.append(answer("webhook_subscriber"))
  subscriber = await call(client, "create_subscriber", P, "webhook", "https://hooks.example.com/a")
  assert subscriber.secret.startswith("whsec_")
  assert subscriber.secret not in repr(subscriber)

  replies.append(answer("subscriber"))
  repeated = await call(client, "create_subscriber", P, "email", "reader@example.com")
  assert repeated.secret is None

  replies.append(answer("list:audit_event"))
  events = await call(client, "list_audit_events", P)
  assert events.data[0].details == OBJECTS["audit_event"]["details"]

  replies.append(
    httpx.Response(200, json={**OBJECTS["page"], "status": "on_fire", "added_later": 1})
  )
  assert (await call(client, "get_page", P)).status == "on_fire"


async def test_a_refusal_carries_the_code_and_the_quota(make_client):
  client, _ = make_client(
    lambda r: httpx.Response(
      429,
      json={
        "error": {
          "code": "LimitExceeded",
          "message": "too many",
          "quota": {"service": "status-pages", "code": "pages", "value": 1},
        }
      },
    )
  )
  with pytest.raises(StatusPagesServiceError) as raised:
    await call(client, "create_page", "Acme", "acme")
  assert (raised.value.status, raised.value.code) == (429, "LimitExceeded")
  assert raised.value.details == {"quota": {"service": "status-pages", "code": "pages", "value": 1}}


async def test_a_time_without_a_zone_is_refused(make_client):
  client, seen = make_client(lambda r: answer("maintenance"))
  with pytest.raises(ValueError):
    await call(client, "update_maintenance", P, "mnt_1", ends_at=datetime(2026, 12, 29, 12, 0))
  assert seen == []


@pytest.mark.parametrize("client_class", [StatusPagesClient, AsyncStatusPagesClient])
def test_the_address_comes_from_the_argument_or_the_environment(client_class, monkeypatch):
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL", raising=False)
  monkeypatch.delenv("VIGRISE_ENDPOINT_URL_STATUS_PAGES", raising=False)
  default = client_class(credentials=CREDENTIALS)
  assert default._sender.endpoint == "https://status-pages-api.vigrise.com"
  monkeypatch.setenv("VIGRISE_ENDPOINT_URL_STATUS_PAGES", "https://own.test/")
  assert client_class(credentials=CREDENTIALS)._sender.endpoint == "https://own.test"


@pytest.mark.parametrize("bad", ["", ".", ".."])
async def test_an_id_that_would_change_the_route_is_refused_before_sending(make_client, bad):
  client, seen = make_client(lambda r: answer("page"))
  for operation, args in [
    ("get_page", (bad,)),
    ("delete_component", (P, bad)),
    ("start_maintenance", (P, bad)),
  ]:
    with pytest.raises(StatusPagesError):
      await call(client, operation, *args)
  assert seen == []


@pytest.mark.parametrize(
  "body",
  [
    {name: value for name, value in OBJECTS["component"].items() if name != "name"},
    {**OBJECTS["component"], "status": None},
    {**OBJECTS["component"], "created_at": None},
    [],
  ],
  ids=["missing", "null status", "null time", "no object"],
)
async def test_an_answer_without_a_required_field_is_a_transport_error(make_client, body):
  client, _ = make_client(lambda r: httpx.Response(200, json=body))
  with pytest.raises(StatusPagesTransportError):
    await call(client, "get_component", P, "cmp_1")


async def test_a_list_without_its_items_is_a_transport_error(make_client):
  client, _ = make_client(lambda r: httpx.Response(200, json={"next_cursor": None}))
  with pytest.raises(StatusPagesTransportError):
    await call(client, "list_components", P)
