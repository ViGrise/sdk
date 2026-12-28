//! The objects of the service and what requests take.

use std::collections::BTreeMap;

use chrono::{DateTime, Utc};
use serde::Serialize;
use serde_json::Value;

mod access;
mod components;
mod incidents;
mod maintenances;
mod metrics;
mod monitors;
mod pages;
mod project;
mod subscribers;

pub use access::*;
pub use components::*;
pub use incidents::*;
pub use maintenances::*;
pub use metrics::*;
pub use monitors::*;
pub use pages::*;
pub use project::*;
pub use subscribers::*;

/// Paging of a list.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct ListOptions {
  /// The `next_cursor` of the previous page.
  pub cursor: Option<String>,
  /// Most items per page, 1 to 100.
  pub limit: Option<u64>,
}

/// Request headers of a monitor. Their values are secrets: debug output shows
/// the names only.
#[derive(Clone, Default, PartialEq, Eq, Serialize)]
pub struct MonitorHeaders(pub BTreeMap<String, String>);

impl<K: Into<String>, V: Into<String>, const N: usize> From<[(K, V); N]> for MonitorHeaders {
  fn from(pairs: [(K, V); N]) -> Self {
    Self(
      pairs
        .into_iter()
        .map(|(name, value)| (name.into(), value.into()))
        .collect(),
    )
  }
}

impl std::fmt::Debug for MonitorHeaders {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_set().entries(self.0.keys()).finish()
  }
}

/// The secret that signs the webhooks of a page.
#[derive(Clone, PartialEq, Eq, serde::Deserialize)]
pub struct WebhookSecret {
  /// The secret, `whsec_` followed by base64.
  pub secret: String,
}

impl std::fmt::Debug for WebhookSecret {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("WebhookSecret")
      .field("secret", &"<redacted>")
      .finish()
  }
}

/// A verified webhook.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WebhookEvent {
  /// Id of the delivery, from the `webhook-id` header.
  pub id: String,
  /// What happened.
  pub kind: String,
  /// When the event happened.
  pub timestamp: DateTime<Utc>,
  /// What the event is about, as the service sent it.
  pub data: Value,
}
