use http::Method;
use serde_json::json;

use super::{StatusPagesClient, With, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the custom domains.
  pub async fn list_domains(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Domain>, StatusPagesError> {
    self
      .list(page_path(page_id, "/domains"), options, &[])
      .await
  }

  /// Adds a custom domain.
  pub async fn create_domain(
    &self,
    page_id: &str,
    host: &str,
    options: &CreateDomainOptions,
  ) -> Result<Domain, StatusPagesError> {
    let body = json!({"host": host});
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/domains"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Removes a custom domain.
  pub async fn delete_domain(
    &self,
    page_id: &str,
    domain_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/domains/{}", encode(domain_id)),
      ))
      .await
  }

  /// Checks the DNS records of a domain now.
  pub async fn check_domain(
    &self,
    page_id: &str,
    domain_id: &str,
  ) -> Result<Domain, StatusPagesError> {
    self
      .call(
        Method::POST,
        &page_path(page_id, &format!("/domains/{}/check", encode(domain_id))),
      )
      .await
  }

  /// One page of the audience groups.
  pub async fn list_audience_groups(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<AudienceGroup>, StatusPagesError> {
    self
      .list(page_path(page_id, "/audience-groups"), options, &[])
      .await
  }

  /// Creates an audience group.
  pub async fn create_audience_group(
    &self,
    page_id: &str,
    name: &str,
    options: &CreateAudienceGroupOptions,
  ) -> Result<AudienceGroup, StatusPagesError> {
    let body = With::new(options, json!({"name": name}));
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/audience-groups"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Changes an audience group.
  pub async fn update_audience_group(
    &self,
    page_id: &str,
    group_id: &str,
    options: &UpdateAudienceGroupOptions,
  ) -> Result<AudienceGroup, StatusPagesError> {
    let target = page_path(page_id, &format!("/audience-groups/{}", encode(group_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes an audience group.
  pub async fn delete_audience_group(
    &self,
    page_id: &str,
    group_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/audience-groups/{}", encode(group_id)),
      ))
      .await
  }

  /// One page of the visitors of a private page.
  pub async fn list_visitors(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<Visitor>, StatusPagesError> {
    self
      .list(page_path(page_id, "/visitors"), options, &[])
      .await
  }

  /// Lets an address or a domain open a private page.
  pub async fn create_visitor(
    &self,
    page_id: &str,
    address: &VisitorAddress,
    options: &CreateVisitorOptions,
  ) -> Result<Visitor, StatusPagesError> {
    let mut body = json!(address);
    if let Some(ids) = &options.audience_group_ids {
      body["audience_group_ids"] = json!(ids);
    }
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/visitors"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Changes the groups of a visitor.
  pub async fn update_visitor(
    &self,
    page_id: &str,
    visitor_id: &str,
    options: &UpdateVisitorOptions,
  ) -> Result<Visitor, StatusPagesError> {
    let target = page_path(page_id, &format!("/visitors/{}", encode(visitor_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Removes a visitor and ends their sessions.
  pub async fn delete_visitor(
    &self,
    page_id: &str,
    visitor_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/visitors/{}", encode(visitor_id)),
      ))
      .await
  }
}
