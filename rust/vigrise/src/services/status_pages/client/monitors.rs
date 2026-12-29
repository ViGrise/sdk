use http::Method;

use super::{StatusPagesClient, With, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the monitors.
  pub async fn list_monitors(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Monitor>, StatusPagesError> {
    self
      .list(page_path(page_id, "/monitors"), options, &[])
      .await
  }

  /// Creates a monitor.
  pub async fn create_monitor(
    &self,
    page_id: &str,
    monitor: &NewMonitor,
    options: &CreateMonitorOptions,
  ) -> Result<Monitor, StatusPagesError> {
    let body = With::new(options, monitor);
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/monitors"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// A monitor.
  pub async fn get_monitor(
    &self,
    page_id: &str,
    monitor_id: &str,
  ) -> Result<Monitor, StatusPagesError> {
    self
      .call(
        Method::GET,
        &page_path(page_id, &format!("/monitors/{}", encode(monitor_id))),
      )
      .await
  }

  /// Changes a monitor. New headers are needed when the scheme, host or port of
  /// its url changes and it has some.
  pub async fn update_monitor(
    &self,
    page_id: &str,
    monitor_id: &str,
    options: &UpdateMonitorOptions,
  ) -> Result<Monitor, StatusPagesError> {
    let target = page_path(page_id, &format!("/monitors/{}", encode(monitor_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes a monitor.
  pub async fn delete_monitor(
    &self,
    page_id: &str,
    monitor_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/monitors/{}", encode(monitor_id)),
      ))
      .await
  }

  /// One page of the check results of a monitor, newest first.
  pub async fn list_check_results(
    &self,
    page_id: &str,
    monitor_id: &str,
    options: &ListOptions,
  ) -> Result<Page<CheckResult>, StatusPagesError> {
    self
      .list(
        page_path(
          page_id,
          &format!("/monitors/{}/results", encode(monitor_id)),
        ),
        options,
        &[],
      )
      .await
  }
}
