from .._common.open_enum import OpenEnum


class SiteState(OpenEnum):
  ACTIVE = "active"
  # Only an operator of the service suspends a site; it can be read and not changed.
  SUSPENDED = "suspended"


class CaptchaMode(OpenEnum):
  """What a visitor sees of the captcha."""

  MANAGED = "managed"
  NON_INTERACTIVE = "non-interactive"
  INVISIBLE = "invisible"


class Strictness(OpenEnum):
  """How much work a captcha asks."""

  RELAXED = "relaxed"
  STANDARD = "standard"
  STRICT = "strict"


class HighRiskAction(OpenEnum):
  """What a visitor of high risk gets; `REFUSE` acts in mode `non-interactive` alone."""

  CHALLENGE = "challenge"
  REFUSE = "refuse"


class CaptchaType(OpenEnum):
  BACKGROUND = "background"
  CHECKBOX = "checkbox"
  SLIDER = "slider"
