"""Verification of a captcha token. It is authenticated by the secret of the site and needs no VGR4
credentials."""

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import httpx

from .._common.agent import HEADERS
from .._common.endpoint import resolve_endpoint
from ..auth.sts import parse_timestamp

_TIMEOUT = 2.0


@dataclass(frozen=True)
class CaptchaVerification:
  """The answer about a token; true when the token was accepted."""

  success: bool
  # When the captcha was solved, and the host of the page that showed it.
  challenge_ts: Optional[datetime] = None
  hostname: Optional[str] = None
  # The `action` and `cdata` of the widget, empty without them.
  action: Optional[str] = None
  cdata: Optional[str] = None
  # Why a token is refused, such as `timeout-or-duplicate`. `invalid-input-secret` and
  # `missing-input-secret` are faults of your configuration, which refuse every visitor: write them
  # to your logs.
  error_codes: List[str] = field(default_factory=list)

  def __bool__(self) -> bool:
    return self.success


class CaptchaUnavailable(Exception):
  """The service gave no verification: the token is neither accepted nor refused."""

  def __init__(self, message: str, status: Optional[int] = None):
    super().__init__(message)
    # HTTP status of the answer, when there was one.
    self.status = status


def _refused(*codes: str) -> CaptchaVerification:
  return CaptchaVerification(False, error_codes=list(codes))


def _read(status: int, body: bytes) -> Optional[CaptchaVerification]:
  """The verification an answer holds. Status 400 can only refuse."""
  if status not in (200, 400):
    return None
  try:
    answer = json.loads(body)
    success = answer["success"]
    if success is False:
      codes = answer["error-codes"]
      if not isinstance(codes, list) or not all(isinstance(code, str) for code in codes):
        return None
      return _refused(*codes)
    if success is not True or status != 200:
      return None
    values = [answer[name] for name in ("challenge_ts", "hostname", "action", "cdata")]
    if not all(isinstance(value, str) for value in values):
      return None
    solved = parse_timestamp(values[0])
  except (ValueError, KeyError, TypeError):
    return None
  if solved.tzinfo is None:
    return None
  return CaptchaVerification(True, solved, *values[1:])


def _expect(
  answer: CaptchaVerification,
  action: Optional[str],
  hostname: Union[str, Sequence[str], None],
) -> CaptchaVerification:
  """Refuses an accepted token of another action or host than the caller expects."""
  if not answer.success:
    return answer
  codes = []
  if action is not None and action != answer.action:
    codes.append("action-mismatch")
  if hostname is not None:
    names = [hostname] if isinstance(hostname, str) else hostname
    if answer.hostname.lower() not in [name.lower() for name in names]:
      codes.append("hostname-mismatch")
  return _refused(*codes) if codes else answer


def _request(
  secret: str,
  response: str,
  remote_ip: Optional[str],
  idempotency_key: Optional[str],
  endpoint: Optional[str],
) -> Tuple[str, bytes]:
  body: Dict[str, Any] = {
    "secret": secret,
    "response": response,
    "idempotency_key": idempotency_key or str(uuid.uuid4()),
  }
  if remote_ip:
    body["remoteip"] = remote_ip
  url = resolve_endpoint("site-protection", endpoint) + "/v1/captcha/siteverify"
  return url, json.dumps(body).encode()


_HEADERS = {**HEADERS, "content-type": "application/json"}


def _lost(error: Exception) -> CaptchaUnavailable:
  # The error of the request stays out: it carries the body, which holds the secret.
  if isinstance(error, (httpx.TimeoutException, asyncio.TimeoutError)):
    return CaptchaUnavailable("the captcha service did not answer in time")
  return CaptchaUnavailable(f"the captcha service could not be reached: {type(error).__name__}")


def _outcome(
  status: int, body: bytes
) -> Tuple[Optional[CaptchaVerification], Optional[CaptchaUnavailable]]:
  answer = _read(status, body)
  if answer is not None:
    return answer, None
  message = f"the captcha service gave no verification (status {status})"
  return None, CaptchaUnavailable(message, status)


def _is_passing(failure: CaptchaUnavailable) -> bool:
  """Whether the same request may be sent again."""
  return failure.status in (None, 503)


def verify_captcha(
  secret: str,
  response: Optional[str],
  *,
  remote_ip: Optional[str] = None,
  idempotency_key: Optional[str] = None,
  expected_action: Optional[str] = None,
  expected_hostname: Union[str, Sequence[str], None] = None,
  endpoint: Optional[str] = None,
  timeout: float = _TIMEOUT,
  transport: Optional[httpx.BaseTransport] = None,
) -> CaptchaVerification:
  """Checks the token `response` of a captcha with the `secret` of its site.

  A token is good for one verification. A call that times out, loses the connection or meets `503`
  is repeated once with the same idempotency key, which is 1 to 128 printable ASCII characters and
  made by the call when you give none. `expected_action` and `expected_hostname` (hosts,
  internationalized ones in punycode) refuse another token with `action-mismatch` or
  `hostname-mismatch`. `timeout` bounds each attempt, in seconds.

  `CaptchaUnavailable` means that there is no verification; decide what your application does then,
  and treat the token as unchecked."""
  if not response:
    return _refused("missing-input-response")
  url, content = _request(secret, response, remote_ip, idempotency_key, endpoint)

  def attempt():
    deadline = time.monotonic() + timeout
    try:
      with httpx.Client(transport=transport, timeout=timeout) as http:
        with http.stream("POST", url, content=content, headers=_HEADERS) as reply:
          body = bytearray()
          # The timeout of `httpx` bounds each read; the deadline bounds all of them.
          for chunk in reply.iter_bytes():
            body += chunk
            if time.monotonic() > deadline:
              raise httpx.ReadTimeout("the answer took too long")
          return _outcome(reply.status_code, bytes(body))
    except (httpx.HTTPError, httpx.InvalidURL) as error:
      return None, _lost(error)

  answer, failure = attempt()
  if failure is not None and _is_passing(failure):
    answer, failure = attempt()
  if failure is not None:
    raise failure
  return _expect(answer, expected_action, expected_hostname)


async def averify_captcha(
  secret: str,
  response: Optional[str],
  *,
  remote_ip: Optional[str] = None,
  idempotency_key: Optional[str] = None,
  expected_action: Optional[str] = None,
  expected_hostname: Union[str, Sequence[str], None] = None,
  endpoint: Optional[str] = None,
  timeout: float = _TIMEOUT,
  transport: Optional[httpx.AsyncBaseTransport] = None,
) -> CaptchaVerification:
  """The async form of `verify_captcha`."""
  if not response:
    return _refused("missing-input-response")
  url, content = _request(secret, response, remote_ip, idempotency_key, endpoint)

  async def send():
    async with httpx.AsyncClient(transport=transport, timeout=timeout) as http:
      reply = await http.post(url, content=content, headers=_HEADERS)
      return _outcome(reply.status_code, reply.content)

  async def attempt():
    try:
      return await asyncio.wait_for(send(), timeout)
    except (httpx.HTTPError, httpx.InvalidURL, asyncio.TimeoutError) as error:
      return None, _lost(error)

  answer, failure = await attempt()
  if failure is not None and _is_passing(failure):
    answer, failure = await attempt()
  if failure is not None:
    raise failure
  return _expect(answer, expected_action, expected_hostname)
