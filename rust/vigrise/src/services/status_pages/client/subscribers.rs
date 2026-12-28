use http::Method;
use serde_json::json;

use super::{StatusPagesClient, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::enums::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the subscribers.
  pub async fn list_subscribers(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Subscriber>, StatusPagesError> {
    self
      .list(page_path(page_id, "/subscribers"), options, &[])
      .await
  }

  /// Adds a subscriber, who must confirm before messages go out.
  pub async fn create_subscriber(
    &self,
    page_id: &str,
    channel: Channel,
    address: &str,
    options: &CreateSubscriberOptions,
  ) -> Result<Subscriber, StatusPagesError> {
    let mut body = json!({"channel": channel, "address": address});
    if let Some(component_ids) = &options.component_ids {
      body["component_ids"] = json!(component_ids);
    }
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/subscribers"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Removes a subscriber.
  pub async fn delete_subscriber(
    &self,
    page_id: &str,
    subscriber_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/subscribers/{}", encode(subscriber_id)),
      ))
      .await
  }

  /// When the webhook secret of the page was set.
  pub async fn get_webhook_secret(
    &self,
    page_id: &str,
  ) -> Result<WebhookSecretInfo, StatusPagesError> {
    self
      .call(Method::GET, &page_path(page_id, "/webhook-secret"))
      .await
  }

  /// Creates the webhook secret of the page, or replaces it. It is shown this once.
  pub async fn rotate_webhook_secret(
    &self,
    page_id: &str,
  ) -> Result<WebhookSecret, StatusPagesError> {
    let target = page_path(page_id, "/webhook-secret/rotate");
    self.call(Method::POST, &target).await
  }
}
