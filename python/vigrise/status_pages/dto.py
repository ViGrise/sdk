"""The objects of the service and the values requests take."""

from dataclasses import dataclass, field, fields
from datetime import datetime
from typing import Any, Dict, List, Optional, Union, get_args, get_origin, get_type_hints

from ..auth.sts import parse_timestamp
from .enums import (
  CheckError,
  Channel,
  ComponentStatus,
  DomainProblem,
  DomainState,
  Impact,
  IncidentState,
  Language,
  MaintenanceState,
  MetricSource,
  MonitorMethod,
  PageState,
  PausedReason,
  StatusSource,
  SubscriberState,
  UpdateAuthor,
  Visibility,
)


def _decode(kind: Any, value: Any) -> Any:
  """`value` of a parsed answer as the type `kind`."""
  if get_origin(kind) is Union:
    if value is None:
      return None
    kind = next(option for option in get_args(kind) if option is not type(None))
  if get_origin(kind) is list:
    return [_decode(get_args(kind)[0], item) for item in value]
  if kind is datetime:
    return parse_timestamp(value)
  if isinstance(kind, type):
    if issubclass(kind, _Object):
      return kind.from_dict(value)
    if issubclass(kind, str) and kind is not str:
      return kind(value)
  return value


class _Object:
  @classmethod
  def from_dict(cls, data: Dict[str, Any]):
    """The object of a parsed answer; fields added later are left out. A required field that is
    missing or null raises `KeyError`."""
    kinds = get_type_hints(cls)
    values = {}
    for f in fields(cls):
      kind, value = kinds[f.name], data.get(f.name)
      if value is None and kind is not Any and type(None) not in get_args(kind):
        raise KeyError(f"{cls.__name__}.{f.name} is missing")
      values[f.name] = _decode(kind, value)
    return cls(**values)


@dataclass(frozen=True)
class _Resource(_Object):
  id: str
  created_at: datetime
  updated_at: datetime


@dataclass(frozen=True)
class StatusPage(_Resource):
  name: str
  # First label of the page's host.
  slug: str
  # Address visitors open.
  url: str
  description: str
  language: Language
  time_zone: str
  state: PageState
  visibility: Visibility
  logo_url: Optional[str]
  support_url: Optional[str]
  # Whether monitors open incidents.
  auto_incidents: bool
  # Worst status of its components.
  status: ComponentStatus
  published_at: Optional[datetime]
  suspended_reason: Optional[str]


@dataclass(frozen=True)
class ComponentGroup(_Resource):
  name: str
  position: int


@dataclass(frozen=True)
class ProviderLink(_Object):
  """A component of a provider that a component follows."""

  provider_id: str
  component_id: str


@dataclass(frozen=True)
class Component(_Resource):
  name: str
  description: str
  group_id: Optional[str]
  # Place in its group.
  position: int
  status: ComponentStatus
  status_source: StatusSource
  provider: Optional[ProviderLink]
  show_uptime: bool
  # Uptime of the last 90 days in percent.
  uptime_90d: Optional[float]


@dataclass(frozen=True)
class ComponentPlacement:
  """Where a component goes in an order; `group_id` None is no group."""

  id: str
  group_id: Optional[str]


@dataclass(frozen=True)
class AffectedComponent(_Object):
  """A component an incident affects and the status it gets."""

  id: str
  status: ComponentStatus


@dataclass(frozen=True)
class IncidentUpdate(_Resource):
  state: IncidentState
  body: str
  # When the text was corrected.
  edited_at: Optional[datetime]
  author: UpdateAuthor


@dataclass(frozen=True)
class Incident(_Resource):
  title: str
  impact: Impact
  state: IncidentState
  # Whether a monitor opened it.
  automatic: bool
  started_at: datetime
  resolved_at: Optional[datetime]
  components: List[AffectedComponent]
  # Newest first. A list holds the latest 3, each text cut after 2,000 characters; the incident
  # read by itself holds all in full.
  updates: List[IncidentUpdate]
  # How many updates it has.
  updates_count: int


@dataclass(frozen=True)
class IncidentTemplate(_Resource):
  name: str
  title: str
  impact: Impact
  state: IncidentState
  body: str
  component_ids: List[str]


@dataclass(frozen=True)
class MaintenanceUpdate(_Resource):
  body: str


@dataclass(frozen=True)
class Maintenance(_Resource):
  title: str
  state: MaintenanceState
  starts_at: datetime
  ends_at: datetime
  component_ids: List[str]
  # Newest first. A list holds the latest 3, each text cut after 2,000 characters; the
  # maintenance read by itself holds all in full.
  updates: List[MaintenanceUpdate]
  # How many updates it has.
  updates_count: int


@dataclass(frozen=True)
class Monitor(_Resource):
  name: str
  component_id: str
  url: str
  method: MonitorMethod
  # Such as `2xx` or `301`.
  expected_status: List[str]
  body_contains: Optional[str]
  # Names of the request headers; the values are never returned.
  header_names: List[str]
  # The chosen time between checks.
  interval_seconds: int
  # The time between checks as they run; longer than the chosen one while the plan allows no
  # shorter.
  effective_interval_seconds: int
  timeout_ms: int
  degraded_above_ms: Optional[int]
  enabled: bool
  paused_reason: Optional[PausedReason]
  status: ComponentStatus
  last_checked_at: Optional[datetime]


@dataclass(frozen=True)
class CheckResult(_Object):
  at: datetime
  probe: str
  ok: bool
  status_code: Optional[int]
  latency_ms: Optional[int]
  error: Optional[CheckError]


@dataclass(frozen=True)
class Metric(_Resource):
  name: str
  unit: str
  source: MetricSource
  monitor_id: Optional[str]
  visible: bool
  position: int


@dataclass(frozen=True)
class MetricPoint(_Object):
  at: datetime
  value: float


@dataclass(frozen=True)
class MetricSeries(_Object):
  """The points of a metric over a span."""

  # Length of one averaged step, in seconds.
  step_seconds: int
  # Oldest first; `at` is the start of a step.
  points: List[MetricPoint]

  @classmethod
  def from_dict(cls, data: Dict[str, Any]) -> "MetricSeries":
    return cls(data["step"], [MetricPoint.from_dict(point) for point in data["points"]])


@dataclass(frozen=True)
class Subscriber(_Resource):
  channel: Channel
  # The email address, or the host and last four characters of other addresses.
  address: str
  state: SubscriberState
  # Empty means all components.
  component_ids: List[str]
  confirmed_at: Optional[datetime]
  # The secret that signs its webhooks, in the answer that creates a webhook subscriber and in no
  # other; a repeated creation leaves it out.
  secret: Optional[str] = field(default=None, repr=False)


@dataclass(frozen=True)
class WebhookSecret(_Object):
  # `whsec_` followed by base64.
  secret: str = field(repr=False)


@dataclass(frozen=True)
class Domain(_Resource):
  # A subdomain of the customer.
  host: str
  state: DomainState
  # Target of the one CNAME record to set for the host: the address of the page. The record must
  # not be proxied, and needs the new target after the slug of the page changes.
  cname_target: str
  # What the record named at the last check.
  current_target: Optional[str]
  checked_at: Optional[datetime]
  problem: Optional[DomainProblem]


@dataclass(frozen=True)
class AudienceGroup(_Resource):
  name: str
  component_ids: List[str]


@dataclass(frozen=True)
class Visitor(_Resource):
  email: Optional[str]
  email_domain: Optional[str]
  # Empty means the whole page.
  audience_group_ids: List[str]
  last_seen_at: Optional[datetime]


@dataclass(frozen=True)
class ProviderComponent(_Object):
  id: str
  name: str


@dataclass(frozen=True)
class Provider(_Object):
  id: str
  name: str
  components: List[ProviderComponent]


@dataclass(frozen=True)
class AuditEvent(_Object):
  id: str
  created_at: datetime
  action: str
  target_id: str
  actor_vrn: str
  # The person behind a role session.
  source_identity: Optional[str]
  # What changed, with the keys as they were recorded.
  details: Any


@dataclass(frozen=True)
class UsageCount(_Object):
  used: int
  # None when there is no limit.
  limit: Optional[int]


@dataclass(frozen=True)
class Usage(_Object):
  components: UsageCount
  monitors: UsageCount
  confirmed_subscribers: UsageCount


@dataclass(frozen=True)
class WebhookPage(_Object):
  """The page a webhook message is about."""

  id: str
  name: str
  url: str


@dataclass(frozen=True)
class WebhookIncidentComponent(_Object):
  id: str
  name: str
  status: ComponentStatus


@dataclass(frozen=True)
class WebhookIncidentUpdate(_Object):
  id: str
  state: IncidentState
  body: str
  created_at: datetime


@dataclass(frozen=True)
class WebhookIncident(_Object):
  """An incident as the subscriber may see it."""

  id: str
  title: str
  impact: Impact
  state: IncidentState
  started_at: datetime
  resolved_at: Optional[datetime]
  url: str
  components: List[WebhookIncidentComponent]
  # Newest first.
  updates: List[WebhookIncidentUpdate]


@dataclass(frozen=True)
class WebhookMaintenanceComponent(_Object):
  id: str
  name: str


@dataclass(frozen=True)
class WebhookMaintenanceUpdate(_Object):
  id: str
  body: str
  created_at: datetime


@dataclass(frozen=True)
class WebhookMaintenance(_Object):
  """A maintenance as the subscriber may see it."""

  id: str
  title: str
  state: MaintenanceState
  starts_at: datetime
  ends_at: datetime
  url: str
  components: List[WebhookMaintenanceComponent]
  # Newest first.
  updates: List[WebhookMaintenanceUpdate]


@dataclass(frozen=True)
class SubscriptionConfirmData(_Object):
  """The data of `subscription.confirm`."""

  page: WebhookPage
  # Where the subscription is confirmed.
  confirm_url: str = field(repr=False)


@dataclass(frozen=True)
class IncidentEventData(_Object):
  """The data of `incident.created`, `incident.updated` and `incident.resolved`."""

  page: WebhookPage
  incident: WebhookIncident
  # Where the receiver leaves.
  unsubscribe_url: str = field(repr=False)


@dataclass(frozen=True)
class MaintenanceEventData(_Object):
  """The data of the `maintenance.` messages."""

  page: WebhookPage
  maintenance: WebhookMaintenance
  # Where the receiver leaves.
  unsubscribe_url: str = field(repr=False)


@dataclass(frozen=True)
class WebhookEvent:
  # Id of the delivery, from the `webhook-id` header.
  id: str
  # What happened, such as `incident.created`.
  type: str
  timestamp: datetime
  # The data of a known type; a `dict` as the service sent it for any other.
  data: Union[SubscriptionConfirmData, IncidentEventData, MaintenanceEventData, Any]

  def __repr__(self) -> str:
    data = self.data
    if isinstance(data, dict):
      data = {
        name: "<redacted>" if name in ("confirm_url", "unsubscribe_url") else value
        for name, value in data.items()
      }
    return (
      f"WebhookEvent(id={self.id!r}, type={self.type!r}, "
      f"timestamp={self.timestamp!r}, data={data!r})"
    )
