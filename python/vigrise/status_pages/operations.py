"""What each operation sends and how it reads the answer. The sync and async clients share these."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Generic, List, Optional, Sequence, TypeVar, Union

import httpx

from .._common.http import Request, query_pairs, segment
from .._common.pagination import Page
from .dto import (
  AffectedComponent,
  AudienceGroup,
  AuditEvent,
  CheckResult,
  Component,
  ComponentGroup,
  ComponentPlacement,
  Domain,
  Incident,
  IncidentTemplate,
  Maintenance,
  Metric,
  MetricPoint,
  MetricSeries,
  Monitor,
  Provider,
  ProviderLink,
  StatusPage,
  Subscriber,
  Usage,
  Visitor,
  WebhookSecret,
)
from .enums import (
  Channel,
  ComponentStatus,
  Impact,
  IncidentFilter,
  IncidentState,
  Language,
  MetricSource,
  MonitorMethod,
  Visibility,
)
from .errors import StatusPagesError, StatusPagesTransportError

T = TypeVar("T")


class Unset:
  """The type of `UNSET`."""

  def __repr__(self) -> str:
    return "UNSET"


# Leaves a field as it is where `None` would clear it.
UNSET = Unset()


@dataclass(frozen=True)
class Op(Generic[T]):
  request: Request
  parse: Callable[[httpx.Response], T]

  def read(self, response: httpx.Response) -> T:
    """The parsed answer; one that does not have the shape of the operation is a transport failure."""
    try:
      return self.parse(response)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
      raise StatusPagesTransportError(f"the answer is not the expected object: {error}") from error


def _json(response: httpx.Response) -> Any:
  try:
    return response.json()
  except ValueError as error:
    raise StatusPagesTransportError(f"the answer is not JSON: {error}") from error


def _time(value: Optional[datetime]) -> Optional[str]:
  if value is None:
    return None
  if value.utcoffset() is None:
    raise ValueError("a time needs a time zone")
  return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _given(**values: Any) -> Dict[str, Any]:
  """The fields the caller set: `None` and `UNSET` are left out."""
  return {name: value for name, value in values.items() if value is not None and value is not UNSET}


def _set(**values: Any) -> Dict[str, Any]:
  """The fields that may be cleared: `None` is sent, `UNSET` is left out."""
  return {name: value for name, value in values.items() if value is not UNSET}


def _text(value: Any) -> Optional[str]:
  return None if value is None else str(value)


def _page(page_id: str, *rest: str) -> str:
  """The path of a page, or of what lies under it; every part of `rest` is encoded."""
  parts = [page_id, *rest]
  # A URL drops or folds these segments, so the request would reach another route.
  if any(part in ("", ".", "..") for part in parts):
    raise StatusPagesError("an id is empty, `.` or `..`")
  return "/".join(["/v1/pages", *map(segment, parts)])


def _request(
  method: str, path: str, body: Any = None, idempotency_key: Optional[str] = None, query=()
) -> Request:
  headers = {}
  content = b""
  if body is not None:
    headers["content-type"] = "application/json"
    content = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
  if idempotency_key is not None:
    headers["idempotency-key"] = idempotency_key
  return Request(method, path, query=list(query), headers=headers, content=content)


def _one(kind, method: str, path: str, body: Any = None, key: Optional[str] = None) -> Op:
  return Op(_request(method, path, body, key), lambda r: kind.from_dict(_json(r)))


def _nothing(method: str, path: str, body: Any = None) -> Op:
  return Op(_request(method, path, body), lambda r: None)


def _list(kind, path: str, cursor: Optional[str], limit: Optional[int], **filters: Any) -> Op:
  query = query_pairs(cursor=cursor, limit=limit, **filters)

  def parse(response):
    data = _json(response)
    return Page([kind.from_dict(item) for item in data["items"]], data.get("next_cursor"))

  return Op(_request("GET", path, query=query), parse)


def list_pages(
  *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[StatusPage]]:
  """One page of the project's status pages."""
  return _list(StatusPage, "/v1/pages", cursor, limit)


def create_page(
  name: str,
  slug: str,
  *,
  description: Optional[str] = None,
  language: Optional[Language] = None,
  time_zone: Optional[str] = None,
  visibility: Optional[Visibility] = None,
  support_url: Optional[str] = None,
  auto_incidents: Optional[bool] = None,
  idempotency_key: Optional[str] = None,
) -> Op[StatusPage]:
  """Creates a status page in the draft state."""
  body = _given(
    name=name,
    slug=slug,
    description=description,
    language=_text(language),
    time_zone=time_zone,
    visibility=_text(visibility),
    support_url=support_url,
    auto_incidents=auto_incidents,
  )
  return _one(StatusPage, "POST", "/v1/pages", body, idempotency_key)


def get_page(page_id: str) -> Op[StatusPage]:
  """A status page."""
  return _one(StatusPage, "GET", _page(page_id))


def update_page(
  page_id: str,
  *,
  name: Optional[str] = None,
  slug: Optional[str] = None,
  description: Optional[str] = None,
  language: Optional[Language] = None,
  time_zone: Optional[str] = None,
  visibility: Optional[Visibility] = None,
  support_url: Union[str, None, Unset] = UNSET,
  auto_incidents: Optional[bool] = None,
) -> Op[StatusPage]:
  """Changes fields of a status page; `support_url=None` removes it."""
  body = dict(
    _given(
      name=name,
      slug=slug,
      description=description,
      language=_text(language),
      time_zone=time_zone,
      visibility=_text(visibility),
      auto_incidents=auto_incidents,
    ),
    **_set(support_url=support_url),
  )
  return _one(StatusPage, "PATCH", _page(page_id), body)


def delete_page(page_id: str) -> Op[None]:
  """Deletes a status page."""
  return _nothing("DELETE", _page(page_id))


def publish_page(page_id: str) -> Op[StatusPage]:
  """Makes a status page reachable by visitors."""
  return _one(StatusPage, "POST", _page(page_id, "publish"))


def unpublish_page(page_id: str) -> Op[StatusPage]:
  """Returns a status page to the draft state."""
  return _one(StatusPage, "POST", _page(page_id, "unpublish"))


def set_page_logo(page_id: str, image: bytes, content_type: str) -> Op[StatusPage]:
  """Sets the logo: a PNG, JPEG or WebP image of at most 1 MB."""
  request = Request(
    "PUT", _page(page_id, "logo"), headers={"content-type": content_type}, content=image
  )
  return Op(request, lambda r: StatusPage.from_dict(_json(r)))


def delete_page_logo(page_id: str) -> Op[StatusPage]:
  """Removes the logo."""
  return _one(StatusPage, "DELETE", _page(page_id, "logo"))


def list_component_groups(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[ComponentGroup]]:
  """One page of the component groups."""
  return _list(ComponentGroup, _page(page_id, "component-groups"), cursor, limit)


def create_component_group(
  page_id: str, name: str, *, idempotency_key: Optional[str] = None
) -> Op[ComponentGroup]:
  """Creates a component group."""
  path = _page(page_id, "component-groups")
  return _one(ComponentGroup, "POST", path, {"name": name}, idempotency_key)


def update_component_group(
  page_id: str, group_id: str, *, name: Optional[str] = None
) -> Op[ComponentGroup]:
  """Changes a component group."""
  path = _page(page_id, "component-groups", group_id)
  return _one(ComponentGroup, "PATCH", path, _given(name=name))


def delete_component_group(page_id: str, group_id: str) -> Op[None]:
  """Deletes a component group."""
  return _nothing("DELETE", _page(page_id, "component-groups", group_id))


def list_components(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Component]]:
  """One page of the components."""
  return _list(Component, _page(page_id, "components"), cursor, limit)


def _link(provider: Any) -> Any:
  if isinstance(provider, ProviderLink):
    return {"provider_id": provider.provider_id, "component_id": provider.component_id}
  return provider


def create_component(
  page_id: str,
  name: str,
  *,
  description: Optional[str] = None,
  group_id: Optional[str] = None,
  show_uptime: Optional[bool] = None,
  provider: Optional[ProviderLink] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Component]:
  """Creates a component."""
  body = _given(
    name=name,
    description=description,
    group_id=group_id,
    show_uptime=show_uptime,
    provider=_link(provider),
  )
  return _one(Component, "POST", _page(page_id, "components"), body, idempotency_key)


def get_component(page_id: str, component_id: str) -> Op[Component]:
  """A component."""
  return _one(Component, "GET", _page(page_id, "components", component_id))


def update_component(
  page_id: str,
  component_id: str,
  *,
  name: Optional[str] = None,
  description: Optional[str] = None,
  group_id: Union[str, None, Unset] = UNSET,
  show_uptime: Optional[bool] = None,
  provider: Union[ProviderLink, None, Unset] = UNSET,
) -> Op[Component]:
  """Changes a component; `group_id=None` takes it out of its group and `provider=None` stops following one."""
  body = dict(
    _given(name=name, description=description, show_uptime=show_uptime),
    **_set(group_id=group_id, provider=_link(provider)),
  )
  return _one(Component, "PATCH", _page(page_id, "components", component_id), body)


def delete_component(page_id: str, component_id: str) -> Op[None]:
  """Deletes a component."""
  return _nothing("DELETE", _page(page_id, "components", component_id))


def set_component_status(
  page_id: str, component_id: str, status: Optional[ComponentStatus]
) -> Op[Component]:
  """Sets the status of a component by hand; `None` returns it to automatic."""
  path = _page(page_id, "components", component_id, "status")
  return _one(Component, "PUT", path, {"status": _text(status)})


def order_components(
  page_id: str, *, groups: Sequence[str], components: Sequence[ComponentPlacement]
) -> Op[None]:
  """Sets the order of groups and components, first to last."""
  body = {
    "groups": list(groups),
    "components": [{"id": item.id, "group_id": item.group_id} for item in components],
  }
  return _nothing("PUT", _page(page_id, "components", "order"), body)


def list_incidents(
  page_id: str,
  *,
  cursor: Optional[str] = None,
  limit: Optional[int] = None,
  state: Optional[IncidentFilter] = None,
) -> Op[Page[Incident]]:
  """One page of the incidents, all of them or those `open` or `resolved`."""
  return _list(Incident, _page(page_id, "incidents"), cursor, limit, state=state)


def _affected(components: Optional[Sequence[AffectedComponent]]) -> Optional[List[Dict[str, str]]]:
  if components is None:
    return None
  return [{"id": item.id, "status": str(item.status)} for item in components]


def create_incident(
  page_id: str,
  *,
  title: str,
  impact: Impact,
  state: IncidentState,
  body: str,
  components: Sequence[AffectedComponent] = (),
  notify: Optional[bool] = None,
  started_at: Optional[datetime] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Incident]:
  """Opens an incident. Its components take the statuses given; subscribers are told unless `notify` is False."""
  content = _given(
    title=title,
    impact=str(impact),
    state=str(state),
    body=body,
    components=_affected(components),
    notify=notify,
    started_at=_time(started_at),
  )
  return _one(Incident, "POST", _page(page_id, "incidents"), content, idempotency_key)


def get_incident(page_id: str, incident_id: str) -> Op[Incident]:
  """An incident with its messages."""
  return _one(Incident, "GET", _page(page_id, "incidents", incident_id))


def update_incident(
  page_id: str, incident_id: str, *, title: Optional[str] = None, impact: Optional[Impact] = None
) -> Op[Incident]:
  """Changes the title or impact of an incident."""
  body = _given(title=title, impact=_text(impact))
  return _one(Incident, "PATCH", _page(page_id, "incidents", incident_id), body)


def delete_incident(page_id: str, incident_id: str) -> Op[None]:
  """Deletes an incident."""
  return _nothing("DELETE", _page(page_id, "incidents", incident_id))


def create_incident_update(
  page_id: str,
  incident_id: str,
  *,
  state: IncidentState,
  body: str,
  notify: Optional[bool] = None,
  components: Optional[Sequence[AffectedComponent]] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Incident]:
  """Adds a message to an incident and moves it to the message's state; subscribers are told unless `notify` is False."""
  content = _given(state=str(state), body=body, notify=notify, components=_affected(components))
  path = _page(page_id, "incidents", incident_id, "updates")
  return _one(Incident, "POST", path, content, idempotency_key)


def edit_incident_update(page_id: str, incident_id: str, update_id: str, body: str) -> Op[Incident]:
  """Corrects the text of a message; the earlier text is kept."""
  path = _page(page_id, "incidents", incident_id, "updates", update_id)
  return _one(Incident, "PATCH", path, {"body": body})


def list_incident_templates(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[IncidentTemplate]]:
  """One page of the incident templates."""
  return _list(IncidentTemplate, _page(page_id, "incident-templates"), cursor, limit)


def create_incident_template(
  page_id: str,
  *,
  name: str,
  title: str,
  impact: Impact,
  state: IncidentState,
  body: str,
  component_ids: Sequence[str] = (),
  idempotency_key: Optional[str] = None,
) -> Op[IncidentTemplate]:
  """Saves an incident template."""
  content = {
    "name": name,
    "title": title,
    "impact": str(impact),
    "state": str(state),
    "body": body,
    "component_ids": list(component_ids),
  }
  path = _page(page_id, "incident-templates")
  return _one(IncidentTemplate, "POST", path, content, idempotency_key)


def update_incident_template(
  page_id: str,
  template_id: str,
  *,
  name: Optional[str] = None,
  title: Optional[str] = None,
  impact: Optional[Impact] = None,
  state: Optional[IncidentState] = None,
  body: Optional[str] = None,
  component_ids: Optional[Sequence[str]] = None,
) -> Op[IncidentTemplate]:
  """Changes an incident template."""
  content = _given(
    name=name,
    title=title,
    impact=_text(impact),
    state=_text(state),
    body=body,
    component_ids=None if component_ids is None else list(component_ids),
  )
  path = _page(page_id, "incident-templates", template_id)
  return _one(IncidentTemplate, "PATCH", path, content)


def delete_incident_template(page_id: str, template_id: str) -> Op[None]:
  """Deletes an incident template."""
  return _nothing("DELETE", _page(page_id, "incident-templates", template_id))


def list_maintenances(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Maintenance]]:
  """One page of the maintenances."""
  return _list(Maintenance, _page(page_id, "maintenances"), cursor, limit)


def create_maintenance(
  page_id: str,
  *,
  title: str,
  starts_at: datetime,
  ends_at: datetime,
  body: str,
  component_ids: Sequence[str] = (),
  notify: Optional[bool] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Maintenance]:
  """Schedules a maintenance."""
  content = _given(
    title=title,
    starts_at=_time(starts_at),
    ends_at=_time(ends_at),
    component_ids=list(component_ids),
    body=body,
    notify=notify,
  )
  return _one(Maintenance, "POST", _page(page_id, "maintenances"), content, idempotency_key)


def get_maintenance(page_id: str, maintenance_id: str) -> Op[Maintenance]:
  """A maintenance with its messages."""
  return _one(Maintenance, "GET", _page(page_id, "maintenances", maintenance_id))


def update_maintenance(
  page_id: str,
  maintenance_id: str,
  *,
  title: Optional[str] = None,
  starts_at: Optional[datetime] = None,
  ends_at: Optional[datetime] = None,
  component_ids: Optional[Sequence[str]] = None,
) -> Op[Maintenance]:
  """Changes a maintenance."""
  content = _given(
    title=title,
    starts_at=_time(starts_at),
    ends_at=_time(ends_at),
    component_ids=None if component_ids is None else list(component_ids),
  )
  path = _page(page_id, "maintenances", maintenance_id)
  return _one(Maintenance, "PATCH", path, content)


def delete_maintenance(page_id: str, maintenance_id: str) -> Op[None]:
  """Deletes a maintenance."""
  return _nothing("DELETE", _page(page_id, "maintenances", maintenance_id))


def create_maintenance_update(
  page_id: str,
  maintenance_id: str,
  body: str,
  *,
  notify: Optional[bool] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Maintenance]:
  """Adds a message to a maintenance."""
  path = _page(page_id, "maintenances", maintenance_id, "updates")
  return _one(Maintenance, "POST", path, _given(body=body, notify=notify), idempotency_key)


def start_maintenance(page_id: str, maintenance_id: str) -> Op[Maintenance]:
  """Starts a scheduled maintenance now."""
  return _one(Maintenance, "POST", _page(page_id, "maintenances", maintenance_id, "start"))


def complete_maintenance(page_id: str, maintenance_id: str) -> Op[Maintenance]:
  """Ends a running maintenance now."""
  return _one(Maintenance, "POST", _page(page_id, "maintenances", maintenance_id, "complete"))


def cancel_maintenance(page_id: str, maintenance_id: str) -> Op[Maintenance]:
  """Calls a maintenance off."""
  return _one(Maintenance, "POST", _page(page_id, "maintenances", maintenance_id, "cancel"))


def list_monitors(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Monitor]]:
  """One page of the monitors."""
  return _list(Monitor, _page(page_id, "monitors"), cursor, limit)


def create_monitor(
  page_id: str,
  *,
  name: str,
  component_id: str,
  url: str,
  method: Optional[MonitorMethod] = None,
  expected_status: Optional[Sequence[str]] = None,
  body_contains: Optional[str] = None,
  headers: Optional[Dict[str, str]] = None,
  interval_seconds: Optional[int] = None,
  timeout_ms: Optional[int] = None,
  degraded_above_ms: Optional[int] = None,
  enabled: Optional[bool] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Monitor]:
  """Creates a monitor; the service has a default for each argument that is left out."""
  content = _given(
    name=name,
    component_id=component_id,
    url=url,
    method=_text(method),
    expected_status=None if expected_status is None else list(expected_status),
    body_contains=body_contains,
    headers=headers,
    interval_seconds=interval_seconds,
    timeout_ms=timeout_ms,
    degraded_above_ms=degraded_above_ms,
    enabled=enabled,
  )
  return _one(Monitor, "POST", _page(page_id, "monitors"), content, idempotency_key)


def get_monitor(page_id: str, monitor_id: str) -> Op[Monitor]:
  """A monitor."""
  return _one(Monitor, "GET", _page(page_id, "monitors", monitor_id))


def update_monitor(
  page_id: str,
  monitor_id: str,
  *,
  name: Optional[str] = None,
  component_id: Optional[str] = None,
  url: Optional[str] = None,
  method: Optional[MonitorMethod] = None,
  expected_status: Optional[Sequence[str]] = None,
  body_contains: Union[str, None, Unset] = UNSET,
  headers: Optional[Dict[str, str]] = None,
  interval_seconds: Optional[int] = None,
  timeout_ms: Optional[int] = None,
  degraded_above_ms: Union[int, None, Unset] = UNSET,
  enabled: Optional[bool] = None,
) -> Op[Monitor]:
  """Changes a monitor. `headers` replaces all of them and is needed again when the scheme, host or
  port of `url` changes; `body_contains=None` and `degraded_above_ms=None` remove the check."""
  content = dict(
    _given(
      name=name,
      component_id=component_id,
      url=url,
      method=_text(method),
      expected_status=None if expected_status is None else list(expected_status),
      headers=headers,
      interval_seconds=interval_seconds,
      timeout_ms=timeout_ms,
      enabled=enabled,
    ),
    **_set(body_contains=body_contains, degraded_above_ms=degraded_above_ms),
  )
  return _one(Monitor, "PATCH", _page(page_id, "monitors", monitor_id), content)


def delete_monitor(page_id: str, monitor_id: str) -> Op[None]:
  """Deletes a monitor."""
  return _nothing("DELETE", _page(page_id, "monitors", monitor_id))


def list_check_results(
  page_id: str, monitor_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[CheckResult]]:
  """One page of the check results of a monitor, newest first."""
  return _list(CheckResult, _page(page_id, "monitors", monitor_id, "results"), cursor, limit)


def list_metrics(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Metric]]:
  """One page of the metrics."""
  return _list(Metric, _page(page_id, "metrics"), cursor, limit)


def create_metric(
  page_id: str,
  name: str,
  source: MetricSource,
  *,
  monitor_id: Optional[str] = None,
  unit: Optional[str] = None,
  visible: Optional[bool] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Metric]:
  """Creates a metric: a `custom` one takes points from the project, a `monitor` one needs `monitor_id`."""
  content = _given(name=name, source=str(source), monitor_id=monitor_id, unit=unit, visible=visible)
  return _one(Metric, "POST", _page(page_id, "metrics"), content, idempotency_key)


def update_metric(
  page_id: str,
  metric_id: str,
  *,
  name: Optional[str] = None,
  unit: Optional[str] = None,
  visible: Optional[bool] = None,
  position: Optional[int] = None,
) -> Op[Metric]:
  """Changes a metric."""
  content = _given(name=name, unit=unit, visible=visible, position=position)
  return _one(Metric, "PATCH", _page(page_id, "metrics", metric_id), content)


def delete_metric(page_id: str, metric_id: str) -> Op[None]:
  """Deletes a metric."""
  return _nothing("DELETE", _page(page_id, "metrics", metric_id))


def put_metric_points(page_id: str, metric_id: str, points: Sequence[MetricPoint]) -> Op[None]:
  """Sends points: at most 1000, none older than 24 hours."""
  content = {"points": [{"at": _time(point.at), "value": point.value} for point in points]}
  return _nothing("POST", _page(page_id, "metrics", metric_id, "points"), content)


def get_metric_points(
  page_id: str,
  metric_id: str,
  *,
  from_: Optional[datetime] = None,
  to: Optional[datetime] = None,
  step_seconds: Optional[int] = None,
) -> Op[MetricSeries]:
  """The points of a metric from `from_` to `to`, averaged per step."""
  query = query_pairs(**{"from": _time(from_), "to": _time(to), "step": step_seconds})
  request = _request("GET", _page(page_id, "metrics", metric_id, "points"), query=query)
  return Op(request, lambda r: MetricSeries.from_dict(_json(r)))


def list_subscribers(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Subscriber]]:
  """One page of the subscribers."""
  return _list(Subscriber, _page(page_id, "subscribers"), cursor, limit)


def create_subscriber(
  page_id: str,
  channel: Channel,
  address: str,
  *,
  component_ids: Optional[Sequence[str]] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Subscriber]:
  """Adds a subscriber, who must confirm before messages go out. A new webhook subscriber comes with its `secret`."""
  content = _given(
    channel=str(channel),
    address=address,
    component_ids=None if component_ids is None else list(component_ids),
  )
  return _one(Subscriber, "POST", _page(page_id, "subscribers"), content, idempotency_key)


def delete_subscriber(page_id: str, subscriber_id: str) -> Op[None]:
  """Removes a subscriber."""
  return _nothing("DELETE", _page(page_id, "subscribers", subscriber_id))


def rotate_subscriber_secret(page_id: str, subscriber_id: str) -> Op[WebhookSecret]:
  """Replaces the secret of a webhook subscriber. It is shown this once."""
  path = _page(page_id, "subscribers", subscriber_id, "rotate-secret")
  return _one(WebhookSecret, "POST", path)


def list_domains(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Domain]]:
  """One page of the custom domains."""
  return _list(Domain, _page(page_id, "domains"), cursor, limit)


def create_domain(page_id: str, host: str, *, idempotency_key: Optional[str] = None) -> Op[Domain]:
  """Adds a custom domain."""
  return _one(Domain, "POST", _page(page_id, "domains"), {"host": host}, idempotency_key)


def delete_domain(page_id: str, domain_id: str) -> Op[None]:
  """Removes a custom domain."""
  return _nothing("DELETE", _page(page_id, "domains", domain_id))


def check_domain(page_id: str, domain_id: str) -> Op[Domain]:
  """Checks the DNS records of a domain now."""
  return _one(Domain, "POST", _page(page_id, "domains", domain_id, "check"))


def list_audience_groups(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[AudienceGroup]]:
  """One page of the audience groups."""
  return _list(AudienceGroup, _page(page_id, "audience-groups"), cursor, limit)


def create_audience_group(
  page_id: str,
  name: str,
  *,
  component_ids: Optional[Sequence[str]] = None,
  idempotency_key: Optional[str] = None,
) -> Op[AudienceGroup]:
  """Creates an audience group."""
  content = _given(name=name, component_ids=None if component_ids is None else list(component_ids))
  path = _page(page_id, "audience-groups")
  return _one(AudienceGroup, "POST", path, content, idempotency_key)


def update_audience_group(
  page_id: str,
  group_id: str,
  *,
  name: Optional[str] = None,
  component_ids: Optional[Sequence[str]] = None,
) -> Op[AudienceGroup]:
  """Changes an audience group."""
  content = _given(name=name, component_ids=None if component_ids is None else list(component_ids))
  return _one(AudienceGroup, "PATCH", _page(page_id, "audience-groups", group_id), content)


def delete_audience_group(page_id: str, group_id: str) -> Op[None]:
  """Deletes an audience group."""
  return _nothing("DELETE", _page(page_id, "audience-groups", group_id))


def list_visitors(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[Visitor]]:
  """One page of the visitors of a private page."""
  return _list(Visitor, _page(page_id, "visitors"), cursor, limit)


def create_visitor(
  page_id: str,
  *,
  email: Optional[str] = None,
  email_domain: Optional[str] = None,
  audience_group_ids: Optional[Sequence[str]] = None,
  idempotency_key: Optional[str] = None,
) -> Op[Visitor]:
  """Lets an `email` address, or every address of an `email_domain`, open a private page."""
  if (email is None) == (email_domain is None):
    raise ValueError("pass either email or email_domain")
  content = _given(
    email=email,
    email_domain=email_domain,
    audience_group_ids=None if audience_group_ids is None else list(audience_group_ids),
  )
  return _one(Visitor, "POST", _page(page_id, "visitors"), content, idempotency_key)


def update_visitor(
  page_id: str, visitor_id: str, *, audience_group_ids: Optional[Sequence[str]] = None
) -> Op[Visitor]:
  """Changes the groups of a visitor."""
  content = _given(
    audience_group_ids=None if audience_group_ids is None else list(audience_group_ids)
  )
  return _one(Visitor, "PATCH", _page(page_id, "visitors", visitor_id), content)


def delete_visitor(page_id: str, visitor_id: str) -> Op[None]:
  """Removes a visitor and ends their sessions."""
  return _nothing("DELETE", _page(page_id, "visitors", visitor_id))


def list_providers() -> Op[List[Provider]]:
  """The providers a component can follow."""
  return Op(
    _request("GET", "/v1/providers"),
    lambda r: [Provider.from_dict(item) for item in _json(r)["items"]],
  )


def list_audit_events(
  page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[AuditEvent]]:
  """One page of the recorded changes of a page."""
  return _list(AuditEvent, _page(page_id, "audit-events"), cursor, limit)


def get_usage(page_id: str) -> Op[Usage]:
  """How much of the counted limits is used."""
  return _one(Usage, "GET", _page(page_id, "usage"))
