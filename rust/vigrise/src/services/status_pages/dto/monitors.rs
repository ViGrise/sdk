use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::{CheckError, ComponentStatus, MonitorMethod, PausedReason};
use super::MonitorHeaders;

/// An HTTP check of a component.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Monitor {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Component it checks.
  pub component_id: String,
  /// Address it requests.
  pub url: String,
  /// Method of the request.
  pub method: MonitorMethod,
  /// Statuses that pass, such as `2xx` or `301`.
  pub expected_status: Vec<String>,
  /// Text the body must hold.
  #[serde(default)]
  pub body_contains: Option<String>,
  /// Names of the request headers; the values are never returned.
  pub header_names: Vec<String>,
  /// The chosen time between checks.
  pub interval_seconds: u32,
  /// The time between checks as they run; longer than the chosen one while the
  /// plan allows no shorter.
  pub effective_interval_seconds: u32,
  /// Longest wait for an answer.
  pub timeout_ms: u32,
  /// Latency above which the component is degraded.
  #[serde(default)]
  pub degraded_above_ms: Option<u32>,
  /// Whether it runs.
  pub enabled: bool,
  /// Why the service paused it.
  #[serde(default)]
  pub paused_reason: Option<PausedReason>,
  /// What its checks say.
  pub status: ComponentStatus,
  /// Time of the last check.
  #[serde(default)]
  pub last_checked_at: Option<DateTime<Utc>>,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// A monitor to create.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct NewMonitor {
  /// Name.
  pub name: String,
  /// Component it checks.
  pub component_id: String,
  /// Address it requests.
  pub url: String,
}

impl NewMonitor {
  /// The required fields.
  pub fn new(
    name: impl Into<String>,
    component_id: impl Into<String>,
    url: impl Into<String>,
  ) -> Self {
    Self {
      name: name.into(),
      component_id: component_id.into(),
      url: url.into(),
    }
  }
}

/// The optional fields of a new monitor; the service has a default for each.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateMonitorOptions {
  /// Method of the request.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub method: Option<MonitorMethod>,
  /// Statuses that pass.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub expected_status: Option<Vec<String>>,
  /// Text the body must hold.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub body_contains: Option<String>,
  /// Headers of the request.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub headers: Option<MonitorHeaders>,
  /// 30, 60, 300, 600 or 1800.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub interval_seconds: Option<u32>,
  /// 1000 to 10000.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub timeout_ms: Option<u32>,
  /// Latency above which the component is degraded.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub degraded_above_ms: Option<u32>,
  /// Whether it runs.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub enabled: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateMonitorOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New component.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub component_id: Option<String>,
  /// New address.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub url: Option<String>,
  /// New method.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub method: Option<MonitorMethod>,
  /// New passing statuses.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub expected_status: Option<Vec<String>>,
  /// New text; `Some(None)` removes it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub body_contains: Option<Option<String>>,
  /// Replaces all headers; an empty set removes them.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub headers: Option<MonitorHeaders>,
  /// New interval.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub interval_seconds: Option<u32>,
  /// New timeout.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub timeout_ms: Option<u32>,
  /// New latency limit; `Some(None)` removes it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub degraded_above_ms: Option<Option<u32>>,
  /// Whether it runs.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub enabled: Option<bool>,
}

/// The result of one check by one probe.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct CheckResult {
  /// When it ran.
  pub at: DateTime<Utc>,
  /// The probe that ran it.
  pub probe: String,
  /// Whether it passed.
  pub ok: bool,
  /// HTTP status of the answer.
  #[serde(default)]
  pub status_code: Option<u16>,
  /// Time the answer took.
  #[serde(default)]
  pub latency_ms: Option<u32>,
  /// Why it failed.
  #[serde(default)]
  pub error: Option<CheckError>,
}
