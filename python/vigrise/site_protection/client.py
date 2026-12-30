from datetime import date
from typing import Optional, Sequence, TypeVar, Union

import httpx

from .._common.endpoint import resolve_endpoint
from .._common.optional import UNSET, Unset
from .._common.pagination import Page
from .._common.senders import AsyncSender, Failures, SyncSender
from ..auth.credentials import CredentialsSource
from . import operations as ops
from .dto import AuditEvent, CaptchaOptions, Site, SiteWithSecret, Statistics, Usage
from .enums import CaptchaMode, CaptchaType, HighRiskAction, Strictness
from .errors import SiteProtectionSigningError, SiteProtectionTransportError, error_from_response
from .operations import Op

T = TypeVar("T")

_FAILURES = Failures(SiteProtectionSigningError, SiteProtectionTransportError, error_from_response)


class SiteProtectionClient:
  """A client for the sites of a project. Every call is VGR4-signed for the `site-protection` service.

  `endpoint` falls back to `VIGRISE_ENDPOINT_URL_SITE_PROTECTION`, `VIGRISE_ENDPOINT_URL` and then
  `https://site-protection-api.vigrise.com`."""

  def __init__(
    self,
    endpoint: Optional[str] = None,
    credentials: Optional[CredentialsSource] = None,
    *,
    timeout: Optional[float] = 60.0,
    transport: Optional[httpx.BaseTransport] = None,
  ):
    self._sender = SyncSender(
      "site-protection",
      resolve_endpoint("site-protection", endpoint),
      credentials,
      timeout,
      _FAILURES,
      transport,
    )

  def close(self) -> None:
    self._sender.close()

  def __enter__(self) -> "SiteProtectionClient":
    return self

  def __exit__(self, *exc_info) -> None:
    self.close()

  def _call(self, operation: Op[T]) -> T:
    return operation.read(self._sender.send(operation.request))

  def list_sites(self, *, cursor: Optional[str] = None, limit: Optional[int] = None) -> Page[Site]:
    """One page of the sites of the project."""
    return self._call(ops.list_sites(cursor=cursor, limit=limit))

  def create_site(
    self,
    name: str,
    hostnames: Sequence[str],
    *,
    development: Optional[bool] = None,
    captcha: Optional[CaptchaOptions] = None,
    idempotency_key: Optional[str] = None,
  ) -> SiteWithSecret:
    """Creates a site. The answer holds its secret, which is shown this once."""
    return self._call(
      ops.create_site(
        name, hostnames, development=development, captcha=captcha, idempotency_key=idempotency_key
      )
    )

  def get_site(self, site_id: str) -> Site:
    """A site."""
    return self._call(ops.get_site(site_id))

  def update_site(
    self,
    site_id: str,
    *,
    name: Optional[str] = None,
    hostnames: Optional[Sequence[str]] = None,
    development: Optional[bool] = None,
  ) -> Site:
    """Changes the name, hostnames or development setting of a site."""
    return self._call(
      ops.update_site(site_id, name=name, hostnames=hostnames, development=development)
    )

  def update_captcha(
    self,
    site_id: str,
    *,
    mode: Optional[CaptchaMode] = None,
    types: Union[Sequence[CaptchaType], None, Unset] = UNSET,
    strictness: Optional[Strictness] = None,
    at_high_risk: Optional[HighRiskAction] = None,
  ) -> Site:
    """Changes the captcha settings; `types=None` returns to the default of the service."""
    return self._call(
      ops.update_captcha(
        site_id, mode=mode, types=types, strictness=strictness, at_high_risk=at_high_risk
      )
    )

  def delete_site(self, site_id: str) -> None:
    """Deletes a site; its widget and secrets stop within a minute."""
    return self._call(ops.delete_site(site_id))

  def rotate_secret(
    self, site_id: str, *, previous_expires_in: Optional[int] = None
  ) -> SiteWithSecret:
    """Gives a site a new secret, shown this once, beside the previous one."""
    return self._call(ops.rotate_secret(site_id, previous_expires_in=previous_expires_in))

  def end_secret(self, site_id: str, secret_id: str) -> None:
    """Ends a secret at once. The last valid one stays."""
    return self._call(ops.end_secret(site_id, secret_id))

  def statistics(
    self, site_id: str, *, from_: Optional[date] = None, to: Optional[date] = None
  ) -> Statistics:
    """What happened on a site, day by day."""
    return self._call(ops.statistics(site_id, from_=from_, to=to))

  def audit_events(
    self, site_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AuditEvent]:
    """One page of the recorded changes of a site, newest first."""
    return self._call(ops.audit_events(site_id, cursor=cursor, limit=limit))

  def usage(self) -> Usage:
    """How much of the limits of the project is used."""
    return self._call(ops.usage())


class AsyncSiteProtectionClient:
  """The async form of `SiteProtectionClient`."""

  def __init__(
    self,
    endpoint: Optional[str] = None,
    credentials: Optional[CredentialsSource] = None,
    *,
    timeout: Optional[float] = 60.0,
    transport: Optional[httpx.AsyncBaseTransport] = None,
  ):
    self._sender = AsyncSender(
      "site-protection",
      resolve_endpoint("site-protection", endpoint),
      credentials,
      timeout,
      _FAILURES,
      transport,
    )

  async def aclose(self) -> None:
    await self._sender.aclose()

  async def __aenter__(self) -> "AsyncSiteProtectionClient":
    return self

  async def __aexit__(self, *exc_info) -> None:
    await self.aclose()

  async def _call(self, operation: Op[T]) -> T:
    return operation.read(await self._sender.send(operation.request))

  async def list_sites(
    self, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[Site]:
    """One page of the sites of the project."""
    return await self._call(ops.list_sites(cursor=cursor, limit=limit))

  async def create_site(
    self,
    name: str,
    hostnames: Sequence[str],
    *,
    development: Optional[bool] = None,
    captcha: Optional[CaptchaOptions] = None,
    idempotency_key: Optional[str] = None,
  ) -> SiteWithSecret:
    """Creates a site. The answer holds its secret, which is shown this once."""
    return await self._call(
      ops.create_site(
        name, hostnames, development=development, captcha=captcha, idempotency_key=idempotency_key
      )
    )

  async def get_site(self, site_id: str) -> Site:
    """A site."""
    return await self._call(ops.get_site(site_id))

  async def update_site(
    self,
    site_id: str,
    *,
    name: Optional[str] = None,
    hostnames: Optional[Sequence[str]] = None,
    development: Optional[bool] = None,
  ) -> Site:
    """Changes the name, hostnames or development setting of a site."""
    return await self._call(
      ops.update_site(site_id, name=name, hostnames=hostnames, development=development)
    )

  async def update_captcha(
    self,
    site_id: str,
    *,
    mode: Optional[CaptchaMode] = None,
    types: Union[Sequence[CaptchaType], None, Unset] = UNSET,
    strictness: Optional[Strictness] = None,
    at_high_risk: Optional[HighRiskAction] = None,
  ) -> Site:
    """Changes the captcha settings; `types=None` returns to the default of the service."""
    return await self._call(
      ops.update_captcha(
        site_id, mode=mode, types=types, strictness=strictness, at_high_risk=at_high_risk
      )
    )

  async def delete_site(self, site_id: str) -> None:
    """Deletes a site; its widget and secrets stop within a minute."""
    return await self._call(ops.delete_site(site_id))

  async def rotate_secret(
    self, site_id: str, *, previous_expires_in: Optional[int] = None
  ) -> SiteWithSecret:
    """Gives a site a new secret, shown this once, beside the previous one."""
    return await self._call(ops.rotate_secret(site_id, previous_expires_in=previous_expires_in))

  async def end_secret(self, site_id: str, secret_id: str) -> None:
    """Ends a secret at once. The last valid one stays."""
    return await self._call(ops.end_secret(site_id, secret_id))

  async def statistics(
    self, site_id: str, *, from_: Optional[date] = None, to: Optional[date] = None
  ) -> Statistics:
    """What happened on a site, day by day."""
    return await self._call(ops.statistics(site_id, from_=from_, to=to))

  async def audit_events(
    self, site_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
  ) -> Page[AuditEvent]:
    """One page of the recorded changes of a site, newest first."""
    return await self._call(ops.audit_events(site_id, cursor=cursor, limit=limit))

  async def usage(self) -> Usage:
    """How much of the limits of the project is used."""
    return await self._call(ops.usage())
