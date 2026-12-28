use chrono::{DateTime, Utc};
use serde::Deserialize;

use super::super::enums::{Channel, SubscriberState};

/// An address that follows a page.
#[derive(Clone, PartialEq, Eq, Deserialize)]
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
  /// The secret that signs its webhooks, in the answer that creates a webhook
  /// subscriber and in no other; a repeated creation leaves it out.
  #[serde(default)]
  pub secret: Option<String>,
}

impl std::fmt::Debug for Subscriber {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("Subscriber")
      .field("id", &self.id)
      .field("channel", &self.channel)
      .field("address", &self.address)
      .field("state", &self.state)
      .field("component_ids", &self.component_ids)
      .field("confirmed_at", &self.confirmed_at)
      .field("created_at", &self.created_at)
      .field("updated_at", &self.updated_at)
      .field("secret", &self.secret.as_ref().map(|_| "<redacted>"))
      .finish()
  }
}

/// Options of a new subscriber.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CreateSubscriberOptions {
  /// Components to follow; all when `None`.
  pub component_ids: Option<Vec<String>>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  pub idempotency_key: Option<String>,
}
