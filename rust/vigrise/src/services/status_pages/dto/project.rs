use chrono::{DateTime, Utc};
use serde::Deserialize;
use serde_json::Value;

/// A component of a provider.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct ProviderComponent {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
}

/// A company whose public status a component can follow.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Provider {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// What can be followed.
  pub components: Vec<ProviderComponent>,
}

/// A recorded change of a page.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct AuditEvent {
  /// Id.
  pub id: String,
  /// The action.
  pub action: String,
  /// What it changed.
  pub target_id: String,
  /// Who did it.
  pub actor_vrn: String,
  /// The person behind a role session.
  #[serde(default)]
  pub source_identity: Option<String>,
  /// What changed.
  pub details: Value,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// How much of a limit is used.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct UsageCount {
  /// Count now.
  pub used: u64,
  /// `None` when there is no limit.
  #[serde(default)]
  pub limit: Option<u64>,
}

/// The counted limits of a page's project.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Usage {
  /// Components of the page.
  pub components: UsageCount,
  /// Monitors.
  pub monitors: UsageCount,
  /// Confirmed subscribers.
  pub confirmed_subscribers: UsageCount,
}
