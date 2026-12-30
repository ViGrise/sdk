"""The objects of a service, read from its parsed answers."""

from dataclasses import fields
from datetime import date, datetime
from typing import Any, Dict, Union, get_args, get_origin, get_type_hints

from ..auth.sts import parse_timestamp


def decode(kind: Any, value: Any) -> Any:
  """`value` of a parsed answer as the type `kind`."""
  if get_origin(kind) is Union:
    if value is None:
      return None
    kind = next(option for option in get_args(kind) if option is not type(None))
  if get_origin(kind) is list:
    return [decode(get_args(kind)[0], item) for item in value]
  if kind is datetime:
    return parse_timestamp(value)
  if kind is date:
    return date.fromisoformat(value)
  if isinstance(kind, type):
    if issubclass(kind, Object):
      return kind.from_dict(value)
    if issubclass(kind, str) and kind is not str:
      return kind(value)
  return value


class Object:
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
      values[f.name] = decode(kind, value)
    return cls(**values)
