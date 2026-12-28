//! Client for ViGrise Status Pages and verification of its webhooks.
//!
//! The service has no default host: name it with
//! [`StatusPagesClient::with_endpoint`] or `VIGRISE_ENDPOINT_URL_STATUS_PAGES`.
//!
//! ```no_run
//! use std::sync::Arc;
//! use vigrise::auth::Credentials;
//! use vigrise::status_pages::{ComponentStatus, StatusPagesClient};
//!
//! # async fn run(endpoint: &str) -> Result<(), Box<dyn std::error::Error>> {
//! let status_pages =
//!   StatusPagesClient::new(Arc::new(Credentials::resolve()?)).with_endpoint(endpoint);
//! status_pages
//!   .set_component_status("pg_...", "cmp_...", Some(ComponentStatus::Degraded))
//!   .await?;
//! # Ok(())
//! # }
//! ```

mod client;
mod dto;
mod enums;
mod error;
pub mod webhook;

pub use crate::common::pagination::Page;
pub use client::StatusPagesClient;
pub use dto::*;
pub use enums::*;
pub use error::StatusPagesError;
pub use webhook::{WebhookError, verify_webhook, verify_webhook_within};
