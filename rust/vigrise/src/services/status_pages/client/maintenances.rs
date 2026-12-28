use http::Method;
use serde_json::json;

use super::{StatusPagesClient, With, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the maintenances.
  pub async fn list_maintenances(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Maintenance>, StatusPagesError> {
    self
      .list(page_path(page_id, "/maintenances"), options, &[])
      .await
  }

  /// Schedules a maintenance.
  pub async fn create_maintenance(
    &self,
    page_id: &str,
    maintenance: &NewMaintenance,
    options: &CreateMaintenanceOptions,
  ) -> Result<Maintenance, StatusPagesError> {
    let body = With::new(options, maintenance);
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/maintenances"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// A maintenance with its messages.
  pub async fn get_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
  ) -> Result<Maintenance, StatusPagesError> {
    self
      .call(
        Method::GET,
        &page_path(
          page_id,
          &format!("/maintenances/{}", encode(maintenance_id)),
        ),
      )
      .await
  }

  /// Changes a maintenance.
  pub async fn update_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
    options: &UpdateMaintenanceOptions,
  ) -> Result<Maintenance, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!("/maintenances/{}", encode(maintenance_id)),
    );
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes a maintenance.
  pub async fn delete_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/maintenances/{}", encode(maintenance_id)),
      ))
      .await
  }

  /// Adds a message to a maintenance.
  pub async fn create_maintenance_update(
    &self,
    page_id: &str,
    maintenance_id: &str,
    body: &str,
    options: &CreateMaintenanceUpdateOptions,
  ) -> Result<Maintenance, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!("/maintenances/{}/updates", encode(maintenance_id)),
    );
    self
      .call_json(
        Method::POST,
        &target,
        &With::new(options, json!({"body": body})),
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Starts a scheduled maintenance now.
  pub async fn start_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
  ) -> Result<Maintenance, StatusPagesError> {
    self
      .call(
        Method::POST,
        &page_path(
          page_id,
          &format!("/maintenances/{}/start", encode(maintenance_id)),
        ),
      )
      .await
  }

  /// Ends a running maintenance now.
  pub async fn complete_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
  ) -> Result<Maintenance, StatusPagesError> {
    self
      .call(
        Method::POST,
        &page_path(
          page_id,
          &format!("/maintenances/{}/complete", encode(maintenance_id)),
        ),
      )
      .await
  }

  /// Calls a maintenance off.
  pub async fn cancel_maintenance(
    &self,
    page_id: &str,
    maintenance_id: &str,
  ) -> Result<Maintenance, StatusPagesError> {
    self
      .call(
        Method::POST,
        &page_path(
          page_id,
          &format!("/maintenances/{}/cancel", encode(maintenance_id)),
        ),
      )
      .await
  }
}
