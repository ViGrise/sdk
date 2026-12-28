use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::{DomainProblem, DomainState};

/// A subdomain of the customer that serves a page.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Domain {
  /// Id.
  pub id: String,
  /// Host name.
  pub host: String,
  /// Whether it serves.
  pub state: DomainState,
  /// Target of the one CNAME record to set for the host: the address of the
  /// page. The record must not be proxied, and needs the new target after the
  /// slug of the page changes.
  pub cname_target: String,
  /// What the record named at the last check.
  #[serde(default)]
  pub current_target: Option<String>,
  /// Time of the last check.
  #[serde(default)]
  pub checked_at: Option<DateTime<Utc>>,
  /// What the last check found wrong.
  #[serde(default)]
  pub problem: Option<DomainProblem>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Options of a new domain.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CreateDomainOptions {
  /// Makes the call safe to repeat: the service creates one resource per key.
  pub idempotency_key: Option<String>,
}

/// Components that a group of visitors of a private page sees.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct AudienceGroup {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// The components.
  pub component_ids: Vec<String>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Options of a new audience group.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateAudienceGroupOptions {
  /// The components it sees.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub component_ids: Option<Vec<String>>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateAudienceGroupOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New components.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub component_ids: Option<Vec<String>>,
}

/// Who may open a private page: an address or every address of a domain.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Visitor {
  /// Id.
  pub id: String,
  /// The email address.
  #[serde(default)]
  pub email: Option<String>,
  /// The email domain.
  #[serde(default)]
  pub email_domain: Option<String>,
  /// Its groups; empty means the whole page.
  pub audience_group_ids: Vec<String>,
  /// Last visit.
  #[serde(default)]
  pub last_seen_at: Option<DateTime<Utc>>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// The addresses a visitor entry admits.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub enum VisitorAddress {
  /// One email address.
  #[serde(rename = "email")]
  Email(String),
  /// Every address of a domain.
  #[serde(rename = "email_domain")]
  EmailDomain(String),
}

/// Options of a new visitor.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateVisitorOptions {
  /// Groups that limit what it sees.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub audience_group_ids: Option<Vec<String>>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateVisitorOptions {
  /// New groups.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub audience_group_ids: Option<Vec<String>>,
}
