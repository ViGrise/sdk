use http::Method;
use serde_json::json;

use super::{StatusPagesClient, With, encode, page_path};
use crate::common::pagination::Page;
use crate::status_pages::dto::*;
use crate::status_pages::error::StatusPagesError;

impl StatusPagesClient {
  /// One page of the incidents.
  pub async fn list_incidents(
    &self,
    page_id: &str,
    options: &ListIncidentsOptions,
  ) -> Result<Page<Incident>, StatusPagesError> {
    let paging = ListOptions {
      cursor: options.cursor.clone(),
      limit: options.limit,
    };
    let state = options.state.as_ref().map(ToString::to_string);
    self
      .list(
        page_path(page_id, "/incidents"),
        &paging,
        &[("state", state)],
      )
      .await
  }

  /// Opens an incident. Its components take the statuses given.
  pub async fn create_incident(
    &self,
    page_id: &str,
    incident: &NewIncident,
    options: &CreateIncidentOptions,
  ) -> Result<Incident, StatusPagesError> {
    let body = With::new(options, incident);
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/incidents"),
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// An incident with its messages.
  pub async fn get_incident(
    &self,
    page_id: &str,
    incident_id: &str,
  ) -> Result<Incident, StatusPagesError> {
    self
      .call(
        Method::GET,
        &page_path(page_id, &format!("/incidents/{}", encode(incident_id))),
      )
      .await
  }

  /// Changes the title or impact of an incident.
  pub async fn update_incident(
    &self,
    page_id: &str,
    incident_id: &str,
    options: &UpdateIncidentOptions,
  ) -> Result<Incident, StatusPagesError> {
    let target = page_path(page_id, &format!("/incidents/{}", encode(incident_id)));
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes an incident.
  pub async fn delete_incident(
    &self,
    page_id: &str,
    incident_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/incidents/{}", encode(incident_id)),
      ))
      .await
  }

  /// Adds a message to an incident and moves it to the message's state.
  pub async fn create_incident_update(
    &self,
    page_id: &str,
    incident_id: &str,
    update: &NewIncidentUpdate,
    options: &CreateIncidentUpdateOptions,
  ) -> Result<Incident, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!("/incidents/{}/updates", encode(incident_id)),
    );
    let body = With::new(options, update);
    self
      .call_json(
        Method::POST,
        &target,
        &body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Corrects the text of a message; the earlier text is kept.
  pub async fn edit_incident_update(
    &self,
    page_id: &str,
    incident_id: &str,
    update_id: &str,
    body: &str,
  ) -> Result<Incident, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!(
        "/incidents/{}/updates/{}",
        encode(incident_id),
        encode(update_id)
      ),
    );
    self
      .call_json(Method::PATCH, &target, &json!({"body": body}), None)
      .await
  }

  /// One page of the incident templates.
  pub async fn list_incident_templates(
    &self,
    page_id: &str,
    options: &ListOptions,
  ) -> Result<Page<IncidentTemplate>, StatusPagesError> {
    self
      .list(page_path(page_id, "/incident-templates"), options, &[])
      .await
  }

  /// Saves an incident template.
  pub async fn create_incident_template(
    &self,
    page_id: &str,
    template: &NewIncidentTemplate,
    options: &CreateIncidentTemplateOptions,
  ) -> Result<IncidentTemplate, StatusPagesError> {
    let body = template;
    self
      .call_json(
        Method::POST,
        &page_path(page_id, "/incident-templates"),
        body,
        options.idempotency_key.as_deref(),
      )
      .await
  }

  /// Changes an incident template.
  pub async fn update_incident_template(
    &self,
    page_id: &str,
    template_id: &str,
    options: &UpdateIncidentTemplateOptions,
  ) -> Result<IncidentTemplate, StatusPagesError> {
    let target = page_path(
      page_id,
      &format!("/incident-templates/{}", encode(template_id)),
    );
    self.call_json(Method::PATCH, &target, options, None).await
  }

  /// Deletes an incident template.
  pub async fn delete_incident_template(
    &self,
    page_id: &str,
    template_id: &str,
  ) -> Result<(), StatusPagesError> {
    self
      .delete(&page_path(
        page_id,
        &format!("/incident-templates/{}", encode(template_id)),
      ))
      .await
  }
}
