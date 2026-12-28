"""Client for ViGrise Status Pages and verification of its webhooks."""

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
  IncidentUpdate,
  Maintenance,
  MaintenanceUpdate,
  Metric,
  MetricPoint,
  Monitor,
  Provider,
  ProviderComponent,
  ProviderLink,
  StatusPage,
  Subscriber,
  Usage,
  UsageCount,
  Visitor,
  WebhookEvent,
  WebhookSecret,
  WebhookSecretInfo,
)
from .enums import (
  Channel,
  CheckError,
  ComponentStatus,
  DomainState,
  Impact,
  IncidentFilter,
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
from .errors import (
  StatusPagesError,
  StatusPagesServiceError,
  StatusPagesSigningError,
  StatusPagesTransportError,
)
from .webhook import WebhookVerificationError, verify_webhook, verify_webhook_signature

_CLIENT_NAMES = ("AsyncStatusPagesClient", "StatusPagesClient")
_OPERATION_NAMES = ("UNSET", "Unset")

__all__ = [
  "AffectedComponent",
  "AsyncStatusPagesClient",
  "AudienceGroup",
  "AuditEvent",
  "Channel",
  "CheckError",
  "CheckResult",
  "Component",
  "ComponentGroup",
  "ComponentPlacement",
  "ComponentStatus",
  "Domain",
  "DomainState",
  "Impact",
  "Incident",
  "IncidentFilter",
  "IncidentState",
  "IncidentTemplate",
  "IncidentUpdate",
  "Language",
  "Maintenance",
  "MaintenanceState",
  "MaintenanceUpdate",
  "Metric",
  "MetricPoint",
  "MetricSource",
  "Monitor",
  "MonitorMethod",
  "Page",
  "PageState",
  "PausedReason",
  "Provider",
  "ProviderComponent",
  "ProviderLink",
  "StatusPage",
  "StatusPagesClient",
  "StatusPagesError",
  "StatusPagesServiceError",
  "StatusPagesSigningError",
  "StatusPagesTransportError",
  "StatusSource",
  "Subscriber",
  "SubscriberState",
  "UNSET",
  "Unset",
  "UpdateAuthor",
  "Usage",
  "UsageCount",
  "Visibility",
  "Visitor",
  "WebhookEvent",
  "WebhookSecret",
  "WebhookSecretInfo",
  "WebhookVerificationError",
  "verify_webhook",
  "verify_webhook_signature",
]


def __getattr__(name):
  # The clients import httpx; webhook verification works without it.
  if name in _CLIENT_NAMES:
    from . import client

    return getattr(client, name)
  if name in _OPERATION_NAMES:
    from . import operations

    return getattr(operations, name)
  raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
