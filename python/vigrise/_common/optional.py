"""Fields of a request that a caller may leave out."""

from typing import Any, Dict


class Unset:
  """The type of `UNSET`."""

  def __repr__(self) -> str:
    return "UNSET"


# Leaves a field as it is where `None` would clear it.
UNSET = Unset()


def given(**values: Any) -> Dict[str, Any]:
  """The fields the caller set: `None` and `UNSET` are left out."""
  return {name: value for name, value in values.items() if value is not None and value is not UNSET}


def present(**values: Any) -> Dict[str, Any]:
  """The fields that may be cleared: `None` is sent, `UNSET` is left out."""
  return {name: value for name, value in values.items() if value is not UNSET}
