"""The objects of the service and the values requests take."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from .._common.objects import Object
from .enums import CaptchaMode, CaptchaType, HighRiskAction, SiteState, Strictness


@dataclass(frozen=True)
class CaptchaSettings(Object):
  mode: CaptchaMode
  # Challenges in use; None is the default of the service.
  types: Optional[List[CaptchaType]]
  strictness: Strictness
  at_high_risk: HighRiskAction


@dataclass(frozen=True)
class CaptchaOptions:
  """The captcha settings of a new site; a field that is None takes the default of the service."""

  mode: Optional[CaptchaMode] = None
  types: Optional[List[CaptchaType]] = None
  strictness: Optional[Strictness] = None
  at_high_risk: Optional[HighRiskAction] = None


@dataclass(frozen=True)
class SiteSecret(Object):
  """A valid secret of a site, without its value."""

  id: str
  # The end of its value.
  last_four: str
  created_at: datetime
  # None while it has no end.
  expires_at: Optional[datetime]


@dataclass(frozen=True)
class Site(Object):
  """A site that shows the captcha."""

  id: str
  name: str
  # Public key of the widget.
  site_key: str
  state: SiteState
  # Whether the hostnames are local ones alone, such as `localhost`.
  development: bool
  # Hosts that may show the widget; `*.` before a host covers its subdomains.
  hostnames: List[str]
  captcha: CaptchaSettings
  secrets: List[SiteSecret]
  created_at: datetime
  updated_at: datetime


@dataclass(frozen=True)
class SiteWithSecret(Object):
  """A site with a secret that is shown once."""

  site: Site
  # None when a create is repeated with its idempotency key.
  secret: Optional[str] = field(default=None, repr=False)


@dataclass(frozen=True)
class TypeStatistics(Object):
  type: CaptchaType
  shown: int
  solved: int
  # Wrong answers of a puzzle.
  missed: int
  # Solutions that came unusually soon.
  fast: int


@dataclass(frozen=True)
class StatisticsDay(Object):
  day: date
  types: List[TypeStatistics]
  # Accepted tokens.
  verified: int
  # Refused verifications by error code.
  refused: Dict[str, int]
  # Visitors that got no challenge.
  refused_challenges: int


@dataclass(frozen=True)
class Statistics:
  from_: date
  to: date
  days: List[StatisticsDay]

  @classmethod
  def from_dict(cls, data: Dict[str, Any]) -> "Statistics":
    return cls(
      date.fromisoformat(data["from"]),
      date.fromisoformat(data["to"]),
      [StatisticsDay.from_dict(day) for day in data["days"]],
    )


@dataclass(frozen=True)
class SiteUsage(Object):
  used: int
  # None without a limit.
  limit: Optional[int]


@dataclass(frozen=True)
class VerificationUsage(Object):
  # Month in UTC, such as `2026-12`.
  month: str
  used: int
  limit: Optional[int]


@dataclass(frozen=True)
class Usage(Object):
  sites: SiteUsage
  verifications: VerificationUsage


@dataclass(frozen=True)
class AuditDetails(Object):
  # Names of the changed fields.
  fields: List[str]
  # Values of the fields that every reader may see.
  values: Optional[Dict[str, Any]]


@dataclass(frozen=True)
class AuditEvent(Object):
  id: str
  action: str
  # The site or secret it changed.
  target_id: str
  # Who did it, or `operator` for a change by the operator of the service.
  actor_vrn: str
  # The person behind a role session.
  source_identity: Optional[str]
  details: AuditDetails
  created_at: datetime
