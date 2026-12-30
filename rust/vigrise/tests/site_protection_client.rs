#![cfg(feature = "site-protection")]

use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use axum::Router;
use axum::body::Body;
use axum::extract::{Request, State};
use axum::http::HeaderMap;
use axum::response::Response;
use chrono::NaiveDate;
use serde_json::{Value, json};
use vigrise::auth::Credentials;
use vigrise::site_protection::*;

#[derive(Clone, Debug)]
struct Seen {
  method: String,
  target: String,
  headers: HeaderMap,
  body: Vec<u8>,
}

#[derive(Clone)]
struct Shared {
  seen: Arc<Mutex<Vec<Seen>>>,
  answer: Arc<Mutex<(u16, String)>>,
}

async fn handle(State(shared): State<Shared>, request: Request) -> Response {
  let (parts, body) = request.into_parts();
  let body = axum::body::to_bytes(body, usize::MAX).await.unwrap();
  shared.seen.lock().unwrap().push(Seen {
    method: parts.method.to_string(),
    target: parts
      .uri
      .path_and_query()
      .map(|target| target.to_string())
      .unwrap_or_default(),
    headers: parts.headers,
    body: body.to_vec(),
  });
  // A redirect of the fake leads to a sign-in page that answers 200.
  let (status, body) = if parts.uri.path() == "/login" {
    (200, "<html>Sign in</html>".to_string())
  } else {
    shared.answer.lock().unwrap().clone()
  };
  let mut response = Response::builder().status(status);
  if (300..400).contains(&status) {
    response = response.header("location", "/login");
  }
  response
    .header("content-type", "application/json")
    .body(Body::from(body))
    .unwrap()
}

async fn fake() -> (SiteProtectionClient, Shared) {
  let shared = Shared {
    seen: Arc::default(),
    answer: Arc::new(Mutex::new((200, "{}".into()))),
  };
  let app = Router::new().fallback(handle).with_state(shared.clone());
  let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
  let client =
    SiteProtectionClient::new(Arc::new(Credentials::new("VGAKTEST", "secret"))).with_endpoint(url);
  (client, shared)
}

fn vectors() -> Value {
  let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
    .join("../../test-vectors/site-protection/requests.json");
  serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
}

fn answer(vectors: &Value, name: &str) -> String {
  let objects = &vectors["objects"];
  if let Some(item) = name.strip_prefix("list:") {
    json!({"items": [objects[item]], "next_cursor": vectors["next_cursor"]}).to_string()
  } else if name == "none" {
    String::new()
  } else {
    objects[name].to_string()
  }
}

fn text(value: &str) -> Option<String> {
  Some(value.into())
}

fn hosts() -> Vec<String> {
  vec!["shop.example".into()]
}

fn check_site(site: &Site) {
  assert_eq!(site.site_key, "spk_1");
  assert_eq!(site.state, SiteState::Active);
  assert_eq!(site.captcha.mode, CaptchaMode::Managed);
  assert_eq!(site.captcha.types, None);
  assert_eq!(site.captcha.at_high_risk, HighRiskAction::Challenge);
  assert_eq!(site.secrets[0].last_four, "x7Qa");
  assert_eq!(site.secrets[0].expires_at, None);
}

/// Calls the operation of a vector and checks what it read of the answer.
async fn call(c: &SiteProtectionClient, operation: &str) -> Result<(), SiteProtectionError> {
  let key = CreateSiteOptions {
    idempotency_key: text("key-1"),
    ..Default::default()
  };
  match operation {
    "list_sites" => {
      let page = c
        .list_sites(&ListOptions {
          cursor: text("a/b c"),
          limit: Some(10),
        })
        .await?;
      check_site(&page.data[0]);
      assert_eq!(page.next_cursor, text("next-1"));
    }
    "create_site" => {
      let options = CreateSiteOptions {
        development: Some(true),
        captcha: Some(UpdateCaptchaOptions {
          mode: Some(CaptchaMode::NonInteractive),
          types: Some(Some(vec![CaptchaType::Background, CaptchaType::Slider])),
          strictness: Some(Strictness::Strict),
          at_high_risk: Some(HighRiskAction::Refuse),
        }),
        ..key
      };
      let created = c.create_site("Shop", &hosts(), &options).await?;
      check_site(&created.site);
      assert_eq!(created.secret, text("sps_shown_once"));
      assert!(!format!("{created:?}").contains("sps_shown_once"));
    }
    "create_site_again" => {
      let replayed = c.create_site("Shop", &hosts(), &key).await?;
      assert_eq!(replayed.secret, None);
    }
    "get_site" => check_site(&c.get_site("site/1").await?),
    "update_site" => check_site(
      &c.update_site(
        "site_1",
        &UpdateSiteOptions {
          name: text("Shop 2"),
          hostnames: Some(hosts()),
          development: Some(false),
        },
      )
      .await?,
    ),
    "update_captcha" => check_site(
      &c.update_captcha(
        "site_1",
        &UpdateCaptchaOptions {
          mode: Some(CaptchaMode::Invisible),
          strictness: Some(Strictness::Relaxed),
          at_high_risk: Some(HighRiskAction::Challenge),
          ..Default::default()
        },
      )
      .await?,
    ),
    "default_types" => check_site(
      &c.update_captcha(
        "site_1",
        &UpdateCaptchaOptions {
          types: Some(None),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_site" => c.delete_site("site_1").await?,
    "rotate_secret" => {
      let options = RotateSecretOptions {
        previous_expires_in: Some(0),
      };
      let rotated = c.rotate_secret("site_1", &options).await?;
      assert_eq!(rotated.secret, text("sps_shown_once"));
    }
    "rotate_secret_default" => {
      c.rotate_secret("site_1", &RotateSecretOptions::default())
        .await?;
    }
    "end_secret" => c.end_secret("site_1", "sec_1").await?,
    "statistics" => {
      let day = |d| NaiveDate::from_ymd_opt(2026, 12, d);
      let statistics = c
        .statistics(
          "site_1",
          &StatisticsOptions {
            from: day(1),
            to: day(30),
          },
        )
        .await?;
      let first = &statistics.days[0];
      assert_eq!(Some(first.day), day(30));
      assert_eq!(first.types[0].kind, CaptchaType::Background);
      assert_eq!(first.types[0].fast, 2);
      assert_eq!(first.refused["timeout-or-duplicate"], 3);
      assert_eq!(first.refused_challenges, 4);
    }
    "audit_events" => {
      let options = ListOptions {
        limit: Some(100),
        ..Default::default()
      };
      let event = c.audit_events("site_1", &options).await?.data.remove(0);
      assert_eq!(event.actor_vrn, "operator");
      assert_eq!(event.source_identity, None);
      assert_eq!(event.details.fields, ["at_high_risk"]);
      assert_eq!(event.details.values.unwrap()["at_high_risk"], "refuse");
    }
    "usage" => {
      let usage = c.usage().await?;
      assert_eq!((usage.sites.used, usage.sites.limit), (2, Some(3)));
      assert_eq!(usage.verifications.month, "2026-12");
      assert_eq!(usage.verifications.limit, None);
    }
    other => panic!("no call for {other}"),
  }
  Ok(())
}

#[tokio::test]
async fn every_shared_vector_is_sent_and_its_answer_read() {
  let (client, shared) = fake().await;
  let vectors = vectors();
  for case in vectors["requests"].as_array().unwrap() {
    let operation = case["operation"].as_str().unwrap();
    *shared.answer.lock().unwrap() = (
      case["status"].as_u64().unwrap() as u16,
      answer(&vectors, case["answer"].as_str().unwrap()),
    );
    call(&client, operation).await.expect(operation);
    let seen = shared.seen.lock().unwrap().last().cloned().unwrap();
    assert_eq!(seen.method, case["method"], "{operation}");
    assert_eq!(seen.target, case["target"], "{operation}");
    let body: Value = if seen.body.is_empty() {
      Value::Null
    } else {
      serde_json::from_slice(&seen.body).unwrap()
    };
    assert_eq!(body, case["body"], "{operation}");
    let key = seen.headers.get("idempotency-key");
    assert_eq!(
      key.map(|key| key.to_str().unwrap()),
      case["idempotency_key"].as_str(),
      "{operation}"
    );
    let authorization = seen.headers["authorization"].to_str().unwrap();
    assert!(
      authorization.contains("/site-protection/"),
      "{authorization}"
    );
  }
}

#[tokio::test]
async fn a_refusal_keeps_the_code_and_the_quota() {
  let (client, shared) = fake().await;
  *shared.answer.lock().unwrap() = (
    429,
    json!({"error": {"code": "LimitExceeded", "message": "too many sites", "quota": "sites"}})
      .to_string(),
  );
  let error = client
    .create_site("Shop", &hosts(), &CreateSiteOptions::default())
    .await
    .unwrap_err();
  assert_eq!(error.status(), Some(429));
  assert_eq!(error.code(), Some("LimitExceeded"));
  let SiteProtectionError::Service { details, .. } = error else {
    panic!("a service error");
  };
  assert_eq!(details["quota"], "sites");
}

#[tokio::test]
async fn an_unreadable_answer_is_an_error_without_the_secret_of_its_body() {
  let (client, shared) = fake().await;
  for body in [
    "{\"site\":{},\"secret\":\"sps_cut",
    "{\"site\":\"sps_cut\",\"secret\":null}",
    "<html>sps_cut</html>",
  ] {
    *shared.answer.lock().unwrap() = (201, body.into());
    let error = client
      .create_site("Shop", &hosts(), &CreateSiteOptions::default())
      .await
      .unwrap_err();
    assert!(
      matches!(error, SiteProtectionError::Transport(_)),
      "{error:?}"
    );
    assert!(
      !format!("{error} {error:?}").contains("sps_cut"),
      "{error:?}"
    );
  }
}

#[tokio::test]
async fn an_id_that_would_change_the_route_sends_nothing() {
  let (client, shared) = fake().await;
  for id in ["", ".", ".."] {
    let error = client.end_secret("site_1", id).await.unwrap_err();
    assert!(matches!(error, SiteProtectionError::InvalidId), "{id}");
    let error = client.delete_site(id).await.unwrap_err();
    assert!(matches!(error, SiteProtectionError::InvalidId), "{id}");
  }
  assert!(shared.seen.lock().unwrap().is_empty());
}

#[tokio::test]
async fn a_delete_is_done_on_204_alone() {
  let (client, shared) = fake().await;
  for (status, body) in [
    (200, "<html>Sign in</html>"),
    (200, "{}"),
    (202, ""),
    (303, ""),
  ] {
    *shared.answer.lock().unwrap() = (status, body.into());
    for outcome in [
      client.delete_site("site_1").await,
      client.end_secret("site_1", "sec_1").await,
    ] {
      assert!(
        matches!(outcome, Err(SiteProtectionError::Transport(_))),
        "{status} {body}: {outcome:?}"
      );
    }
  }
}

#[tokio::test]
async fn a_new_secret_is_part_of_the_answer_that_creates_or_rotates() {
  let (client, shared) = fake().await;
  let site = vectors()["objects"]["site"].clone();
  let create = CreateSiteOptions::default();
  let rotate = RotateSecretOptions::default();

  *shared.answer.lock().unwrap() = (201, json!({"site": site}).to_string());
  let created = client.create_site("Shop", &hosts(), &create).await;
  assert!(
    matches!(created, Err(SiteProtectionError::Transport(_))),
    "{created:?}"
  );

  for body in [json!({"site": site}), json!({"site": site, "secret": null})] {
    *shared.answer.lock().unwrap() = (201, body.to_string());
    let rotated = client.rotate_secret("site_1", &rotate).await;
    assert!(
      matches!(rotated, Err(SiteProtectionError::Transport(_))),
      "{rotated:?}"
    );
  }
}
