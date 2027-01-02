//! The objects of the service and what requests take.

use std::collections::BTreeMap;

use chrono::{DateTime, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

use super::enums::{CaptchaMode, CaptchaType, HighRiskAction, SiteState, Strictness};

/// Paging of a list.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct ListOptions {
  /// The `next_cursor` of the previous page.
  pub cursor: Option<String>,
  /// Most items per page, 1 to 100.
  pub limit: Option<u64>,
}

/// A site that shows the captcha.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Site {
  /// Id.
  pub id: String,
  /// Name in the console.
  pub name: String,
  /// Public key of the widget.
  pub site_key: String,
  /// Whether it works.
  pub state: SiteState,
  /// Whether the hostnames are local ones alone, such as `localhost`.
  pub development: bool,
  /// Hosts that may show the widget; `*.` before a host covers its subdomains.
  pub hostnames: Vec<String>,
  /// Settings of the captcha.
  pub captcha: CaptchaSettings,
  /// The valid secrets, without their values.
  pub secrets: Vec<SiteSecret>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// Settings of the captcha of a site.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct CaptchaSettings {
  /// What a visitor sees.
  pub mode: CaptchaMode,
  /// Challenges in use; `None` is the default of the service.
  pub types: Option<Vec<CaptchaType>>,
  /// How much work it asks.
  pub strictness: Strictness,
  /// What a visitor of high risk gets.
  pub at_high_risk: HighRiskAction,
}

/// A valid secret of a site.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct SiteSecret {
  /// Id.
  pub id: String,
  /// The end of its value.
  pub last_four: String,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it stops; `None` while it has no end.
  pub expires_at: Option<DateTime<Utc>>,
}

/// A site with a secret that is shown once.
#[derive(Clone, PartialEq, Eq, Deserialize)]
pub struct SiteWithSecret {
  /// The site.
  pub site: Site,
  /// The new secret. `None` when a create is repeated with its idempotency key.
  #[serde(deserialize_with = "Option::deserialize")]
  pub secret: Option<String>,
}

impl std::fmt::Debug for SiteWithSecret {
  fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    f.debug_struct("SiteWithSecret")
      .field("site", &self.site)
      .field("secret", &self.secret.as_ref().map(|_| "<redacted>"))
      .finish()
  }
}

/// The optional fields of a new site.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateSiteOptions {
  /// Takes local hosts alone, such as `localhost`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub development: Option<bool>,
  /// Settings of the captcha.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub captcha: Option<UpdateCaptchaOptions>,
  /// Makes the call safe to repeat: the service creates one site per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields of a site to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateSiteOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// The hostnames, all of them.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub hostnames: Option<Vec<String>>,
  /// Takes local hosts alone, such as `localhost`.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub development: Option<bool>,
}

/// The captcha settings to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateCaptchaOptions {
  /// What a visitor sees.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub mode: Option<CaptchaMode>,
  /// Challenges in use; `Some(None)` returns to the default of the service.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub types: Option<Option<Vec<CaptchaType>>>,
  /// How much work it asks.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub strictness: Option<Strictness>,
  /// What a visitor of high risk gets.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub at_high_risk: Option<HighRiskAction>,
}

/// How a secret is replaced.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RotateSecretOptions {
  /// Seconds the previous secret keeps working, 0 to 604800; a day by default.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub previous_expires_in: Option<u64>,
}

/// The days of statistics, at most 92; the last 30 by default.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct StatisticsOptions {
  /// First day.
  pub from: Option<NaiveDate>,
  /// Last day.
  pub to: Option<NaiveDate>,
}

/// What happened on a site, day by day.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Statistics {
  /// First day.
  pub from: NaiveDate,
  /// Last day.
  pub to: NaiveDate,
  /// The days.
  pub days: Vec<StatisticsDay>,
}

/// The counts of one day.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct StatisticsDay {
  /// The day in UTC.
  pub day: NaiveDate,
  /// Counts of each kind of challenge.
  pub types: Vec<TypeStatistics>,
  /// Accepted tokens.
  pub verified: u64,
  /// Refused verifications by error code.
  pub refused: BTreeMap<String, u64>,
  /// Visitors that got no challenge.
  pub refused_challenges: u64,
}

/// The counts of one kind of challenge.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct TypeStatistics {
  /// The kind.
  #[serde(rename = "type")]
  pub kind: CaptchaType,
  /// Challenges shown.
  pub shown: u64,
  /// Challenges solved.
  pub solved: u64,
  /// Wrong answers of a puzzle.
  pub missed: u64,
  /// Solutions that came unusually soon.
  pub fast: u64,
}

/// How much of the limits of the project is used.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Usage {
  /// Sites.
  pub sites: SiteUsage,
  /// Verifications of the current month.
  pub verifications: VerificationUsage,
}

/// The count of sites.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct SiteUsage {
  /// Sites of the project.
  pub used: u64,
  /// `None` without a limit.
  pub limit: Option<u64>,
}

/// The count of verifications of a month.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct VerificationUsage {
  /// Month in UTC, such as `2026-12`.
  pub month: String,
  /// Verifications so far.
  pub used: u64,
  /// `None` without a limit.
  pub limit: Option<u64>,
}

/// A recorded change of a site.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct AuditEvent {
  /// Id.
  pub id: String,
  /// The action.
  pub action: String,
  /// The site or secret it changed.
  pub target_id: String,
  /// Who did it, or `operator` for a change by the operator of the service.
  pub actor_vrn: String,
  /// The person behind a role session.
  pub source_identity: Option<String>,
  /// What changed.
  pub details: AuditDetails,
  /// When it happened.
  pub created_at: DateTime<Utc>,
}

/// What a recorded change touched.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct AuditDetails {
  /// Names of the changed fields.
  pub fields: Vec<String>,
  /// Values of the fields that every reader may see.
  pub values: Option<Map<String, Value>>,
}
