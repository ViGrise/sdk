use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::MaintenanceState;

/// A message about a maintenance.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct MaintenanceUpdate {
  /// Id.
  pub id: String,
  /// Plain text.
  pub body: String,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Planned work.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Maintenance {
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
  /// The components it affects.
  pub component_ids: Vec<String>,
  /// Its messages, newest first. A list holds the latest 3, each text cut after
  /// 2,000 characters; the object read by itself holds all in full.
  pub updates: Vec<MaintenanceUpdate>,
  /// How many messages it has.
  pub updates_count: u32,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// A maintenance to schedule.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct NewMaintenance {
  /// Title.
  pub title: String,
  /// Planned start.
  pub starts_at: DateTime<Utc>,
  /// Planned end.
  pub ends_at: DateTime<Utc>,
  /// The components it affects.
  pub component_ids: Vec<String>,
  /// Text of the announcement.
  pub body: String,
}

impl NewMaintenance {
  /// The required fields; `component_ids` starts empty.
  pub fn new(
    title: impl Into<String>,
    starts_at: DateTime<Utc>,
    ends_at: DateTime<Utc>,
    body: impl Into<String>,
  ) -> Self {
    Self {
      title: title.into(),
      starts_at,
      ends_at,
      body: body.into(),
      component_ids: Default::default(),
    }
  }
}

/// Options of a new maintenance.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateMaintenanceOptions {
  /// Whether subscribers are told.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub notify: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateMaintenanceOptions {
  /// New title.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub title: Option<String>,
  /// New start.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub starts_at: Option<DateTime<Utc>>,
  /// New end.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub ends_at: Option<DateTime<Utc>>,
  /// New components.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub component_ids: Option<Vec<String>>,
}

/// Options of a new maintenance message.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateMaintenanceUpdateOptions {
  /// Whether subscribers are told; they are when `None`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub notify: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}
