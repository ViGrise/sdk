use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::{ComponentStatus, StatusSource};

/// A group of components.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct ComponentGroup {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Place among the groups.
  pub position: u32,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// A component of a provider that a component follows.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderLink {
  /// Id of the provider.
  pub provider_id: String,
  /// Id of the provider's component.
  pub component_id: String,
}

/// A part of a system whose status a page shows.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct Component {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Plain text.
  pub description: String,
  /// Its group.
  #[serde(default)]
  pub group_id: Option<String>,
  /// Place in its group.
  pub position: u32,
  /// Current status.
  pub status: ComponentStatus,
  /// What decides the status.
  pub status_source: StatusSource,
  /// The provider component it follows.
  #[serde(default)]
  pub provider: Option<ProviderLink>,
  /// Whether the page shows its history.
  pub show_uptime: bool,
  /// Uptime of the last 90 days in percent.
  #[serde(default)]
  pub uptime_90d: Option<f64>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Options of a new component group.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CreateComponentGroupOptions {
  /// Makes the call safe to repeat: the service creates one resource per key.
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateComponentGroupOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
}

/// The optional fields of a new component.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateComponentOptions {
  /// Plain text.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub description: Option<String>,
  /// Group to put it in.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub group_id: Option<String>,
  /// Whether the page shows its history.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub show_uptime: Option<bool>,
  /// Provider component to follow.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub provider: Option<ProviderLink>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateComponentOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New description.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub description: Option<String>,
  /// New group; `Some(None)` takes it out of its group.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub group_id: Option<Option<String>>,
  /// Whether the page shows its history.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub show_uptime: Option<bool>,
  /// New provider component; `Some(None)` stops following one.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub provider: Option<Option<ProviderLink>>,
}

/// Where a component goes in an order.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ComponentPlacement {
  /// Id of the component.
  pub id: String,
  /// Its group; `None` for no group.
  pub group_id: Option<String>,
}

/// The order of groups and components of a page.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct ComponentOrder {
  /// Ids of the groups, first to last.
  pub groups: Vec<String>,
  /// The components, first to last.
  pub components: Vec<ComponentPlacement>,
}
