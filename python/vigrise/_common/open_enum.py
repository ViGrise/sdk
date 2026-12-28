from enum import Enum


class OpenEnum(str, Enum):
  """Strings a service sends. A value this version of the SDK does not know becomes a member of its own."""

  @classmethod
  def _missing_(cls, value):
    member = str.__new__(cls, value)
    member._name_ = str(value)
    member._value_ = value
    return member

  def __str__(self) -> str:
    return str(self.value)
