"""Strings the Status Pages service sends and takes."""

from .._common.open_enum import OpenEnum


class ComponentStatus(OpenEnum):
  """State of a component, and the worst of them for a page."""

  OPERATIONAL = "operational"
  DEGRADED = "degraded"
  PARTIAL_OUTAGE = "partial_outage"
  MAJOR_OUTAGE = "major_outage"
  MAINTENANCE = "maintenance"
  NO_DATA = "no_data"


class StatusSource(OpenEnum):
  """Where the status of a component comes from."""

  PERSON = "person"
  MAINTENANCE = "maintenance"
  MONITOR = "monitor"
  PROVIDER = "provider"
  DEFAULT = "default"


class Impact(OpenEnum):
  NONE = "none"
  MINOR = "minor"
  MAJOR = "major"
  CRITICAL = "critical"


class IncidentState(OpenEnum):
  INVESTIGATING = "investigating"
  IDENTIFIED = "identified"
  MONITORING = "monitoring"
  RESOLVED = "resolved"


class IncidentFilter(OpenEnum):
  OPEN = "open"
  RESOLVED = "resolved"


class UpdateAuthor(OpenEnum):
  PERSON = "person"
  MONITOR = "monitor"


class MaintenanceState(OpenEnum):
  SCHEDULED = "scheduled"
  IN_PROGRESS = "in_progress"
  COMPLETED = "completed"
  CANCELLED = "cancelled"


class PageState(OpenEnum):
  DRAFT = "draft"
  PUBLISHED = "published"
  SUSPENDED = "suspended"


class Visibility(OpenEnum):
  PUBLIC = "public"
  PRIVATE = "private"


class Language(OpenEnum):
  EN = "en"
  VI = "vi"


class Channel(OpenEnum):
  EMAIL = "email"
  WEBHOOK = "webhook"
  SLACK = "slack"
  TEAMS = "teams"


class SubscriberState(OpenEnum):
  PENDING = "pending"
  CONFIRMED = "confirmed"
  UNSUBSCRIBED = "unsubscribed"


class DomainState(OpenEnum):
  PENDING = "pending"
  ACTIVE = "active"
  FAILING = "failing"
  STOPPED = "stopped"


class DomainProblem(OpenEnum):
  """What the last check of a domain found wrong."""

  NO_RECORD = "no_record"
  WRONG_TARGET = "wrong_target"
  # The host answers with addresses of Cloudflare and shows no CNAME.
  PROXIED = "proxied"
  LOOKUP_FAILED = "lookup_failed"
  # Cloudflare has not issued a certificate for the host yet.
  CERTIFICATE = "certificate"
  # Cloudflare could not be reached or refused the host.
  PROVIDER = "provider"


class MetricSource(OpenEnum):
  MONITOR = "monitor"
  CUSTOM = "custom"


class MonitorMethod(OpenEnum):
  GET = "GET"
  HEAD = "HEAD"


class PausedReason(OpenEnum):
  LIMIT = "limit"


class CheckError(OpenEnum):
  """Why a check failed."""

  DNS = "dns"
  CONNECT = "connect"
  TLS = "tls"
  TIMEOUT = "timeout"
  STATUS = "status"
  BODY = "body"
  REFUSED_ADDRESS = "refused_address"
  REDIRECTS = "redirects"
