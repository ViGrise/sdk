use chrono::{DateTime, Utc};
use serde::Deserialize;

use super::super::enums::{Channel, SubscriberState};

/// An address that follows a page.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Subscriber {
  /// Id.
  pub id: String,
  /// How it is told.
  pub channel: Channel,
  /// The email address, or the host and last four characters of other addresses.
  pub address: String,
  /// Whether it receives messages.
  pub state: SubscriberState,
  /// Components it follows; empty means all.
  pub component_ids: Vec<String>,
  /// When it confirmed.
  #[serde(default)]
  pub confirmed_at: Option<DateTime<Utc>>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Options of a new subscriber.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CreateSubscriberOptions {
  /// Components to follow; all when `None`.
  pub component_ids: Option<Vec<String>>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  pub idempotency_key: Option<String>,
}

/// When the webhook secret of a page was set.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookSecretInfo {
  /// `None` when no secret has been made.
  #[serde(default)]
  pub set_at: Option<DateTime<Utc>>,
}
