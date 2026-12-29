//! The operations, one file for each group of resources.

mod access;
mod components;
mod incidents;
mod maintenances;
mod metrics;
mod monitors;
mod pages;
mod project;
mod subscribers;

use std::sync::Arc;

use bytes::Bytes;
use chrono::{DateTime, SecondsFormat, Utc};
use http::{HeaderMap, HeaderValue, Method};
use percent_encoding::{AsciiSet, NON_ALPHANUMERIC, utf8_percent_encode};
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};

use crate::auth::CredentialsProvider;
use crate::common::endpoint::resolve_endpoint;
use crate::common::pagination::Page;
use crate::common::signed::{Payload, SignedHttp};
use crate::status_pages::dto::ListOptions;
use crate::status_pages::error::StatusPagesError;

/// Characters left as they are in a path segment or query value.
const UNRESERVED: &AsciiSet = &NON_ALPHANUMERIC
  .remove(b'-')
  .remove(b'.')
  .remove(b'_')
  .remove(b'~');

fn encode(value: &str) -> String {
  utf8_percent_encode(value, UNRESERVED).to_string()
}

/// The path of a page, or of what lies under it.
fn page_path(page_id: &str, rest: &str) -> String {
  format!("/v1/pages/{}{rest}", encode(page_id))
}

fn time(value: DateTime<Utc>) -> String {
  value.to_rfc3339_opts(SecondsFormat::AutoSi, true)
}

/// Appends `?name=value&...` for the pairs that have a value.
fn with_query(path: String, pairs: &[(&str, Option<String>)]) -> String {
  let query: Vec<String> = pairs
    .iter()
    .filter_map(|(name, value)| {
      value
        .as_ref()
        .map(|value| format!("{name}={}", encode(value)))
    })
    .collect();
  if query.is_empty() {
    path
  } else {
    format!("{path}?{}", query.join("&"))
  }
}

/// The body of a request: the fields a call requires beside its options.
#[derive(Serialize)]
struct With<'a, O: Serialize, R: Serialize> {
  #[serde(flatten)]
  required: R,
  #[serde(flatten)]
  options: &'a O,
}

impl<'a, O: Serialize, R: Serialize> With<'a, O, R> {
  fn new(options: &'a O, required: R) -> Self {
    Self { required, options }
  }
}

/// A list as the service answers it.
#[derive(Deserialize)]
struct Listing<T> {
  items: Vec<T>,
  #[serde(default)]
  next_cursor: Option<String>,
}

/// A client for one Status Pages endpoint. Every call is VGR4-signed for the
/// `status-pages` service. Clones share the credentials provider.
#[derive(Clone)]
pub struct StatusPagesClient {
  signed: SignedHttp,
}

impl StatusPagesClient {
  /// A client of the endpoint that `VIGRISE_ENDPOINT_URL_STATUS_PAGES` or
  /// `VIGRISE_ENDPOINT_URL` names, `https://status-pages-api.vigrise.com` by
  /// default.
  pub fn new(credentials: Arc<dyn CredentialsProvider>) -> Self {
    let endpoint = resolve_endpoint("status-pages", None);
    Self {
      signed: SignedHttp::new("status-pages", endpoint, credentials),
    }
  }

  /// Points the client at another endpoint, for example
  /// `http://localhost:8080`.
  pub fn with_endpoint(mut self, endpoint: impl AsRef<str>) -> Self {
    self.signed = self.signed.with_endpoint(endpoint);
    self
  }

  async fn send(
    &self,
    method: Method,
    target: &str,
    content_type: Option<&str>,
    body: Bytes,
    idempotency_key: Option<&str>,
  ) -> Result<reqwest::Response, StatusPagesError> {
    // A URL drops or folds these segments, so the request would reach another route.
    let path = target.split('?').next().unwrap_or_default();
    if path
      .split('/')
      .skip(1)
      .any(|segment| matches!(segment, "" | "." | ".."))
    {
      return Err(StatusPagesError::InvalidId);
    }
    let mut headers = HeaderMap::new();
    for (name, value) in [
      ("content-type", content_type),
      ("idempotency-key", idempotency_key),
    ] {
      if let Some(value) = value {
        headers.insert(
          name,
          HeaderValue::from_str(value)
            .map_err(|_| StatusPagesError::Signing(format!("the {name} is not a header value")))?,
        );
      }
    }
    Ok(
      self
        .signed
        .send(method, target, headers, Payload::Buffered(body))
        .await?,
    )
  }

  async fn read<T: DeserializeOwned>(response: reqwest::Response) -> Result<T, StatusPagesError> {
    response
      .json()
      .await
      .map_err(StatusPagesError::from_transport)
  }

  /// A request without a body.
  async fn call<T: DeserializeOwned>(
    &self,
    method: Method,
    target: &str,
  ) -> Result<T, StatusPagesError> {
    Self::read(self.send(method, target, None, Bytes::new(), None).await?).await
  }

  async fn send_json(
    &self,
    method: Method,
    target: &str,
    body: &impl Serialize,
    idempotency_key: Option<&str>,
  ) -> Result<reqwest::Response, StatusPagesError> {
    let body =
      serde_json::to_vec(body).map_err(|error| StatusPagesError::Signing(error.to_string()))?;
    self
      .send(
        method,
        target,
        Some("application/json"),
        body.into(),
        idempotency_key,
      )
      .await
  }

  /// A request with a JSON body.
  async fn call_json<T: DeserializeOwned>(
    &self,
    method: Method,
    target: &str,
    body: &impl Serialize,
    idempotency_key: Option<&str>,
  ) -> Result<T, StatusPagesError> {
    Self::read(
      self
        .send_json(method, target, body, idempotency_key)
        .await?,
    )
    .await
  }

  async fn delete(&self, target: &str) -> Result<(), StatusPagesError> {
    self
      .send(Method::DELETE, target, None, Bytes::new(), None)
      .await?;
    Ok(())
  }

  /// One page of a list, with the further filters of that list.
  async fn list<T: DeserializeOwned>(
    &self,
    path: String,
    options: &ListOptions,
    filters: &[(&str, Option<String>)],
  ) -> Result<Page<T>, StatusPagesError> {
    let mut pairs = vec![
      ("cursor", options.cursor.clone()),
      ("limit", options.limit.map(|limit| limit.to_string())),
    ];
    pairs.extend_from_slice(filters);
    let listing: Listing<T> = self.call(Method::GET, &with_query(path, &pairs)).await?;
    Ok(Page {
      data: listing.items,
      next_cursor: listing.next_cursor,
    })
  }
}

#[cfg(test)]
mod tests {
  use super::*;
  use crate::auth::Credentials;

  #[test]
  fn a_client_without_a_named_address_calls_the_default_host() {
    if std::env::var_os("VIGRISE_ENDPOINT_URL").is_some()
      || std::env::var_os("VIGRISE_ENDPOINT_URL_STATUS_PAGES").is_some()
    {
      return;
    }
    let client = StatusPagesClient::new(Arc::new(Credentials::new("VGAKTEST", "secret")));
    assert_eq!(
      client.signed.endpoint(),
      "https://status-pages-api.vigrise.com"
    );
  }
}
