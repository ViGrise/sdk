use http::Method;
use serde_json::json;

use super::{StatusPagesClient, With, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::enums::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the component groups.
  pub async fn list_component_groups(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<ComponentGroup>, StatusPagesError> {
    self
      .list(page_path(page_id, "/component-groups"), options, &[])
      .await
  }

  /// Creates a component group.
  pub async fn create_component_group(
    &self,
    page_id: &str,
    name: &str,
    options: &CreateComponentGroupOptions,
  ) -> Result<ComponentGroup, StatusPagesError> {
    let body = json!({"name": name});
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/component-groups"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Changes a component group.
  pub async fn update_component_group(
    &self,
    page_id: &str,
    group_id: &str,
    options: &UpdateComponentGroupOptions,
  ) -> Result<ComponentGroup, StatusPagesError> {
    let target = page_path(page_id, &format!("/component-groups/{}", encode(group_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes a component group.
  pub async fn delete_component_group(
    &self,
    page_id: &str,
    group_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/component-groups/{}", encode(group_id)),
      ))
      .await
  }

  /// One page of the components.
  pub async fn list_components(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Component>, StatusPagesError> {
    self
      .list(page_path(page_id, "/components"), options, &[])
      .await
  }

  /// Creates a component.
  pub async fn create_component(
    &self,
    page_id: &str,
    name: &str,
    options: &CreateComponentOptions,
  ) -> Result<Component, StatusPagesError> {
    let body = With::new(options, json!({"name": name}));
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/components"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// A component.
  pub async fn get_component(
    &self,
    page_id: &str,
    component_id: &str,
  ) -> Result<Component, StatusPagesError> {
    self
      .call(
        Method::GET,
        &page_path(page_id, &format!("/components/{}", encode(component_id))),
      )
      .await
  }

  /// Changes a component.
  pub async fn update_component(
    &self,
    page_id: &str,
    component_id: &str,
    options: &UpdateComponentOptions,
  ) -> Result<Component, StatusPagesError> {
    let target = page_path(page_id, &format!("/components/{}", encode(component_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes a component.
  pub async fn delete_component(
    &self,
    page_id: &str,
    component_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/components/{}", encode(component_id)),
      ))
      .await
  }

  /// Sets the status of a component by hand; `None` returns it to automatic.
  pub async fn set_component_status(
    &self,
    page_id: &str,
    component_id: &str,
    status: Option<ComponentStatus>,
  ) -> Result<Component, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!("/components/{}/status", encode(component_id)),
    );
    self
      .call_json(Method::PUT, &target, &json!({"status": status}), None)
      .await
  }

  /// Sets the order of groups and components.
  pub async fn order_components(
    &self,
    page_id: &str,
    order: &ComponentOrder,
  ) -> Result<(), StatusPagesError> {
    self
      .send_json(
        Method::PUT,
        &page_path(page_id, "/components/order"),
        order,
        None,
      )
      .await?;
    Ok(())
  }
}
