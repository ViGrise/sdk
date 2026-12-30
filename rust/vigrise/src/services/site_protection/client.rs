//! The management operations.

use std::sync::Arc;

use bytes::Bytes;
use chrono::NaiveDate;
use http::{HeaderMap, HeaderValue, Method};
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::json;

use super::dto::*;
use super::error::SiteProtectionError;
use crate::auth::CredentialsProvider;
use crate::common::endpoint::resolve_endpoint;
use crate::common::pagination::Page;
use crate::common::rest::{Listing, changes_route, encode, with_query};
use crate::common::signed::{Payload, SignedHttp};

/// The path of a site, or of what lies under it.
fn site_path(site_id: &str, rest: &str) -> String {
  format!("/v1/sites/{}{rest}", encode(site_id))
}

/// The body of a new site.
#[derive(Serialize)]
struct NewSite<'a> {
  name: &'a str,
  hostnames: &'a [String],
  #[serde(flatten)]
  options: &'a CreateSiteOptions,
}

/// A client for the sites of a project. Every call is VGR4-signed for the
/// `site-protection` service. Clones share the credentials provider.
#[derive(Clone)]
pub struct SiteProtectionClient {
  signed: SignedHttp,
}

impl SiteProtectionClient {
  /// A client of the endpoint that `VIGRISE_ENDPOINT_URL_SITE_PROTECTION` or
  /// `VIGRISE_ENDPOINT_URL` names,
  /// `https://site-protection-api.vigrise.com` by default.
  pub fn new(credentials: Arc<dyn CredentialsProvider>) -> Self {
    let endpoint = resolve_endpoint("site-protection", None);
    Self {
      signed: SignedHttp::new("site-protection", endpoint, credentials),
    }
  }

  /// Points the client at another endpoint, for example
  /// `http://localhost:8082`.
  pub fn with_endpoint(mut self, endpoint: impl AsRef<str>) -> Self {
    self.signed = self.signed.with_endpoint(endpoint);
    self
  }

  async fn send(
    &self,
    method: Method,
    target: &str,
    body: Option<&impl Serialize>,
    idempotency_key: Option<&str>,
  ) -> Result<reqwest::Response, SiteProtectionError> {
    if changes_route(target) {
      return Err(SiteProtectionError::InvalidId);
    }
    let mut headers = HeaderMap::new();
    let mut content = Bytes::new();
    if let Some(body) = body {
      content = serde_json::to_vec(body)
        .map_err(|error| SiteProtectionError::Signing(error.to_string()))?
        .into();
      headers.insert(
        http::header::CONTENT_TYPE,
        HeaderValue::from_static("application/json"),
      );
    }
    if let Some(key) = idempotency_key {
      let key = HeaderValue::from_str(key).map_err(|_| {
        SiteProtectionError::Signing("the idempotency-key is not a header value".into())
      })?;
      headers.insert("idempotency-key", key);
    }
    Ok(
      self
        .signed
        .send(method, target, headers, Payload::Buffered(content))
        .await?,
    )
  }

  async fn read<T: DeserializeOwned>(
    response: reqwest::Response,
  ) -> Result<T, SiteProtectionError> {
    response
      .json()
      .await
      .map_err(SiteProtectionError::from_transport)
  }

  /// A request without a body.
  async fn call<T: DeserializeOwned>(
    &self,
    method: Method,
    target: &str,
  ) -> Result<T, SiteProtectionError> {
    Self::read(self.send(method, target, None::<&()>, None).await?).await
  }

  /// A request with a JSON body.
  async fn call_json<T: DeserializeOwned>(
    &self,
    method: Method,
    target: &str,
    body: &impl Serialize,
    idempotency_key: Option<&str>,
  ) -> Result<T, SiteProtectionError> {
    Self::read(
      self
        .send(method, target, Some(body), idempotency_key)
        .await?,
    )
    .await
  }

  /// A delete is done on `204` alone: another answer, such as a sign-in page
  /// behind a redirect, leaves the resource as it may be.
  async fn delete(&self, target: &str) -> Result<(), SiteProtectionError> {
    let response = self.send(Method::DELETE, target, None::<&()>, None).await?;
    match response.status().as_u16() {
      204 => Ok(()),
      status => Err(SiteProtectionError::Transport(format!(
        "the answer to a delete has status {status}"
      ))),
    }
  }

  async fn list<T: DeserializeOwned>(
    &self,
    path: String,
    options: &ListOptions,
  ) -> Result<Page<T>, SiteProtectionError> {
    let pairs = [
      ("cursor", options.cursor.clone()),
      ("limit", options.limit.map(|limit| limit.to_string())),
    ];
    let listing: Listing<T> = self.call(Method::GET, &with_query(path, &pairs)).await?;
    Ok(Page {
      data: listing.items,
      next_cursor: listing.next_cursor,
    })
  }

  /// One page of the sites of the project.
  pub async fn list_sites(&self, options: &ListOptions) -> Result<Page<Site>, SiteProtectionError> {
    self.list("/v1/sites".into(), options).await
  }

  /// Creates a site. The answer holds its secret, which is shown this once.
  pub async fn create_site(
    &self,
    name: &str,
    hostnames: &[String],
    options: &CreateSiteOptions,
  ) -> Result<SiteWithSecret, SiteProtectionError> {
    let body = NewSite {
      name,
      hostnames,
      options,
    };
    let key = options.idempotency_key.as_deref();
    self.call_json(Method::POST, "/v1/sites", &body, key).await
  }

  /// A site.
  pub async fn get_site(&self, site_id: &str) -> Result<Site, SiteProtectionError> {
    self.call(Method::GET, &site_path(site_id, "")).await
  }

  /// Changes the name, hostnames or development setting of a site.
  pub async fn update_site(
    &self,
    site_id: &str,
    options: &UpdateSiteOptions,
  ) -> Result<Site, SiteProtectionError> {
    let path = site_path(site_id, "");
    self.call_json(Method::PATCH, &path, options, None).await
  }

  /// Changes the captcha settings of a site.
  pub async fn update_captcha(
    &self,
    site_id: &str,
    options: &UpdateCaptchaOptions,
  ) -> Result<Site, SiteProtectionError> {
    let path = site_path(site_id, "/captcha");
    self.call_json(Method::PATCH, &path, options, None).await
  }

  /// Deletes a site; its widget and secrets stop within a minute.
  pub async fn delete_site(&self, site_id: &str) -> Result<(), SiteProtectionError> {
    self.delete(&site_path(site_id, "")).await
  }

  /// Gives a site a new secret, shown this once, beside the previous one.
  pub async fn rotate_secret(
    &self,
    site_id: &str,
    options: &RotateSecretOptions,
  ) -> Result<SiteWithSecret, SiteProtectionError> {
    let path = site_path(site_id, "/secrets");
    let rotated: SiteWithSecret = self
      .call_json(Method::POST, &path, &json!(options), None)
      .await?;
    if rotated.secret.is_none() {
      return Err(SiteProtectionError::Transport(
        "the answer holds no secret".into(),
      ));
    }
    Ok(rotated)
  }

  /// Ends a secret at once. The last valid one stays.
  pub async fn end_secret(
    &self,
    site_id: &str,
    secret_id: &str,
  ) -> Result<(), SiteProtectionError> {
    let path = site_path(site_id, &format!("/secrets/{}", encode(secret_id)));
    self.delete(&path).await
  }

  /// What happened on a site, day by day.
  pub async fn statistics(
    &self,
    site_id: &str,
    options: &StatisticsOptions,
  ) -> Result<Statistics, SiteProtectionError> {
    let day = |day: Option<NaiveDate>| day.map(|day| day.to_string());
    let path = with_query(
      site_path(site_id, "/statistics"),
      &[("from", day(options.from)), ("to", day(options.to))],
    );
    self.call(Method::GET, &path).await
  }

  /// One page of the recorded changes of a site, newest first.
  pub async fn audit_events(
    &self,
    site_id: &str,
    options: &ListOptions,
  ) -> Result<Page<AuditEvent>, SiteProtectionError> {
    self
      .list(site_path(site_id, "/audit-events"), options)
      .await
  }

  /// How much of the limits of the project is used.
  pub async fn usage(&self) -> Result<Usage, SiteProtectionError> {
    self.call(Method::GET, "/v1/usage").await
  }
}

#[cfg(test)]
mod tests {
  use super::*;
  use crate::auth::Credentials;

  #[test]
  fn a_client_without_a_named_address_calls_the_default_host() {
    if std::env::var_os("VIGRISE_ENDPOINT_URL").is_some()
      || std::env::var_os("VIGRISE_ENDPOINT_URL_SITE_PROTECTION").is_some()
    {
      return;
    }
    let client = SiteProtectionClient::new(Arc::new(Credentials::new("VGAKTEST", "secret")));
    assert_eq!(
      client.signed.endpoint(),
      "https://site-protection-api.vigrise.com"
    );
  }
}
