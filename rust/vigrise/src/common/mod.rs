//! Code the services share: endpoint resolution, signed requests, the error
//! envelope, multipart bodies, pagination, and how the SDK names itself and
//! quotes foreign answers.

#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "sts",
  feature = "accounts"
))]
pub(crate) mod agent;
#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "sts",
  feature = "accounts"
))]
pub(crate) mod answer;
pub mod endpoint;
#[cfg(any(feature = "speech", feature = "storage"))]
pub(crate) mod envelope;
#[cfg(feature = "speech")]
pub(crate) mod multipart;
#[cfg(feature = "speech")]
pub mod pagination;
#[cfg(any(feature = "speech", feature = "storage"))]
pub(crate) mod signed;
