//! Code the services share: endpoint resolution, signed requests, the error
//! envelope, open enumerations, multipart bodies, pagination and webhook
//! verification.

pub mod endpoint;
#[cfg(any(feature = "speech", feature = "storage", feature = "status-pages"))]
pub(crate) mod envelope;
#[cfg(feature = "speech")]
pub(crate) mod multipart;
#[cfg(any(feature = "speech", feature = "status-pages"))]
pub(crate) mod open_enum;
#[cfg(any(feature = "speech", feature = "status-pages"))]
pub mod pagination;
#[cfg(any(feature = "speech", feature = "storage", feature = "status-pages"))]
pub(crate) mod signed;
#[cfg(any(feature = "speech", feature = "status-pages"))]
pub mod webhook;
