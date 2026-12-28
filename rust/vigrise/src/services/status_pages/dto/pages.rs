use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::{ComponentStatus, Language, PageState, Visibility};

/// A status page.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct StatusPage {
  /// Id.
  pub id: String,
  /// Name shown to visitors.
  pub name: String,
  /// First label of the page's host.
  pub slug: String,
  /// Address visitors open.
  pub url: String,
  /// Plain text under the name.
  pub description: String,
  /// Language of the fixed texts.
  pub language: Language,
  /// Time zone of dates and uptime days.
  pub time_zone: String,
  /// Whether visitors can reach it.
  pub state: PageState,
  /// Who may open it.
  pub visibility: Visibility,
  /// Address of the logo.
  #[serde(default)]
  pub logo_url: Option<String>,
  /// Where visitors ask for help.
  #[serde(default)]
  pub support_url: Option<String>,
  /// Whether monitors open incidents.
  pub auto_incidents: bool,
  /// Worst status of its components.
  pub status: ComponentStatus,
  /// When it was published.
  #[serde(default)]
  pub published_at: Option<DateTime<Utc>>,
  /// Why it was suspended.
  #[serde(default)]
  pub suspended_reason: Option<String>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// The optional fields of a new page.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreatePageOptions {
  /// Plain text under the name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub description: Option<String>,
  /// Language of the fixed texts.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub language: Option<Language>,
  /// Time zone, such as `Europe/Paris`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub time_zone: Option<String>,
  /// Who may open it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub visibility: Option<Visibility>,
  /// Where visitors ask for help.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub support_url: Option<String>,
  /// Whether monitors open incidents.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub auto_incidents: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdatePageOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New slug.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub slug: Option<String>,
  /// New description.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub description: Option<String>,
  /// New language.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub language: Option<Language>,
  /// New time zone.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub time_zone: Option<String>,
  /// New visibility.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub visibility: Option<Visibility>,
  /// New support address; `Some(None)` removes it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub support_url: Option<Option<String>>,
  /// Whether monitors open incidents.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub auto_incidents: Option<bool>,
}
