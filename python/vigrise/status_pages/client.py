import httpx
from datetime import datetime
from typing import Dict, List, Optional, Sequence, TypeVar, Union

from .._common.endpoint import configured_endpoint
from .._common.pagination import Page
from .._common.senders import AsyncSender, Failures, SyncSender
from ..auth.credentials import CredentialsSource
from . import operations as ops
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
from .errors import (
  StatusPagesError,
  StatusPagesSigningError,
  StatusPagesTransportError,
  error_from_response,
)
from .operations import UNSET, Op, Unset

T = TypeVar("T")

_FAILURES = Failures(StatusPagesSigningError, StatusPagesTransportError, error_from_response)


def _endpoint(explicit: Optional[str]) -> str:
  endpoint = configured_endpoint("status-pages", explicit)
  if endpoint is None:
    raise StatusPagesError("no endpoint: pass `endpoint`, or set VIGRISE_ENDPOINT_URL_STATUS_PAGES")
  return endpoint


class StatusPagesClient:
  """A client for ViGrise Status Pages. Every call is VGR4-signed for the `status-pages` service.

  The service has no default host: pass `endpoint` or set `VIGRISE_ENDPOINT_URL_STATUS_PAGES`."""

  def __init__(
    self,
    endpoint: Optional[str] = None,
    credentials: Optional[CredentialsSource] = None,
    *,
    timeout: Optional[float] = 60.0,
    transport: Optional[httpx.BaseTransport] = None,
  ):
    self._sender = SyncSender(
      "status-pages", _endpoint(endpoint), credentials, timeout, _FAILURES, transport
    )

  def close(self) -> None:
    self._sender.close()

  def __enter__(self) -> "StatusPagesClient":
    return self

  def __exit__(self, *exc_info) -> None:
    self.close()

  def _call(self, operation: Op[T]) -> T:
    return operation.read(self._sender.send(operation.request))

  def list_pages(
    self, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[StatusPage]:
    """One page of the project's status pages."""
    return self._call(ops.list_pages(cursor=cursor, limit=limit))

  def create_page(
    self,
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
  ) -> StatusPage:
    """Creates a status page in the draft state."""
    return self._call(
      ops.create_page(
        name,
        slug,
        description=description,
        language=language,
        time_zone=time_zone,
        visibility=visibility,
        support_url=support_url,
        auto_incidents=auto_incidents,
        idempotency_key=idempotency_key,
      )
    )

  def get_page(self, page_id: str) -> StatusPage:
    """A status page."""
    return self._call(ops.get_page(page_id))

  def update_page(
    self,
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
  ) -> StatusPage:
    """Changes fields of a status page; `support_url=None` removes it."""
    return self._call(
      ops.update_page(
        page_id,
        name=name,
        slug=slug,
        description=description,
        language=language,
        time_zone=time_zone,
        visibility=visibility,
        support_url=support_url,
        auto_incidents=auto_incidents,
      )
    )

  def delete_page(self, page_id: str) -> None:
    """Deletes a status page."""
    self._call(ops.delete_page(page_id))

  def publish_page(self, page_id: str) -> StatusPage:
    """Makes a status page reachable by visitors."""
    return self._call(ops.publish_page(page_id))

  def unpublish_page(self, page_id: str) -> StatusPage:
    """Returns a status page to the draft state."""
    return self._call(ops.unpublish_page(page_id))

  def set_page_logo(self, page_id: str, image: bytes, content_type: str) -> StatusPage:
    """Sets the logo: a PNG, JPEG or WebP image of at most 1 MB."""
    return self._call(ops.set_page_logo(page_id, image, content_type))

  def delete_page_logo(self, page_id: str) -> StatusPage:
    """Removes the logo."""
    return self._call(ops.delete_page_logo(page_id))

  def list_component_groups(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[ComponentGroup]:
    """One page of the component groups."""
    return self._call(ops.list_component_groups(page_id, cursor=cursor, limit=limit))

  def create_component_group(
    self, page_id: str, name: str, *, idempotency_key: Optional[str] = None
  ) -> ComponentGroup:
    """Creates a component group."""
    return self._call(ops.create_component_group(page_id, name, idempotency_key=idempotency_key))

  def update_component_group(
    self, page_id: str, group_id: str, *, name: Optional[str] = None
  ) -> ComponentGroup:
    """Changes a component group."""
    return self._call(ops.update_component_group(page_id, group_id, name=name))

  def delete_component_group(self, page_id: str, group_id: str) -> None:
    """Deletes a component group."""
    self._call(ops.delete_component_group(page_id, group_id))

  def list_components(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Component]:
    """One page of the components."""
    return self._call(ops.list_components(page_id, cursor=cursor, limit=limit))

  def create_component(
    self,
    page_id: str,
    name: str,
    *,
    description: Optional[str] = None,
    group_id: Optional[str] = None,
    show_uptime: Optional[bool] = None,
    provider: Optional[ProviderLink] = None,
    idempotency_key: Optional[str] = None,
  ) -> Component:
    """Creates a component."""
    return self._call(
      ops.create_component(
        page_id,
        name,
        description=description,
        group_id=group_id,
        show_uptime=show_uptime,
        provider=provider,
        idempotency_key=idempotency_key,
      )
    )

  def get_component(self, page_id: str, component_id: str) -> Component:
    """A component."""
    return self._call(ops.get_component(page_id, component_id))

  def update_component(
    self,
    page_id: str,
    component_id: str,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    group_id: Union[str, None, Unset] = UNSET,
    show_uptime: Optional[bool] = None,
    provider: Union[ProviderLink, None, Unset] = UNSET,
  ) -> Component:
    """Changes a component; `group_id=None` takes it out of its group and `provider=None` stops following one."""
    return self._call(
      ops.update_component(
        page_id,
        component_id,
        name=name,
        description=description,
        group_id=group_id,
        show_uptime=show_uptime,
        provider=provider,
      )
    )

  def delete_component(self, page_id: str, component_id: str) -> None:
    """Deletes a component."""
    self._call(ops.delete_component(page_id, component_id))

  def set_component_status(
    self, page_id: str, component_id: str, status: Optional[ComponentStatus]
  ) -> Component:
    """Sets the status of a component by hand; `None` returns it to automatic."""
    return self._call(ops.set_component_status(page_id, component_id, status))

  def order_components(
    self, page_id: str, *, groups: Sequence[str], components: Sequence[ComponentPlacement]
  ) -> None:
    """Sets the order of groups and components, first to last."""
    self._call(ops.order_components(page_id, groups=groups, components=components))

  def list_incidents(
    self,
    page_id: str,
    *,
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
    state: Optional[IncidentFilter] = None,
  ) -> Page[Incident]:
    """One page of the incidents, all of them or those `open` or `resolved`."""
    return self._call(ops.list_incidents(page_id, cursor=cursor, limit=limit, state=state))

  def create_incident(
    self,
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
  ) -> Incident:
    """Opens an incident. Its components take the statuses given; subscribers are told unless `notify` is False."""
    return self._call(
      ops.create_incident(
        page_id,
        title=title,
        impact=impact,
        state=state,
        body=body,
        components=components,
        notify=notify,
        started_at=started_at,
        idempotency_key=idempotency_key,
      )
    )

  def get_incident(self, page_id: str, incident_id: str) -> Incident:
    """An incident with its messages."""
    return self._call(ops.get_incident(page_id, incident_id))

  def update_incident(
    self,
    page_id: str,
    incident_id: str,
    *,
    title: Optional[str] = None,
    impact: Optional[Impact] = None,
  ) -> Incident:
    """Changes the title or impact of an incident."""
    return self._call(ops.update_incident(page_id, incident_id, title=title, impact=impact))

  def delete_incident(self, page_id: str, incident_id: str) -> None:
    """Deletes an incident."""
    self._call(ops.delete_incident(page_id, incident_id))

  def create_incident_update(
    self,
    page_id: str,
    incident_id: str,
    *,
    state: IncidentState,
    body: str,
    notify: Optional[bool] = None,
    components: Optional[Sequence[AffectedComponent]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Incident:
    """Adds a message to an incident and moves it to the message's state; subscribers are told unless `notify` is False."""
    return self._call(
      ops.create_incident_update(
        page_id,
        incident_id,
        state=state,
        body=body,
        notify=notify,
        components=components,
        idempotency_key=idempotency_key,
      )
    )

  def edit_incident_update(
    self, page_id: str, incident_id: str, update_id: str, body: str
  ) -> Incident:
    """Corrects the text of a message; the earlier text is kept."""
    return self._call(ops.edit_incident_update(page_id, incident_id, update_id, body))

  def list_incident_templates(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[IncidentTemplate]:
    """One page of the incident templates."""
    return self._call(ops.list_incident_templates(page_id, cursor=cursor, limit=limit))

  def create_incident_template(
    self,
    page_id: str,
    *,
    name: str,
    title: str,
    impact: Impact,
    state: IncidentState,
    body: str,
    component_ids: Sequence[str] = (),
    idempotency_key: Optional[str] = None,
  ) -> IncidentTemplate:
    """Saves an incident template."""
    return self._call(
      ops.create_incident_template(
        page_id,
        name=name,
        title=title,
        impact=impact,
        state=state,
        body=body,
        component_ids=component_ids,
        idempotency_key=idempotency_key,
      )
    )

  def update_incident_template(
    self,
    page_id: str,
    template_id: str,
    *,
    name: Optional[str] = None,
    title: Optional[str] = None,
    impact: Optional[Impact] = None,
    state: Optional[IncidentState] = None,
    body: Optional[str] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> IncidentTemplate:
    """Changes an incident template."""
    return self._call(
      ops.update_incident_template(
        page_id,
        template_id,
        name=name,
        title=title,
        impact=impact,
        state=state,
        body=body,
        component_ids=component_ids,
      )
    )

  def delete_incident_template(self, page_id: str, template_id: str) -> None:
    """Deletes an incident template."""
    self._call(ops.delete_incident_template(page_id, template_id))

  def list_maintenances(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Maintenance]:
    """One page of the maintenances."""
    return self._call(ops.list_maintenances(page_id, cursor=cursor, limit=limit))

  def create_maintenance(
    self,
    page_id: str,
    *,
    title: str,
    starts_at: datetime,
    ends_at: datetime,
    body: str,
    component_ids: Sequence[str] = (),
    notify: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Maintenance:
    """Schedules a maintenance."""
    return self._call(
      ops.create_maintenance(
        page_id,
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        body=body,
        component_ids=component_ids,
        notify=notify,
        idempotency_key=idempotency_key,
      )
    )

  def get_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """A maintenance with its messages."""
    return self._call(ops.get_maintenance(page_id, maintenance_id))

  def update_maintenance(
    self,
    page_id: str,
    maintenance_id: str,
    *,
    title: Optional[str] = None,
    starts_at: Optional[datetime] = None,
    ends_at: Optional[datetime] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> Maintenance:
    """Changes a maintenance."""
    return self._call(
      ops.update_maintenance(
        page_id,
        maintenance_id,
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        component_ids=component_ids,
      )
    )

  def delete_maintenance(self, page_id: str, maintenance_id: str) -> None:
    """Deletes a maintenance."""
    self._call(ops.delete_maintenance(page_id, maintenance_id))

  def create_maintenance_update(
    self,
    page_id: str,
    maintenance_id: str,
    body: str,
    *,
    notify: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Maintenance:
    """Adds a message to a maintenance."""
    return self._call(
      ops.create_maintenance_update(
        page_id, maintenance_id, body, notify=notify, idempotency_key=idempotency_key
      )
    )

  def start_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Starts a scheduled maintenance now."""
    return self._call(ops.start_maintenance(page_id, maintenance_id))

  def complete_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Ends a running maintenance now."""
    return self._call(ops.complete_maintenance(page_id, maintenance_id))

  def cancel_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Calls a maintenance off."""
    return self._call(ops.cancel_maintenance(page_id, maintenance_id))

  def list_monitors(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Monitor]:
    """One page of the monitors."""
    return self._call(ops.list_monitors(page_id, cursor=cursor, limit=limit))

  def create_monitor(
    self,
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
  ) -> Monitor:
    """Creates a monitor; the service has a default for each argument that is left out."""
    return self._call(
      ops.create_monitor(
        page_id,
        name=name,
        component_id=component_id,
        url=url,
        method=method,
        expected_status=expected_status,
        body_contains=body_contains,
        headers=headers,
        interval_seconds=interval_seconds,
        timeout_ms=timeout_ms,
        degraded_above_ms=degraded_above_ms,
        enabled=enabled,
        idempotency_key=idempotency_key,
      )
    )

  def get_monitor(self, page_id: str, monitor_id: str) -> Monitor:
    """A monitor."""
    return self._call(ops.get_monitor(page_id, monitor_id))

  def update_monitor(
    self,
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
  ) -> Monitor:
    """Changes a monitor. `headers` replaces all of them and is needed again when the scheme, host or
    port of `url` changes; `body_contains=None` and `degraded_above_ms=None` remove the check."""
    return self._call(
      ops.update_monitor(
        page_id,
        monitor_id,
        name=name,
        component_id=component_id,
        url=url,
        method=method,
        expected_status=expected_status,
        body_contains=body_contains,
        headers=headers,
        interval_seconds=interval_seconds,
        timeout_ms=timeout_ms,
        degraded_above_ms=degraded_above_ms,
        enabled=enabled,
      )
    )

  def delete_monitor(self, page_id: str, monitor_id: str) -> None:
    """Deletes a monitor."""
    self._call(ops.delete_monitor(page_id, monitor_id))

  def list_check_results(
    self,
    page_id: str,
    monitor_id: str,
    *,
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
  ) -> Page[CheckResult]:
    """One page of the check results of a monitor, newest first."""
    return self._call(ops.list_check_results(page_id, monitor_id, cursor=cursor, limit=limit))

  def list_metrics(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Metric]:
    """One page of the metrics."""
    return self._call(ops.list_metrics(page_id, cursor=cursor, limit=limit))

  def create_metric(
    self,
    page_id: str,
    name: str,
    source: MetricSource,
    *,
    monitor_id: Optional[str] = None,
    unit: Optional[str] = None,
    visible: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Metric:
    """Creates a metric: a `custom` one takes points from the project, a `monitor` one needs `monitor_id`."""
    return self._call(
      ops.create_metric(
        page_id,
        name,
        source,
        monitor_id=monitor_id,
        unit=unit,
        visible=visible,
        idempotency_key=idempotency_key,
      )
    )

  def update_metric(
    self,
    page_id: str,
    metric_id: str,
    *,
    name: Optional[str] = None,
    unit: Optional[str] = None,
    visible: Optional[bool] = None,
    position: Optional[int] = None,
  ) -> Metric:
    """Changes a metric."""
    return self._call(
      ops.update_metric(
        page_id, metric_id, name=name, unit=unit, visible=visible, position=position
      )
    )

  def delete_metric(self, page_id: str, metric_id: str) -> None:
    """Deletes a metric."""
    self._call(ops.delete_metric(page_id, metric_id))

  def put_metric_points(self, page_id: str, metric_id: str, points: Sequence[MetricPoint]) -> None:
    """Sends points: at most 1000, none older than 24 hours."""
    self._call(ops.put_metric_points(page_id, metric_id, points))

  def get_metric_points(
    self,
    page_id: str,
    metric_id: str,
    *,
    from_: Optional[datetime] = None,
    to: Optional[datetime] = None,
    step_seconds: Optional[int] = None,
  ) -> MetricSeries:
    """The points of a metric from `from_` to `to`, averaged per step."""
    return self._call(
      ops.get_metric_points(page_id, metric_id, from_=from_, to=to, step_seconds=step_seconds)
    )

  def list_subscribers(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Subscriber]:
    """One page of the subscribers."""
    return self._call(ops.list_subscribers(page_id, cursor=cursor, limit=limit))

  def create_subscriber(
    self,
    page_id: str,
    channel: Channel,
    address: str,
    *,
    component_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Subscriber:
    """Adds a subscriber, who must confirm before messages go out. A new webhook subscriber comes with its `secret`."""
    return self._call(
      ops.create_subscriber(
        page_id, channel, address, component_ids=component_ids, idempotency_key=idempotency_key
      )
    )

  def delete_subscriber(self, page_id: str, subscriber_id: str) -> None:
    """Removes a subscriber."""
    self._call(ops.delete_subscriber(page_id, subscriber_id))

  def rotate_subscriber_secret(self, page_id: str, subscriber_id: str) -> WebhookSecret:
    """Replaces the secret of a webhook subscriber. It is shown this once."""
    return self._call(ops.rotate_subscriber_secret(page_id, subscriber_id))

  def list_domains(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Domain]:
    """One page of the custom domains."""
    return self._call(ops.list_domains(page_id, cursor=cursor, limit=limit))

  def create_domain(
    self, page_id: str, host: str, *, idempotency_key: Optional[str] = None
  ) -> Domain:
    """Adds a custom domain."""
    return self._call(ops.create_domain(page_id, host, idempotency_key=idempotency_key))

  def delete_domain(self, page_id: str, domain_id: str) -> None:
    """Removes a custom domain."""
    self._call(ops.delete_domain(page_id, domain_id))

  def check_domain(self, page_id: str, domain_id: str) -> Domain:
    """Checks the DNS records of a domain now."""
    return self._call(ops.check_domain(page_id, domain_id))

  def list_audience_groups(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AudienceGroup]:
    """One page of the audience groups."""
    return self._call(ops.list_audience_groups(page_id, cursor=cursor, limit=limit))

  def create_audience_group(
    self,
    page_id: str,
    name: str,
    *,
    component_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> AudienceGroup:
    """Creates an audience group."""
    return self._call(
      ops.create_audience_group(
        page_id, name, component_ids=component_ids, idempotency_key=idempotency_key
      )
    )

  def update_audience_group(
    self,
    page_id: str,
    group_id: str,
    *,
    name: Optional[str] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> AudienceGroup:
    """Changes an audience group."""
    return self._call(
      ops.update_audience_group(page_id, group_id, name=name, component_ids=component_ids)
    )

  def delete_audience_group(self, page_id: str, group_id: str) -> None:
    """Deletes an audience group."""
    self._call(ops.delete_audience_group(page_id, group_id))

  def list_visitors(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Visitor]:
    """One page of the visitors of a private page."""
    return self._call(ops.list_visitors(page_id, cursor=cursor, limit=limit))

  def create_visitor(
    self,
    page_id: str,
    *,
    email: Optional[str] = None,
    email_domain: Optional[str] = None,
    audience_group_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Visitor:
    """Lets an `email` address, or every address of an `email_domain`, open a private page."""
    return self._call(
      ops.create_visitor(
        page_id,
        email=email,
        email_domain=email_domain,
        audience_group_ids=audience_group_ids,
        idempotency_key=idempotency_key,
      )
    )

  def update_visitor(
    self, page_id: str, visitor_id: str, *, audience_group_ids: Optional[Sequence[str]] = None
  ) -> Visitor:
    """Changes the groups of a visitor."""
    return self._call(
      ops.update_visitor(page_id, visitor_id, audience_group_ids=audience_group_ids)
    )

  def delete_visitor(self, page_id: str, visitor_id: str) -> None:
    """Removes a visitor and ends their sessions."""
    self._call(ops.delete_visitor(page_id, visitor_id))

  def list_providers(self) -> List[Provider]:
    """The providers a component can follow."""
    return self._call(ops.list_providers())

  def list_audit_events(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AuditEvent]:
    """One page of the recorded changes of a page."""
    return self._call(ops.list_audit_events(page_id, cursor=cursor, limit=limit))

  def get_usage(self, page_id: str) -> Usage:
    """How much of the counted limits is used."""
    return self._call(ops.get_usage(page_id))


class AsyncStatusPagesClient:
  """The async counterpart of `StatusPagesClient`, with the same operations."""

  def __init__(
    self,
    endpoint: Optional[str] = None,
    credentials: Optional[CredentialsSource] = None,
    *,
    timeout: Optional[float] = 60.0,
    transport: Optional[httpx.AsyncBaseTransport] = None,
  ):
    self._sender = AsyncSender(
      "status-pages", _endpoint(endpoint), credentials, timeout, _FAILURES, transport
    )

  async def aclose(self) -> None:
    await self._sender.aclose()

  async def __aenter__(self) -> "AsyncStatusPagesClient":
    return self

  async def __aexit__(self, *exc_info) -> None:
    await self.aclose()

  async def _call(self, operation: Op[T]) -> T:
    return operation.read(await self._sender.send(operation.request))

  async def list_pages(
    self, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[StatusPage]:
    """One page of the project's status pages."""
    return await self._call(ops.list_pages(cursor=cursor, limit=limit))

  async def create_page(
    self,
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
  ) -> StatusPage:
    """Creates a status page in the draft state."""
    return await self._call(
      ops.create_page(
        name,
        slug,
        description=description,
        language=language,
        time_zone=time_zone,
        visibility=visibility,
        support_url=support_url,
        auto_incidents=auto_incidents,
        idempotency_key=idempotency_key,
      )
    )

  async def get_page(self, page_id: str) -> StatusPage:
    """A status page."""
    return await self._call(ops.get_page(page_id))

  async def update_page(
    self,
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
  ) -> StatusPage:
    """Changes fields of a status page; `support_url=None` removes it."""
    return await self._call(
      ops.update_page(
        page_id,
        name=name,
        slug=slug,
        description=description,
        language=language,
        time_zone=time_zone,
        visibility=visibility,
        support_url=support_url,
        auto_incidents=auto_incidents,
      )
    )

  async def delete_page(self, page_id: str) -> None:
    """Deletes a status page."""
    await self._call(ops.delete_page(page_id))

  async def publish_page(self, page_id: str) -> StatusPage:
    """Makes a status page reachable by visitors."""
    return await self._call(ops.publish_page(page_id))

  async def unpublish_page(self, page_id: str) -> StatusPage:
    """Returns a status page to the draft state."""
    return await self._call(ops.unpublish_page(page_id))

  async def set_page_logo(self, page_id: str, image: bytes, content_type: str) -> StatusPage:
    """Sets the logo: a PNG, JPEG or WebP image of at most 1 MB."""
    return await self._call(ops.set_page_logo(page_id, image, content_type))

  async def delete_page_logo(self, page_id: str) -> StatusPage:
    """Removes the logo."""
    return await self._call(ops.delete_page_logo(page_id))

  async def list_component_groups(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[ComponentGroup]:
    """One page of the component groups."""
    return await self._call(ops.list_component_groups(page_id, cursor=cursor, limit=limit))

  async def create_component_group(
    self, page_id: str, name: str, *, idempotency_key: Optional[str] = None
  ) -> ComponentGroup:
    """Creates a component group."""
    return await self._call(
      ops.create_component_group(page_id, name, idempotency_key=idempotency_key)
    )

  async def update_component_group(
    self, page_id: str, group_id: str, *, name: Optional[str] = None
  ) -> ComponentGroup:
    """Changes a component group."""
    return await self._call(ops.update_component_group(page_id, group_id, name=name))

  async def delete_component_group(self, page_id: str, group_id: str) -> None:
    """Deletes a component group."""
    await self._call(ops.delete_component_group(page_id, group_id))

  async def list_components(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Component]:
    """One page of the components."""
    return await self._call(ops.list_components(page_id, cursor=cursor, limit=limit))

  async def create_component(
    self,
    page_id: str,
    name: str,
    *,
    description: Optional[str] = None,
    group_id: Optional[str] = None,
    show_uptime: Optional[bool] = None,
    provider: Optional[ProviderLink] = None,
    idempotency_key: Optional[str] = None,
  ) -> Component:
    """Creates a component."""
    return await self._call(
      ops.create_component(
        page_id,
        name,
        description=description,
        group_id=group_id,
        show_uptime=show_uptime,
        provider=provider,
        idempotency_key=idempotency_key,
      )
    )

  async def get_component(self, page_id: str, component_id: str) -> Component:
    """A component."""
    return await self._call(ops.get_component(page_id, component_id))

  async def update_component(
    self,
    page_id: str,
    component_id: str,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    group_id: Union[str, None, Unset] = UNSET,
    show_uptime: Optional[bool] = None,
    provider: Union[ProviderLink, None, Unset] = UNSET,
  ) -> Component:
    """Changes a component; `group_id=None` takes it out of its group and `provider=None` stops following one."""
    return await self._call(
      ops.update_component(
        page_id,
        component_id,
        name=name,
        description=description,
        group_id=group_id,
        show_uptime=show_uptime,
        provider=provider,
      )
    )

  async def delete_component(self, page_id: str, component_id: str) -> None:
    """Deletes a component."""
    await self._call(ops.delete_component(page_id, component_id))

  async def set_component_status(
    self, page_id: str, component_id: str, status: Optional[ComponentStatus]
  ) -> Component:
    """Sets the status of a component by hand; `None` returns it to automatic."""
    return await self._call(ops.set_component_status(page_id, component_id, status))

  async def order_components(
    self, page_id: str, *, groups: Sequence[str], components: Sequence[ComponentPlacement]
  ) -> None:
    """Sets the order of groups and components, first to last."""
    await self._call(ops.order_components(page_id, groups=groups, components=components))

  async def list_incidents(
    self,
    page_id: str,
    *,
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
    state: Optional[IncidentFilter] = None,
  ) -> Page[Incident]:
    """One page of the incidents, all of them or those `open` or `resolved`."""
    return await self._call(ops.list_incidents(page_id, cursor=cursor, limit=limit, state=state))

  async def create_incident(
    self,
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
  ) -> Incident:
    """Opens an incident. Its components take the statuses given; subscribers are told unless `notify` is False."""
    return await self._call(
      ops.create_incident(
        page_id,
        title=title,
        impact=impact,
        state=state,
        body=body,
        components=components,
        notify=notify,
        started_at=started_at,
        idempotency_key=idempotency_key,
      )
    )

  async def get_incident(self, page_id: str, incident_id: str) -> Incident:
    """An incident with its messages."""
    return await self._call(ops.get_incident(page_id, incident_id))

  async def update_incident(
    self,
    page_id: str,
    incident_id: str,
    *,
    title: Optional[str] = None,
    impact: Optional[Impact] = None,
  ) -> Incident:
    """Changes the title or impact of an incident."""
    return await self._call(ops.update_incident(page_id, incident_id, title=title, impact=impact))

  async def delete_incident(self, page_id: str, incident_id: str) -> None:
    """Deletes an incident."""
    await self._call(ops.delete_incident(page_id, incident_id))

  async def create_incident_update(
    self,
    page_id: str,
    incident_id: str,
    *,
    state: IncidentState,
    body: str,
    notify: Optional[bool] = None,
    components: Optional[Sequence[AffectedComponent]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Incident:
    """Adds a message to an incident and moves it to the message's state; subscribers are told unless `notify` is False."""
    return await self._call(
      ops.create_incident_update(
        page_id,
        incident_id,
        state=state,
        body=body,
        notify=notify,
        components=components,
        idempotency_key=idempotency_key,
      )
    )

  async def edit_incident_update(
    self, page_id: str, incident_id: str, update_id: str, body: str
  ) -> Incident:
    """Corrects the text of a message; the earlier text is kept."""
    return await self._call(ops.edit_incident_update(page_id, incident_id, update_id, body))

  async def list_incident_templates(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[IncidentTemplate]:
    """One page of the incident templates."""
    return await self._call(ops.list_incident_templates(page_id, cursor=cursor, limit=limit))

  async def create_incident_template(
    self,
    page_id: str,
    *,
    name: str,
    title: str,
    impact: Impact,
    state: IncidentState,
    body: str,
    component_ids: Sequence[str] = (),
    idempotency_key: Optional[str] = None,
  ) -> IncidentTemplate:
    """Saves an incident template."""
    return await self._call(
      ops.create_incident_template(
        page_id,
        name=name,
        title=title,
        impact=impact,
        state=state,
        body=body,
        component_ids=component_ids,
        idempotency_key=idempotency_key,
      )
    )

  async def update_incident_template(
    self,
    page_id: str,
    template_id: str,
    *,
    name: Optional[str] = None,
    title: Optional[str] = None,
    impact: Optional[Impact] = None,
    state: Optional[IncidentState] = None,
    body: Optional[str] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> IncidentTemplate:
    """Changes an incident template."""
    return await self._call(
      ops.update_incident_template(
        page_id,
        template_id,
        name=name,
        title=title,
        impact=impact,
        state=state,
        body=body,
        component_ids=component_ids,
      )
    )

  async def delete_incident_template(self, page_id: str, template_id: str) -> None:
    """Deletes an incident template."""
    await self._call(ops.delete_incident_template(page_id, template_id))

  async def list_maintenances(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Maintenance]:
    """One page of the maintenances."""
    return await self._call(ops.list_maintenances(page_id, cursor=cursor, limit=limit))

  async def create_maintenance(
    self,
    page_id: str,
    *,
    title: str,
    starts_at: datetime,
    ends_at: datetime,
    body: str,
    component_ids: Sequence[str] = (),
    notify: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Maintenance:
    """Schedules a maintenance."""
    return await self._call(
      ops.create_maintenance(
        page_id,
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        body=body,
        component_ids=component_ids,
        notify=notify,
        idempotency_key=idempotency_key,
      )
    )

  async def get_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """A maintenance with its messages."""
    return await self._call(ops.get_maintenance(page_id, maintenance_id))

  async def update_maintenance(
    self,
    page_id: str,
    maintenance_id: str,
    *,
    title: Optional[str] = None,
    starts_at: Optional[datetime] = None,
    ends_at: Optional[datetime] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> Maintenance:
    """Changes a maintenance."""
    return await self._call(
      ops.update_maintenance(
        page_id,
        maintenance_id,
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        component_ids=component_ids,
      )
    )

  async def delete_maintenance(self, page_id: str, maintenance_id: str) -> None:
    """Deletes a maintenance."""
    await self._call(ops.delete_maintenance(page_id, maintenance_id))

  async def create_maintenance_update(
    self,
    page_id: str,
    maintenance_id: str,
    body: str,
    *,
    notify: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Maintenance:
    """Adds a message to a maintenance."""
    return await self._call(
      ops.create_maintenance_update(
        page_id, maintenance_id, body, notify=notify, idempotency_key=idempotency_key
      )
    )

  async def start_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Starts a scheduled maintenance now."""
    return await self._call(ops.start_maintenance(page_id, maintenance_id))

  async def complete_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Ends a running maintenance now."""
    return await self._call(ops.complete_maintenance(page_id, maintenance_id))

  async def cancel_maintenance(self, page_id: str, maintenance_id: str) -> Maintenance:
    """Calls a maintenance off."""
    return await self._call(ops.cancel_maintenance(page_id, maintenance_id))

  async def list_monitors(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Monitor]:
    """One page of the monitors."""
    return await self._call(ops.list_monitors(page_id, cursor=cursor, limit=limit))

  async def create_monitor(
    self,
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
  ) -> Monitor:
    """Creates a monitor; the service has a default for each argument that is left out."""
    return await self._call(
      ops.create_monitor(
        page_id,
        name=name,
        component_id=component_id,
        url=url,
        method=method,
        expected_status=expected_status,
        body_contains=body_contains,
        headers=headers,
        interval_seconds=interval_seconds,
        timeout_ms=timeout_ms,
        degraded_above_ms=degraded_above_ms,
        enabled=enabled,
        idempotency_key=idempotency_key,
      )
    )

  async def get_monitor(self, page_id: str, monitor_id: str) -> Monitor:
    """A monitor."""
    return await self._call(ops.get_monitor(page_id, monitor_id))

  async def update_monitor(
    self,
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
  ) -> Monitor:
    """Changes a monitor. `headers` replaces all of them and is needed again when the scheme, host or
    port of `url` changes; `body_contains=None` and `degraded_above_ms=None` remove the check."""
    return await self._call(
      ops.update_monitor(
        page_id,
        monitor_id,
        name=name,
        component_id=component_id,
        url=url,
        method=method,
        expected_status=expected_status,
        body_contains=body_contains,
        headers=headers,
        interval_seconds=interval_seconds,
        timeout_ms=timeout_ms,
        degraded_above_ms=degraded_above_ms,
        enabled=enabled,
      )
    )

  async def delete_monitor(self, page_id: str, monitor_id: str) -> None:
    """Deletes a monitor."""
    await self._call(ops.delete_monitor(page_id, monitor_id))

  async def list_check_results(
    self,
    page_id: str,
    monitor_id: str,
    *,
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
  ) -> Page[CheckResult]:
    """One page of the check results of a monitor, newest first."""
    return await self._call(ops.list_check_results(page_id, monitor_id, cursor=cursor, limit=limit))

  async def list_metrics(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Metric]:
    """One page of the metrics."""
    return await self._call(ops.list_metrics(page_id, cursor=cursor, limit=limit))

  async def create_metric(
    self,
    page_id: str,
    name: str,
    source: MetricSource,
    *,
    monitor_id: Optional[str] = None,
    unit: Optional[str] = None,
    visible: Optional[bool] = None,
    idempotency_key: Optional[str] = None,
  ) -> Metric:
    """Creates a metric: a `custom` one takes points from the project, a `monitor` one needs `monitor_id`."""
    return await self._call(
      ops.create_metric(
        page_id,
        name,
        source,
        monitor_id=monitor_id,
        unit=unit,
        visible=visible,
        idempotency_key=idempotency_key,
      )
    )

  async def update_metric(
    self,
    page_id: str,
    metric_id: str,
    *,
    name: Optional[str] = None,
    unit: Optional[str] = None,
    visible: Optional[bool] = None,
    position: Optional[int] = None,
  ) -> Metric:
    """Changes a metric."""
    return await self._call(
      ops.update_metric(
        page_id, metric_id, name=name, unit=unit, visible=visible, position=position
      )
    )

  async def delete_metric(self, page_id: str, metric_id: str) -> None:
    """Deletes a metric."""
    await self._call(ops.delete_metric(page_id, metric_id))

  async def put_metric_points(
    self, page_id: str, metric_id: str, points: Sequence[MetricPoint]
  ) -> None:
    """Sends points: at most 1000, none older than 24 hours."""
    await self._call(ops.put_metric_points(page_id, metric_id, points))

  async def get_metric_points(
    self,
    page_id: str,
    metric_id: str,
    *,
    from_: Optional[datetime] = None,
    to: Optional[datetime] = None,
    step_seconds: Optional[int] = None,
  ) -> MetricSeries:
    """The points of a metric from `from_` to `to`, averaged per step."""
    return await self._call(
      ops.get_metric_points(page_id, metric_id, from_=from_, to=to, step_seconds=step_seconds)
    )

  async def list_subscribers(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Subscriber]:
    """One page of the subscribers."""
    return await self._call(ops.list_subscribers(page_id, cursor=cursor, limit=limit))

  async def create_subscriber(
    self,
    page_id: str,
    channel: Channel,
    address: str,
    *,
    component_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Subscriber:
    """Adds a subscriber, who must confirm before messages go out. A new webhook subscriber comes with its `secret`."""
    return await self._call(
      ops.create_subscriber(
        page_id, channel, address, component_ids=component_ids, idempotency_key=idempotency_key
      )
    )

  async def delete_subscriber(self, page_id: str, subscriber_id: str) -> None:
    """Removes a subscriber."""
    await self._call(ops.delete_subscriber(page_id, subscriber_id))

  async def rotate_subscriber_secret(self, page_id: str, subscriber_id: str) -> WebhookSecret:
    """Replaces the secret of a webhook subscriber. It is shown this once."""
    return await self._call(ops.rotate_subscriber_secret(page_id, subscriber_id))

  async def list_domains(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Domain]:
    """One page of the custom domains."""
    return await self._call(ops.list_domains(page_id, cursor=cursor, limit=limit))

  async def create_domain(
    self, page_id: str, host: str, *, idempotency_key: Optional[str] = None
  ) -> Domain:
    """Adds a custom domain."""
    return await self._call(ops.create_domain(page_id, host, idempotency_key=idempotency_key))

  async def delete_domain(self, page_id: str, domain_id: str) -> None:
    """Removes a custom domain."""
    await self._call(ops.delete_domain(page_id, domain_id))

  async def check_domain(self, page_id: str, domain_id: str) -> Domain:
    """Checks the DNS records of a domain now."""
    return await self._call(ops.check_domain(page_id, domain_id))

  async def list_audience_groups(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AudienceGroup]:
    """One page of the audience groups."""
    return await self._call(ops.list_audience_groups(page_id, cursor=cursor, limit=limit))

  async def create_audience_group(
    self,
    page_id: str,
    name: str,
    *,
    component_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> AudienceGroup:
    """Creates an audience group."""
    return await self._call(
      ops.create_audience_group(
        page_id, name, component_ids=component_ids, idempotency_key=idempotency_key
      )
    )

  async def update_audience_group(
    self,
    page_id: str,
    group_id: str,
    *,
    name: Optional[str] = None,
    component_ids: Optional[Sequence[str]] = None,
  ) -> AudienceGroup:
    """Changes an audience group."""
    return await self._call(
      ops.update_audience_group(page_id, group_id, name=name, component_ids=component_ids)
    )

  async def delete_audience_group(self, page_id: str, group_id: str) -> None:
    """Deletes an audience group."""
    await self._call(ops.delete_audience_group(page_id, group_id))

  async def list_visitors(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Visitor]:
    """One page of the visitors of a private page."""
    return await self._call(ops.list_visitors(page_id, cursor=cursor, limit=limit))

  async def create_visitor(
    self,
    page_id: str,
    *,
    email: Optional[str] = None,
    email_domain: Optional[str] = None,
    audience_group_ids: Optional[Sequence[str]] = None,
    idempotency_key: Optional[str] = None,
  ) -> Visitor:
    """Lets an `email` address, or every address of an `email_domain`, open a private page."""
    return await self._call(
      ops.create_visitor(
        page_id,
        email=email,
        email_domain=email_domain,
        audience_group_ids=audience_group_ids,
        idempotency_key=idempotency_key,
      )
    )

  async def update_visitor(
    self, page_id: str, visitor_id: str, *, audience_group_ids: Optional[Sequence[str]] = None
  ) -> Visitor:
    """Changes the groups of a visitor."""
    return await self._call(
      ops.update_visitor(page_id, visitor_id, audience_group_ids=audience_group_ids)
    )

  async def delete_visitor(self, page_id: str, visitor_id: str) -> None:
    """Removes a visitor and ends their sessions."""
    await self._call(ops.delete_visitor(page_id, visitor_id))

  async def list_providers(self) -> List[Provider]:
    """The providers a component can follow."""
    return await self._call(ops.list_providers())

  async def list_audit_events(
    self, page_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AuditEvent]:
    """One page of the recorded changes of a page."""
    return await self._call(ops.list_audit_events(page_id, cursor=cursor, limit=limit))

  async def get_usage(self, page_id: str) -> Usage:
    """How much of the counted limits is used."""
    return await self._call(ops.get_usage(page_id))
