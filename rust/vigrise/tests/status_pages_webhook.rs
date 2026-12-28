#![cfg(feature = "status-pages")]

use std::path::PathBuf;
use std::time::Duration;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use chrono::{TimeZone, Utc};
use hmac::{Hmac, KeyInit, Mac};
use http::{HeaderMap, HeaderValue};
use serde_json::{Value, json};
use vigrise::status_pages::webhook::verify_webhook_at;
use vigrise::status_pages::{
  ComponentStatus, MaintenanceState, WebhookData, WebhookError, WebhookEvent,
};

const SECRET: &str = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw";

fn messages() -> Vec<Value> {
  let path =
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../test-vectors/status-pages/messages.json");
  let document: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
  document["messages"].as_array().unwrap().clone()
}

/// Signs `body` as the service does, and verifies `received` with that signature.
fn deliver(body: &str, received: &str) -> Result<WebhookEvent, WebhookError> {
  let now = Utc.with_ymd_and_hms(2026, 12, 29, 10, 0, 1).unwrap();
  let key = STANDARD.decode(&SECRET[6..]).unwrap();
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
  verify_webhook_at(
    SECRET,
    &headers,
    received.as_bytes(),
    Duration::from_secs(300),
    now,
  )
}

#[test]
fn every_message_type_has_its_typed_data() {
  for message in messages() {
    let body = message.to_string();
    let event = deliver(&body, &body).unwrap();
    assert_eq!(
      (event.id.as_str(), event.kind.as_str()),
      ("evt_1", message["type"].as_str().unwrap())
    );
    match event.data {
      WebhookData::SubscriptionConfirm(data) => {
        assert_eq!(event.kind, "subscription.confirm");
        assert_eq!(data.confirm_url, message["data"]["confirm_url"]);
      }
      WebhookData::Incident(data) => {
        assert!(event.kind.starts_with("incident."));
        assert_eq!(data.page.name, "Acme");
        assert_eq!(
          data.incident.components[0].status,
          ComponentStatus::PartialOutage
        );
        assert_eq!(data.incident.updates[0].body, "Looking");
      }
      WebhookData::Maintenance(data) => {
        assert!(event.kind.starts_with("maintenance."));
        assert_eq!(data.maintenance.state, MaintenanceState::Scheduled);
        assert_eq!(data.maintenance.components[0].name, "API");
      }
      WebhookData::Other(data) => {
        assert_eq!(event.kind, "component.added_later");
        assert_eq!(data, message["data"]);
      }
      other => panic!("{other:?}"),
    }
  }
}

#[test]
fn debug_output_holds_no_link_that_carries_a_token() {
  for message in messages() {
    let mut message = message;
    for field in ["confirm_url", "unsubscribe_url"] {
      if message["data"].get(field).is_some() || message["type"] == "component.added_later" {
        message["data"][field] = json!("https://acme.pages.test/subscriptions/t0ken");
      }
    }
    let body = message.to_string();
    let shown = format!("{:?}", deliver(&body, &body).unwrap());
    assert!(!shown.contains("t0ken"), "{shown}");
  }
}

#[test]
fn a_changed_body_is_refused() {
  let body = json!({"id": "evt_1", "type": "x", "timestamp": "2026-12-29T10:00:00Z", "data": {}});
  let body = body.to_string();
  assert!(matches!(
    deliver(&body, &body.replace("evt_1", "evt_2")),
    Err(WebhookError::SignatureMismatch)
  ));
}
