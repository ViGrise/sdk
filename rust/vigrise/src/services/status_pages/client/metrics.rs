use http::Method;
use serde::Deserialize;
use serde_json::json;

use super::{StatusPagesClient, With, encode, page_path, time, with_query};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the metrics.
  pub async fn list_metrics(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Metric>, StatusPagesError> {
    self
      .list(page_path(page_id, "/metrics"), options, &[])
      .await
  }

  /// Creates a metric that takes points from the project.
  pub async fn create_metric(
    &self,
    page_id: &str,
    name: &str,
    options: &CreateMetricOptions,
  ) -> Result<Metric, StatusPagesError> {
    let body = With::new(options, json!({"name": name}));
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/metrics"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Changes a metric.
  pub async fn update_metric(
    &self,
    page_id: &str,
    metric_id: &str,
    options: &UpdateMetricOptions,
  ) -> Result<Metric, StatusPagesError> {
    let target = page_path(page_id, &format!("/metrics/{}", encode(metric_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes a metric.
  pub async fn delete_metric(
    &self,
    page_id: &str,
    metric_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/metrics/{}", encode(metric_id)),
      ))
      .await
  }

  /// Sends points: at most 1000, none older than 24 hours.
  pub async fn put_metric_points(
    &self,
    page_id: &str,
    metric_id: &str,
    points: &[MetricPoint],
  ) -> Result<(), StatusPagesError> {
    let target = page_path(page_id, &format!("/metrics/{}/points", encode(metric_id)));
    let body = json!({"points": points});
    self.send_json(Method::POST, &target, &body, None).await?;
    Ok(())
  }

  /// The points of a metric, averaged per step.
  pub async fn get_metric_points(
    &self,
    page_id: &str,
    metric_id: &str,
    options: &MetricPointsOptions,
  ) -> Result<Vec<MetricPoint>, StatusPagesError> {
    #[derive(Deserialize)]
    struct Series {
      points: Vec<MetricPoint>,
    }
    let target = with_query(
      page_path(page_id, &format!("/metrics/{}/points", encode(metric_id))),
      &[
        ("from", options.from.map(time)),
        ("to", options.to.map(time)),
        ("step", options.step_seconds.map(|step| step.to_string())),
      ],
    );
    let series: Series = self.call(Method::GET, &target).await?;
    Ok(series.points)
  }
}
