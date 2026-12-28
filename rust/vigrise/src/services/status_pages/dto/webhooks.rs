//! The messages a subscriber's webhook receives.

use chrono::{DateTime, Utc};
use serde::Deserialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

use super::super::enums::{ComponentStatus, Impact, IncidentState, MaintenanceState};

/// A verified webhook.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WebhookEvent {
  /// Id of the delivery, from the `webhook-id` header.
  pub id: String,
  /// What happened, such as `incident.created`.
  pub kind: String,
  /// When the event happened.
  pub timestamp: DateTime<Utc>,
  /// What the event is about.
  pub data: WebhookData,
}

/// The data of a webhook, by the kind of its message.
#[derive(Clone, PartialEq, Eq)]
#[non_exhaustive]
pub enum WebhookData {
  /// `subscription.confirm`.
  SubscriptionConfirm(SubscriptionConfirmData),
  /// `incident.created`, `incident.updated` and `incident.resolved`.
  Incident(IncidentEventData),
  /// `maintenance.scheduled`, `maintenance.started`, `maintenance.updated`,
  /// `maintenance.completed` and `maintenance.cancelled`.
  Maintenance(MaintenanceEventData),
  /// The data of a message this version of the SDK does not know, as sent.
  Other(Value),
}

/// The links of a message that carry a token of the receiver.
const TOKEN_LINKS: [&str; 2] = ["confirm_url", "unsubscribe_url"];

impl std::fmt::Debug for WebhookData {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    match self {
      Self::SubscriptionConfirm(data) => f.debug_tuple("SubscriptionConfirm").field(data).finish(),
      Self::Incident(data) => f.debug_tuple("Incident").field(data).finish(),
      Self::Maintenance(data) => f.debug_tuple("Maintenance").field(data).finish(),
      Self::Other(data) => {
        let mut shown = data.clone();
        for link in TOKEN_LINKS {
          if let Some(value) = shown.get_mut(link) {
            *value = Value::from("<redacted>");
          }
        }
        f.debug_tuple("Other").field(&shown).finish()
      }
    }
  }
}

impl WebhookData {
  pub(crate) fn read(kind: &str, data: Value) -> Result<Self, serde_json::Error> {
    fn typed<T: DeserializeOwned>(data: Value) -> Result<T, serde_json::Error> {
      serde_json::from_value(data)
    }
    Ok(match kind {
      "subscription.confirm" => Self::SubscriptionConfirm(typed(data)?),
      "incident.created" | "incident.updated" | "incident.resolved" => Self::Incident(typed(data)?),
      "maintenance.scheduled"
      | "maintenance.started"
      | "maintenance.updated"
      | "maintenance.completed"
      | "maintenance.cancelled" => Self::Maintenance(typed(data)?),
      _ => Self::Other(data),
    })
  }
}

/// The page a message is about.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookPage {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Address visitors open.
  pub url: String,
}

/// Asks the receiver to confirm the subscription.
#[derive(Clone, PartialEq, Eq, Deserialize)]
pub struct SubscriptionConfirmData {
  /// The page.
  pub page: WebhookPage,
  /// Where the subscription is confirmed.
  pub confirm_url: String,
}

impl std::fmt::Debug for SubscriptionConfirmData {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("SubscriptionConfirmData")
      .field("page", &self.page)
      .field("confirm_url", &"<redacted>")
      .finish()
  }
}

/// A component an incident affects.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookIncidentComponent {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Its status.
  pub status: ComponentStatus,
}

/// A message of an incident.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookIncidentUpdate {
  /// Id.
  pub id: String,
  /// State of the incident at this message.
  pub state: IncidentState,
  /// Plain text.
  pub body: String,
  /// When it was written.
  pub created_at: DateTime<Utc>,
}

/// An incident as this subscriber may see it.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookIncident {
  /// Id.
  pub id: String,
  /// Title.
  pub title: String,
  /// How much it affects.
  pub impact: Impact,
  /// Progress.
  pub state: IncidentState,
  /// When it began.
  pub started_at: DateTime<Utc>,
  /// When it was resolved.
  #[serde(default)]
  pub resolved_at: Option<DateTime<Utc>>,
  /// Its address on the page.
  pub url: String,
  /// The components it affects.
  pub components: Vec<WebhookIncidentComponent>,
  /// Its messages, newest first.
  pub updates: Vec<WebhookIncidentUpdate>,
}

/// An incident was opened, changed or resolved.
#[derive(Clone, PartialEq, Eq, Deserialize)]
pub struct IncidentEventData {
  /// The page.
  pub page: WebhookPage,
  /// The incident.
  pub incident: WebhookIncident,
  /// Where the receiver leaves.
  pub unsubscribe_url: String,
}

impl std::fmt::Debug for IncidentEventData {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("IncidentEventData")
      .field("page", &self.page)
      .field("incident", &self.incident)
      .field("unsubscribe_url", &"<redacted>")
      .finish()
  }
}

/// A component a maintenance affects.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookMaintenanceComponent {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
}

/// A message of a maintenance.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookMaintenanceUpdate {
  /// Id.
  pub id: String,
  /// Plain text.
  pub body: String,
  /// When it was written.
  pub created_at: DateTime<Utc>,
}

/// A maintenance as this subscriber may see it.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WebhookMaintenance {
  /// Id.
  pub id: String,
  /// Title.
  pub title: String,
  /// Progress.
  pub state: MaintenanceState,
  /// Planned start.
  pub starts_at: DateTime<Utc>,
  /// Planned end.
  pub ends_at: DateTime<Utc>,
  /// Its address on the page.
  pub url: String,
  /// The components it affects.
  pub components: Vec<WebhookMaintenanceComponent>,
  /// Its messages, newest first.
  pub updates: Vec<WebhookMaintenanceUpdate>,
}

/// A maintenance was announced or moved on.
#[derive(Clone, PartialEq, Eq, Deserialize)]
pub struct MaintenanceEventData {
  /// The page.
  pub page: WebhookPage,
  /// The maintenance.
  pub maintenance: WebhookMaintenance,
  /// Where the receiver leaves.
  pub unsubscribe_url: String,
}

impl std::fmt::Debug for MaintenanceEventData {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("MaintenanceEventData")
      .field("page", &self.page)
      .field("maintenance", &self.maintenance)
      .field("unsubscribe_url", &"<redacted>")
      .finish()
  }
}
