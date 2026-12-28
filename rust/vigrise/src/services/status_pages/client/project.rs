use http::Method;
use serde::Deserialize;

use super::{StatusPagesClient, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// The providers a component can follow.
  pub async fn list_providers(&self) -> Result<Vec<Provider>, StatusPagesError> {
    #[derive(Deserialize)]
    struct Providers {
      items: Vec<Provider>,
    }
    let providers: Providers = self.call(Method::GET, "/v1/providers").await?;
    Ok(providers.items)
  }

  /// One page of the recorded changes of a page.
  pub async fn list_audit_events(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<AuditEvent>, StatusPagesError> {
    self
      .list(page_path(page_id, "/audit-events"), options, &[])
      .await
  }

  /// How much of the counted limits is used.
  pub async fn get_usage(&self, page_id: &str) -> Result<Usage, StatusPagesError> {
    self.call(Method::GET, &page_path(page_id, "/usage")).await
  }
}
