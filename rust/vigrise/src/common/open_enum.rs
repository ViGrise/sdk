/// Defines an enumeration of the string values a service sends, with a
/// variant that keeps values added later.
macro_rules! open_enum {
  ($(#[$meta:meta])* $name:ident { $($(#[$vmeta:meta])* $variant:ident => $text:literal),+ $(,)? }) => {
    $(#[$meta])*
    #[derive(Debug, Clone, PartialEq, Eq, Hash)]
    pub enum $name {
      $($(#[$vmeta])* $variant,)+
      /// A value this version of the SDK does not know.
      Other(String),
    }

    impl $name {
      /// The value as the service spells it.
      pub fn as_str(&self) -> &str {
        match self {
          $(Self::$variant => $text,)+
          Self::Other(value) => value,
        }
      }
    }

    impl From<&str> for $name {
      fn from(value: &str) -> Self {
        match value {
          $($text => Self::$variant,)+
          other => Self::Other(other.to_string()),
        }
      }
    }

    impl std::fmt::Display for $name {
      fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.as_str())
      }
    }

    impl serde::Serialize for $name {
      fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(self.as_str())
      }
    }

    impl<'de> serde::Deserialize<'de> for $name {
      fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let value = <String as serde::Deserialize>::deserialize(deserializer)?;
        Ok(Self::from(value.as_str()))
      }
    }
  };
}

pub(crate) use open_enum;
