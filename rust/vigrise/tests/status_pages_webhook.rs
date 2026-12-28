#![cfg(feature = "status-pages")]

use std::time::Duration;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use chrono::{TimeZone, Utc};
use hmac::{Hmac, KeyInit, Mac};
use http::{HeaderMap, HeaderValue};
use vigrise::status_pages::WebhookError;
use vigrise::status_pages::webhook::verify_webhook_at;

#[test]
fn a_verified_webhook_becomes_an_event_and_a_changed_body_is_refused() {
  let secret = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw";
  let body =
    r#"{"type":"incident.created","timestamp":"2026-12-29T10:00:00Z","data":{"id":"inc_1"}}"#;
  let now = Utc.with_ymd_and_hms(2026, 12, 29, 10, 0, 1).unwrap();
  let key = STANDARD.decode(&secret[6..]).unwrap();
  let mut mac = Hmac::<sha2::Sha256>::new_from_slice(&key).unwrap();
  mac.update(format!("evt_1.{}.{body}", now.timestamp()).as_bytes());
  let signature = format!("v1,{}", STANDARD.encode(mac.finalize().into_bytes()));
  let mut headers = HeaderMap::new();
  headers.insert("webhook-id", HeaderValue::from_static("evt_1"));
  headers.insert("webhook-timestamp", now.timestamp().into());
  headers.insert(
    "webhook-signature",
    HeaderValue::from_str(&signature).unwrap(),
  );
  let tolerance = Duration::from_secs(300);
  let verify = |body: &str| verify_webhook_at(secret, &headers, body.as_bytes(), tolerance, now);

  let event = verify(body).unwrap();
  assert_eq!(
    (event.id.as_str(), event.kind.as_str()),
    ("evt_1", "incident.created")
  );
  assert_eq!(event.data["id"], "inc_1");
  assert!(matches!(
    verify(&body.replace("inc_1", "inc_2")),
    Err(WebhookError::SignatureMismatch)
  ));
}
