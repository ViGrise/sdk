//! What every client of the crate sends as its name, and what it reports when
//! a proxy in front of a service refuses the request with a page of its own.

use std::sync::{Arc, Mutex};
use std::time::Duration;

use axum::Router;
use axum::extract::{Request, State};
use axum::http::StatusCode;
use serde_json::{Map, json};
use vigrise::accounts::oauth2::{IdTokenVerifier, OAuth2Client};
use vigrise::accounts::{AccountsError, Jwks};
use vigrise::auth::Credentials;
use vigrise::auth::metering::{UsageReporter, UsageReporterConfig};
use vigrise::auth::sts::{AssumeRoleRequest, StsClient};
use vigrise::auth::verify::{AuthorizeClient, AuthorizeRequest, Authorized, Authorizer, Principal};
use vigrise::site_protection::{SiteProtectionClient, VerifyOptions, verify_captcha};
use vigrise::speech::SpeechClient;
use vigrise::status_pages::StatusPagesClient;
use vigrise::storage::StorageClient;

const AGENT: &str = concat!("vigrise-sdk-rust/", env!("CARGO_PKG_VERSION"));

/// The page of a proxy, longer than what an error quotes.
fn page() -> String {
  format!("error code: 1010 {}", "x".repeat(300))
}

fn quoted(message: &str) {
  let page = page();
  assert!(message.contains("403"), "{message}");
  assert!(message.contains(&page[..200]), "{message}");
  assert!(!message.contains(&page[..201]), "{message}");
}

type Agents = Arc<Mutex<Vec<String>>>;

async fn refuse(State(agents): State<Agents>, request: Request) -> (StatusCode, String) {
  let agent = request
    .headers()
    .get("user-agent")
    .and_then(|value| value.to_str().ok())
    .unwrap_or_default();
  agents.lock().unwrap().push(agent.to_string());
  (StatusCode::FORBIDDEN, page())
}

async fn proxy() -> (String, Agents) {
  let agents = Agents::default();
  let app = Router::new().fallback(refuse).with_state(agents.clone());
  let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
  (url, agents)
}

fn credentials() -> Credentials {
  Credentials::new("VGAKTEST", "secret")
}

/// An unsigned RS256 token, enough to make a verifier fetch the keys.
const TOKEN: &str = "eyJhbGciOiJSUzI1NiIsImtpZCI6ImsifQ.e30.c2ln";

#[tokio::test]
async fn every_client_names_the_sdk_and_quotes_an_answer_that_is_not_ours() {
  let (url, agents) = proxy().await;
  let seen = |count: usize| {
    let agents = agents.lock().unwrap();
    assert_eq!(agents.len(), count);
    assert_eq!(agents[count - 1], AGENT);
  };

  let speech = SpeechClient::new(Arc::new(credentials())).with_endpoint(&url);
  quoted(&speech.list_voices().await.unwrap_err().to_string());
  seen(1);

  let storage = StorageClient::new(url.clone(), Arc::new(credentials()));
  quoted(&storage.list_buckets().await.unwrap_err().to_string());
  seen(2);

  let status_pages = StatusPagesClient::new(Arc::new(credentials())).with_endpoint(&url);
  quoted(&status_pages.get_page("pg_1").await.unwrap_err().to_string());
  seen(3);

  let sts = StsClient::new(format!("{url}/v1/assume-role"), credentials());
  let request = AssumeRoleRequest::new("vrn:vigrise:iam:p:role/r", "web");
  quoted(&sts.assume_role(&request).await.unwrap_err().to_string());
  seen(4);

  let oauth2 = OAuth2Client::new(
    format!("{url}/token"),
    "id",
    "secret",
    "http://app/callback",
  );
  let error = oauth2.exchange_code("code", "verifier").await.unwrap_err();
  quoted(&error.to_string());
  seen(5);

  let verifier = IdTokenVerifier::new("issuer", "id", Jwks::remote(format!("{url}/jwks")));
  let error = verifier.verify(TOKEN, None).await.unwrap_err();
  assert!(matches!(error, AccountsError::Jwks(_)), "{error:?}");
  quoted(&error.to_string());
  seen(6);

  let sites = SiteProtectionClient::new(Arc::new(credentials())).with_endpoint(&url);
  quoted(&sites.usage().await.unwrap_err().to_string());
  seen(7);

  let options = VerifyOptions {
    endpoint: Some(url.clone()),
    ..Default::default()
  };
  assert!(verify_captcha("sps_x", "token", &options).await.is_err());
  seen(8);
}

#[tokio::test]
async fn a_caller_keeps_the_agent_of_their_own_client() {
  let (url, agents) = proxy().await;
  let http = reqwest::Client::builder()
    .user_agent("their-app/1")
    .build()
    .unwrap();
  let oauth2 = OAuth2Client::new(
    format!("{url}/token"),
    "id",
    "secret",
    "http://app/callback",
  )
  .with_client(http);
  let _ = oauth2.exchange_code("code", "verifier").await;
  assert_eq!(*agents.lock().unwrap(), ["their-app/1"]);
}

#[tokio::test]
async fn the_authorize_call_names_the_sdk() {
  let (url, agents) = proxy().await;
  let client = AuthorizeClient::new(format!("{url}/authorize"), credentials());
  let request = AuthorizeRequest {
    security_token: None,
    access_key_id: "VGAKUSER".into(),
    string_to_sign: "sts".into(),
    signature: "sig".into(),
    action: "speech:SynthesizeSpeech".into(),
    resources: vec![],
    context: Map::from_iter([("k".to_string(), json!("v"))]),
    usage: Default::default(),
    streaming_signing_key: false,
    presigned_expires: None,
    delegation_token: None,
    delegation_audience: None,
  };
  assert!(client.authorize(&request).await.is_err());
  assert!(agents.lock().unwrap().iter().all(|agent| agent == AGENT));
  assert!(!agents.lock().unwrap().is_empty());
}

#[tokio::test(flavor = "multi_thread")]
async fn the_usage_report_names_the_sdk() {
  let (url, agents) = proxy().await;
  let mut config = UsageReporterConfig::new(format!("{url}/usage"), credentials(), "speech");
  config.flush_interval = Duration::from_millis(10);
  config.retry_backoff = Duration::from_millis(1);
  let reporter = UsageReporter::spawn(config);
  reporter.record(
    &Authorized {
      principal: Principal {
        vrn: "vrn:vigrise:iam:p:user/u".into(),
        id: Default::default(),
        principal_type: "User".into(),
        name: "u".into(),
        project_id: Default::default(),
        organization_id: Default::default(),
        source_identity: None,
        source_principal: None,
        on_behalf_of: None,
      },
      tier: None,
      quotas: vec![],
      usage: Default::default(),
      leases: vec![],
      signing_key: None,
      delegation_token: None,
      auth_deadline: None,
    },
    "speech:SynthesizeSpeech",
    "characters",
    1,
  );
  reporter.shutdown().await;
  assert_eq!(
    agents.lock().unwrap().first().map(String::as_str),
    Some(AGENT)
  );
}

/// Answers every request with `body` and status 400.
async fn answering(body: String) -> String {
  let app = Router::new().fallback(move || {
    let body = body.clone();
    async move { (StatusCode::BAD_REQUEST, body) }
  });
  let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
  url
}

async fn exchange_error(body: String) -> String {
  let url = answering(body).await;
  OAuth2Client::new(
    format!("{url}/token"),
    "id",
    "secret",
    "http://app/callback",
  )
  .exchange_code("code", "verifier")
  .await
  .unwrap_err()
  .to_string()
}

#[tokio::test]
async fn a_foreign_body_cannot_start_a_line_or_drive_a_terminal() {
  let page = "denied\r\nERROR forged\u{1b}[2J";
  let message = exchange_error(page.to_string()).await;
  assert!(message.contains("denied  ERROR forged [2J"), "{message:?}");
  assert!(!message.chars().any(char::is_control), "{message:?}");

  let url = answering(page.to_string()).await;
  let speech = SpeechClient::new(Arc::new(credentials())).with_endpoint(&url);
  let message = speech.list_voices().await.unwrap_err().to_string();
  assert!(!message.chars().any(char::is_control), "{message:?}");
}

#[tokio::test]
async fn an_error_of_accounts_or_platform_is_quoted_in_full() {
  let description = "d".repeat(400);
  for body in [
    json!({"error": "invalid_grant", "error_description": description}),
    json!({"error": {"code": "AccessDenied", "message": description}}),
  ] {
    let message = exchange_error(body.to_string()).await;
    assert!(message.contains(&description), "{message}");
  }
}
