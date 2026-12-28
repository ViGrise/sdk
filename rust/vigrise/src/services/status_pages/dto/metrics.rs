use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use super::super::enums::MetricSource;

/// A series of numbers a page can show.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Metric {
  /// Id.
  pub id: String,
  /// Name.
  pub name: String,
  /// Unit of the values.
  pub unit: String,
  /// Where the points come from.
  pub source: MetricSource,
  /// The monitor whose latency it is.
  #[serde(default)]
  pub monitor_id: Option<String>,
  /// Whether the page shows it.
  pub visible: bool,
  /// Place on the page.
  pub position: u32,
  /// When it was created.
  pub created_at: DateTime<Utc>,
  /// When it last changed.
  pub updated_at: DateTime<Utc>,
}

/// The optional fields of a new metric.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct CreateMetricOptions {
  /// The monitor whose latency it takes, with [`MetricSource::Monitor`].
  #[serde(skip_serializing_if = "Option::is_none")]
  pub monitor_id: Option<String>,
  /// Unit of the values.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub unit: Option<String>,
  /// Whether the page shows it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub visible: Option<bool>,
  /// Makes the call safe to repeat: the service creates one resource per key.
  #[serde(skip)]
  pub idempotency_key: Option<String>,
}

/// The fields to change; a field that is `None` stays.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct UpdateMetricOptions {
  /// New name.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub name: Option<String>,
  /// New unit.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub unit: Option<String>,
  /// Whether the page shows it.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub visible: Option<bool>,
  /// New place.
  #[serde(skip_serializing_if = "Option::is_none")]
  pub position: Option<u32>,
}

/// One value of a metric.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MetricPoint {
  /// Its time.
  pub at: DateTime<Utc>,
  /// The number.
  pub value: f64,
}

/// The span and resolution of points to read; the service has a default for each.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct MetricPointsOptions {
  /// Start of the span.
  pub from: Option<DateTime<Utc>>,
  /// End of the span.
  pub to: Option<DateTime<Utc>>,
  /// Length of one averaged step.
  pub step_seconds: Option<u64>,
}
/// The points of a metric over a span.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct MetricSeries {
  /// Length of one averaged step.
  #[serde(rename = "step")]
  pub step_seconds: u64,
  /// The points, oldest first; `at` is the start of a step.
  pub points: Vec<MetricPoint>,
}
