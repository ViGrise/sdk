use bytes::Bytes;
use http::Method;
use serde_json::json;

use super::{StatusPagesClient, With, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the project's status pages.
  pub async fn list_pages(
    &self,
    options: &ListOptions,
  ) -> Result<Page<StatusPage>, StatusPagesError> {
    self.list("/v1/pages".into(), options, &[]).await
  }

  /// Creates a status page in the draft state.
  pub async fn create_page(
    &self,
    name: &str,
    slug: &str,
    options: &CreatePageOptions,
  ) -> Result<StatusPage, StatusPagesError> {
    let body = With::new(options, json!({"name": name, "slug": slug}));
    self
      .call_json(
        Method::POST,
        "/v1/pages",
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// A status page.
  pub async fn get_page(&self, page_id: &str) -> Result<StatusPage, StatusPagesError> {
    self.call(Method::GET, &page_path(page_id, "")).await
  }

  /// Changes fields of a status page.
  pub async fn update_page(
    &self,
    page_id: &str,
    options: &UpdatePageOptions,
  ) -> Result<StatusPage, StatusPagesError> {
    self
      .call_json(Method::PATCH, &page_path(page_id, ""), options, None)
      .await
  }

  /// Deletes a status page.
  pub async fn delete_page(&self, page_id: &str) -> Result<(), StatusPagesError> {
    self.delete(&page_path(page_id, "")).await
  }

  /// Makes a status page reachable by visitors.
  pub async fn publish_page(&self, page_id: &str) -> Result<StatusPage, StatusPagesError> {
    self
      .call(Method::POST, &page_path(page_id, "/publish"))
      .await
  }

  /// Returns a status page to the draft state.
  pub async fn unpublish_page(&self, page_id: &str) -> Result<StatusPage, StatusPagesError> {
    self
      .call(Method::POST, &page_path(page_id, "/unpublish"))
      .await
  }

  /// Sets the logo: a PNG, JPEG or WebP image of at most 1 MB.
  pub async fn set_page_logo(
    &self,
    page_id: &str,
    image: impl Into<Bytes>,
    content_type: &str,
  ) -> Result<StatusPage, StatusPagesError> {
    let response = self
      .send(
        Method::PUT,
        &page_path(page_id, "/logo"),
        Some(content_type),
        image.into(),
        None,
      )
      .await?;
    Self::read(response).await
  }

  /// Removes the logo.
  pub async fn delete_page_logo(&self, page_id: &str) -> Result<StatusPage, StatusPagesError> {
    self
      .call(Method::DELETE, &page_path(page_id, "/logo"))
      .await
  }
}
