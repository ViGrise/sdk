"""What each operation sends and how it reads the answer. The sync and async clients share these."""

from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Dict, Generic, Optional, Sequence, TypeVar, Union

import httpx

from .._common.http import Request, json_request, query_pairs, segment
from .._common.optional import UNSET, Unset, given, present
from .._common.pagination import Page
from .dto import AuditEvent, CaptchaOptions, Site, SiteWithSecret, Statistics, Usage
from .enums import CaptchaMode, CaptchaType, HighRiskAction, Strictness
from .errors import SiteProtectionError, SiteProtectionTransportError

T = TypeVar("T")


@dataclass(frozen=True)
class Op(Generic[T]):
  request: Request
  parse: Callable[[Any], T]
  # Whether the answer has a body to read; one without is complete on `204` alone.
  answers: bool = True

  def read(self, response: httpx.Response) -> T:
    """The parsed answer; one that does not have the shape of the operation is a transport failure."""
    if not self.answers:
      if response.status_code != 204:
        raise SiteProtectionTransportError(
          f"the answer to a delete has status {response.status_code}"
        )
      return None
    try:
      return self.parse(response.json())
    except (KeyError, TypeError, ValueError, AttributeError):
      pass
    # Raised outside the handler, the failure chains no error that quotes a body with a secret.
    raise SiteProtectionTransportError("the answer is not the expected object")


def _site(site_id: str, *rest: str) -> str:
  """The path of a site, or of what lies under it; every part of `rest` is encoded."""
  parts = [site_id, *rest]
  # A URL drops or folds these segments, so the request would reach another route.
  if any(part in ("", ".", "..") for part in parts):
    raise SiteProtectionError("an id is empty, `.` or `..`")
  return "/".join(["/v1/sites", *map(segment, parts)])


def _one(kind, method: str, path: str, body: Any = None, key: Optional[str] = None) -> Op:
  return Op(json_request(method, path, body, key), kind.from_dict)


def _nothing(path: str) -> Op[None]:
  return Op(json_request("DELETE", path), lambda data: None, answers=False)


def _list(kind, path: str, cursor: Optional[str], limit: Optional[int]) -> Op:
  def parse(data):
    return Page([kind.from_dict(item) for item in data["items"]], data.get("next_cursor"))

  query = query_pairs(cursor=cursor, limit=limit)
  return Op(json_request("GET", path, query=query), parse)


def _with_secret(path: str, body: Any, key: Optional[str] = None, repeatable: bool = False) -> Op:
  """A `POST` whose answer has a `secret`, which is None only where the call may be a repeat."""

  def parse(data):
    secret = data["secret"]
    if not (isinstance(secret, str) or (repeatable and secret is None)):
      raise ValueError("the answer holds no secret")
    return SiteWithSecret.from_dict(data)

  return Op(json_request("POST", path, body, key), parse)


def _text(value: Any) -> Optional[str]:
  return None if value is None else str(value)


def _types(types: Any) -> Any:
  return types if types is None or types is UNSET else [str(kind) for kind in types]


def list_sites(*, cursor: Optional[str] = None, limit: Optional[int] = None) -> Op[Page[Site]]:
  """One page of the sites of the project."""
  return _list(Site, "/v1/sites", cursor, limit)


def create_site(
  name: str,
  hostnames: Sequence[str],
  *,
  development: Optional[bool] = None,
  captcha: Optional[CaptchaOptions] = None,
  idempotency_key: Optional[str] = None,
) -> Op[SiteWithSecret]:
  """Creates a site. The answer holds its secret, which is shown this once."""
  settings = None
  if captcha is not None:
    settings = given(
      mode=_text(captcha.mode),
      types=_types(captcha.types),
      strictness=_text(captcha.strictness),
      at_high_risk=_text(captcha.at_high_risk),
    )
  body = given(name=name, hostnames=list(hostnames), development=development, captcha=settings)
  return _with_secret("/v1/sites", body, idempotency_key, repeatable=True)


def get_site(site_id: str) -> Op[Site]:
  """A site."""
  return _one(Site, "GET", _site(site_id))


def update_site(
  site_id: str,
  *,
  name: Optional[str] = None,
  hostnames: Optional[Sequence[str]] = None,
  development: Optional[bool] = None,
) -> Op[Site]:
  """Changes the name, hostnames or development setting of a site."""
  body = given(
    name=name,
    hostnames=None if hostnames is None else list(hostnames),
    development=development,
  )
  return _one(Site, "PATCH", _site(site_id), body)


def update_captcha(
  site_id: str,
  *,
  mode: Optional[CaptchaMode] = None,
  types: Union[Sequence[CaptchaType], None, Unset] = UNSET,
  strictness: Optional[Strictness] = None,
  at_high_risk: Optional[HighRiskAction] = None,
) -> Op[Site]:
  """Changes the captcha settings; `types=None` returns to the default of the service."""
  body: Dict[str, Any] = dict(
    given(mode=_text(mode), strictness=_text(strictness), at_high_risk=_text(at_high_risk)),
    **present(types=_types(types)),
  )
  return _one(Site, "PATCH", _site(site_id, "captcha"), body)


def delete_site(site_id: str) -> Op[None]:
  """Deletes a site; its widget and secrets stop within a minute."""
  return _nothing(_site(site_id))


def rotate_secret(site_id: str, *, previous_expires_in: Optional[int] = None) -> Op[SiteWithSecret]:
  """Gives a site a new secret, shown this once; the previous one keeps working for
  `previous_expires_in` seconds, 0 to 604800 and a day by default."""
  body = given(previous_expires_in=previous_expires_in)
  return _with_secret(_site(site_id, "secrets"), body)


def end_secret(site_id: str, secret_id: str) -> Op[None]:
  """Ends a secret at once. The last valid one stays."""
  return _nothing(_site(site_id, "secrets", secret_id))


def statistics(
  site_id: str, *, from_: Optional[date] = None, to: Optional[date] = None
) -> Op[Statistics]:
  """What happened on a site, day by day; at most 92 days and the last 30 by default."""
  query = query_pairs(**{"from": from_, "to": to})
  request = json_request("GET", _site(site_id, "statistics"), query=query)
  return Op(request, Statistics.from_dict)


def audit_events(
  site_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None
) -> Op[Page[AuditEvent]]:
  """One page of the recorded changes of a site, newest first."""
  return _list(AuditEvent, _site(site_id, "audit-events"), cursor, limit)


def usage() -> Op[Usage]:
  """How much of the limits of the project is used."""
  return _one(Usage, "GET", "/v1/usage")
