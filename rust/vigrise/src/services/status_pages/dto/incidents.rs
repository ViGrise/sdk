use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::{ComponentStatus, Impact, IncidentFilter, IncidentState, UpdateAuthor};

/// A component an incident affects and the status it gets.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AffectedComponent {
  /// Id of the component.
  pub id: String,
  /// Its status during the incident.
  pub status: ComponentStatus,
}

/// A message about an incident.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct IncidentUpdate {
  /// Id.
  pub id: String,
  /// State of the incident at this message.
  pub state: IncidentState,
  /// Plain text.
  pub body: String,
  /// When the text was corrected.
  #[serde(default)]
  pub edited_at: Option<DateTime<Utc>>,
  /// Who wrote it.
  pub author: UpdateAuthor,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Something that went wrong.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Incident {
  /// Id.
  pub id: String,
  /// Title.
  pub title: String,
  /// How much it affects.
  pub impact: Impact,
  /// Progress.
  pub state: IncidentState,
  /// Whether a monitor opened it.
  pub automatic: bool,
  /// When it began.
  pub started_at: DateTime<Utc>,
  /// When it was resolved.
  #[serde(default)]
  pub resolved_at: Option<DateTime<Utc>>,
  /// The components it affects.
  pub components: Vec<AffectedComponent>,
  /// Its messages, newest first. A list holds the latest 3, each text cut after
  /// 2,000 characters; the object read by itself holds all in full.
  pub updates: Vec<IncidentUpdate>,
  /// How many messages it has.
  pub updates_count: u32,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// An incident to open.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct NewIncident {
  /// Title.
  pub title: String,
  /// How much it affects.
  pub impact: Impact,
  /// Progress.
  pub state: IncidentState,
  /// Text of the first message.
  pub body: String,
  /// The components it affects; may be empty.
  pub components: Vec<AffectedComponent>,
}

impl NewIncident {
  /// The required fields; `components` starts empty.
  pub fn new(
    title: impl Into<String>,
    impact: Impact,
    state: IncidentState,
    body: impl Into<String>,
  ) -> Self {
    Self {
      title: title.into(),
      impact,
      state,
      body: body.into(),
      components: Default::default(),
    }
  }
}

/// Options of a new incident.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateIncidentOptions {
  /// Whether subscribers are told; they are when `None`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub notify: Option<bool>,
  /// When it began; now when `None`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub started_at: Option<DateTime<Utc>>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// Filter and paging of a list of incidents.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct ListIncidentsOptions {
  /// The `next_cursor` of the previous page.
  pub cursor: Option<String>,
  /// Most items per page.
  pub limit: Option<u64>,
  /// Only open or only resolved incidents.
  pub state: Option<IncidentFilter>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateIncidentOptions {
  /// New title.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub title: Option<String>,
  /// New impact.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub impact: Option<Impact>,
}

/// A message to add to an incident.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct NewIncidentUpdate {
  /// State of the incident from now; `Resolved` resolves it.
  pub state: IncidentState,
  /// Plain text.
  pub body: String,
}

impl NewIncidentUpdate {
  /// The required fields.
  pub fn new(state: IncidentState, body: impl Into<String>) -> Self {
    Self {
      state,
      body: body.into(),
    }
  }
}

/// Options of a new incident message.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateIncidentUpdateOptions {
  /// Changes the affected components.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub components: Option<Vec<AffectedComponent>>,
  /// Whether subscribers are told; they are when `None`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub notify: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// A prepared text for incidents.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct IncidentTemplate {
  /// Id.
  pub id: String,
  /// Name of the template.
  pub name: String,
  /// Title of the incident.
  pub title: String,
  /// Impact of the incident.
  pub impact: Impact,
  /// State of the incident.
  pub state: IncidentState,
  /// Text of the first message.
  pub body: String,
  /// Components it affects.
  pub component_ids: Vec<String>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// A template to save.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct NewIncidentTemplate {
  /// Name of the template.
  pub name: String,
  /// Title of the incident.
  pub title: String,
  /// Impact of the incident.
  pub impact: Impact,
  /// State of the incident.
  pub state: IncidentState,
  /// Text of the first message.
  pub body: String,
  /// Components it affects; may be empty.
  pub component_ids: Vec<String>,
}

impl NewIncidentTemplate {
  /// The required fields; `component_ids` starts empty.
  pub fn new(
    name: impl Into<String>,
    title: impl Into<String>,
    impact: Impact,
    state: IncidentState,
    body: impl Into<String>,
  ) -> Self {
    Self {
      name: name.into(),
      title: title.into(),
      impact,
      state,
      body: body.into(),
      component_ids: Default::default(),
    }
  }
}

/// Options of a new template.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CreateIncidentTemplateOptions {
  /// Makes the call safe to repeat: the service creates one resource per key.
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateIncidentTemplateOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New title.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub title: Option<String>,
  /// New impact.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub impact: Option<Impact>,
  /// New state.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub state: Option<IncidentState>,
  /// New text.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub body: Option<String>,
  /// New components.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub component_ids: Option<Vec<String>>,
}
