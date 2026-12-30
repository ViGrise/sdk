"""Verification of a captcha token. It is authenticated by the secret of the site and needs no VGR4
credentials."""

import asyncio
import contextlib
import json
import os
import socket
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import httpx

from .._common.agent import HEADERS
from .._common.endpoint import resolve_endpoint
from ..auth.sts import parse_timestamp

_TIMEOUT = 2.0
# How long a connection that was shut down has to end its thread.
_GRACE = 0.1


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


_tls_context = None
_tls_lock = threading.Lock()


def _new_tls_lock() -> None:
  global _tls_lock
  _tls_lock = threading.Lock()


# A child forked while the lock is held gets a lock of its own.
if hasattr(os, "register_at_fork"):
  os.register_at_fork(after_in_child=_new_tls_lock)


def _tls():
  """The TLS settings of `httpx`, built once for every call. Building them takes long enough to
  matter, so a call asks for them before the time of an attempt starts."""
  global _tls_context
  if _tls_context is None:
    with _tls_lock:
      if _tls_context is None:
        _tls_context = httpx.create_ssl_context()
  return _tls_context


class _Connection:
  """The sockets of one attempt, so that the thread that waits for it can end them."""

  def __init__(self):
    self._lock = threading.Lock()
    self._handles: List[socket.socket] = []
    self._ended = False

  def trace(self, event: str, info: Dict[str, Any]) -> None:
    """The `trace` extension of `httpx`."""
    if not event.endswith(("connect_tcp.complete", "connect_unix_socket.complete")):
      return
    connected = info["return_value"].get_extra_info("socket")
    if connected is None:
      return
    with self._lock:
      # A handle of its own reaches the connection also after TLS takes over the socket.
      self._handles.append(connected.dup())
      if self._ended:
        self._shut_down()

  def end(self) -> None:
    with self._lock:
      self._ended = True
      self._shut_down()

  def close(self) -> None:
    with self._lock:
      for handle in self._handles:
        handle.close()
      self._handles.clear()

  def _shut_down(self) -> None:
    # A shut down connection wakes a thread that reads or writes it.
    for handle in self._handles:
      with contextlib.suppress(OSError):
        handle.shutdown(socket.SHUT_RDWR)


def _within(timeout: float, send: Callable[[Callable], Any]) -> Optional[Any]:
  """What `send` returns within `timeout` seconds, or None. It runs on a thread of its own, since
  the timeouts of `httpx` bound each step of a request and not the whole of it."""
  connection = _Connection()
  done: List[Tuple[Any, Optional[BaseException]]] = []

  def run():
    try:
      done.append((send(connection.trace), None))
    except BaseException as error:  # Raised again on the thread that waits.
      done.append((None, error))
    finally:
      connection.close()

  thread = threading.Thread(target=run, name="vigrise-captcha", daemon=True)
  thread.start()
  thread.join(timeout)
  if thread.is_alive():
    connection.end()
    # A thread that still resolves a name or connects ends by itself, and sends nothing.
    thread.join(_GRACE)
    return None
  result, error = done[0]
  if error is not None:
    raise error
  return result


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
  tls = _tls()

  def send(trace):
    http = None
    try:
      http = httpx.Client(transport=transport, timeout=timeout, verify=tls)
      reply = http.post(url, content=content, headers=_HEADERS, extensions={"trace": trace})
      return _outcome(reply.status_code, reply.content)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
      return None, _lost(error)
    finally:
      # Closing a client closes its transport, and a transport of the caller stays theirs.
      if http is not None and transport is None:
        http.close()

  def attempt():
    return _within(timeout, send) or (None, _lost(asyncio.TimeoutError()))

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

  tls = _tls()

  async def send():
    http = httpx.AsyncClient(transport=transport, timeout=timeout, verify=tls)
    try:
      reply = await http.post(url, content=content, headers=_HEADERS)
      return _outcome(reply.status_code, reply.content)
    finally:
      if transport is None:
        await http.aclose()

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
