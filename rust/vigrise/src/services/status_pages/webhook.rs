//! Verification of webhooks sent by ViGrise Status Pages, which follow Standard
//! Webhooks: HMAC-SHA256 over `<id>.<timestamp>.<body>` with the base64
//! decoded secret, sent as space-separated `v1,<base64>` entries.

use std::time::Duration;

use chrono::{DateTime, Utc};
use http::HeaderMap;
use serde_json::Value;

use crate::common::webhook::header;
pub use crate::common::webhook::{
  DEFAULT_TOLERANCE, SECRET_PREFIX, WebhookError, verify_signature_at,
};
use crate::status_pages::dto::{WebhookData, WebhookEvent};

/// Verifies a webhook and parses its event. `raw_body` is the request body as
/// received, before any JSON parsing.
pub fn verify_webhook_at(
  secret: &str,
  headers: &HeaderMap,
  raw_body: &[u8],
  tolerance: Duration,
  now: DateTime<Utc>,
) -> Result<WebhookEvent, WebhookError> {
  verify_signature_at(secret, headers, raw_body, tolerance, now)?;
  #[derive(serde::Deserialize)]
  struct Body {
    #[serde(rename = "type")]
    kind: String,
    timestamp: DateTime<Utc>,
    data: Value,
  }
  let body: Body = serde_json::from_slice(raw_body)
    .map_err(|error| WebhookError::InvalidPayload(error.to_string()))?;
  let data = WebhookData::read(&body.kind, body.data)
    .map_err(|error| WebhookError::InvalidPayload(error.to_string()))?;
  Ok(WebhookEvent {
    id: header(headers, "webhook-id")?.to_string(),
    kind: body.kind,
    timestamp: body.timestamp,
    data,
  })
}

/// Verifies a webhook against the current time with the default tolerance of
/// five minutes.
pub fn verify_webhook(
  secret: &str,
  headers: &HeaderMap,
  raw_body: &[u8],
) -> Result<WebhookEvent, WebhookError> {
  verify_webhook_at(secret, headers, raw_body, DEFAULT_TOLERANCE, Utc::now())
}

/// Like [`verify_webhook`] with a tolerance of your own.
pub fn verify_webhook_within(
  secret: &str,
  headers: &HeaderMap,
  raw_body: &[u8],
  tolerance: Duration,
) -> Result<WebhookEvent, WebhookError> {
  verify_webhook_at(secret, headers, raw_body, tolerance, Utc::now())
}
