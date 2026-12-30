//! Code the services share: endpoint resolution, signed requests, the error
//! envelope, open enumerations, multipart bodies, pagination and webhook
//! verification, and how the SDK names itself and quotes foreign answers.

#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "status-pages",
  feature = "site-protection",
  feature = "sts",
  feature = "accounts"
))]
pub(crate) mod agent;
#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "status-pages",
  feature = "site-protection",
  feature = "sts",
  feature = "accounts"
))]
pub(crate) mod answer;
pub mod endpoint;
#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "status-pages",
  feature = "site-protection"
))]
pub(crate) mod envelope;
#[cfg(feature = "speech")]
pub(crate) mod multipart;
#[cfg(any(
  feature = "speech",
  feature = "status-pages",
  feature = "site-protection"
))]
pub(crate) mod open_enum;
#[cfg(any(
  feature = "speech",
  feature = "status-pages",
  feature = "site-protection"
))]
pub mod pagination;
#[cfg(any(feature = "status-pages", feature = "site-protection"))]
pub(crate) mod rest;
#[cfg(any(
  feature = "speech",
  feature = "storage",
  feature = "status-pages",
  feature = "site-protection"
))]
pub(crate) mod signed;
#[cfg(any(feature = "speech", feature = "status-pages"))]
pub mod webhook;
