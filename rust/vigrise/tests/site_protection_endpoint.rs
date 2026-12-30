#![cfg(feature = "site-protection")]

//! Which address the clients of Site Protection call. The test changes the
//! process environment, so it is the only one of its binary.

use std::sync::{Arc, Mutex};

use axum::Router;
use axum::extract::{Request, State};
use vigrise::auth::Credentials;
use vigrise::site_protection::{SiteProtectionClient, VerifyOptions, verify_captcha};

type Seen = Arc<Mutex<Vec<String>>>;

async fn fake(name: &'static str, seen: Seen) -> String {
  let record = move |State(seen): State<Seen>, _: Request| async move {
    seen.lock().unwrap().push(name.to_string());
    r#"{"success":false,"error-codes":[]}"#
  };
  let app = Router::new().fallback(record).with_state(seen);
  let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
  url
}

/// Calls both clients and returns which fake each call reached.
async fn reached(endpoint: Option<&str>, seen: &Seen) -> Vec<String> {
  let options = VerifyOptions {
    endpoint: endpoint.map(str::to_string),
    ..Default::default()
  };
  verify_captcha("sps_x", "token", &options).await.unwrap();
  let mut client = SiteProtectionClient::new(Arc::new(Credentials::new("VGAKTEST", "secret")));
  if let Some(endpoint) = endpoint {
    client = client.with_endpoint(endpoint);
  }
  client.delete_site("site_1").await.unwrap_err();
  std::mem::take(&mut *seen.lock().unwrap())
}

#[test]
fn the_argument_wins_then_the_service_variable_then_the_shared_one() {
  let runtime = tokio::runtime::Runtime::new().unwrap();
  let seen = Seen::default();
  let argument = runtime.block_on(fake("argument", seen.clone()));
  let service = runtime.block_on(fake("service", seen.clone()));
  let shared = runtime.block_on(fake("shared", seen.clone()));
  // SAFETY: the only test of this binary, and no other thread reads the
  // environment while it is changed.
  unsafe {
    std::env::set_var("VIGRISE_ENDPOINT_URL_SITE_PROTECTION", &service);
    std::env::set_var("VIGRISE_ENDPOINT_URL", &shared);
  }
  let calls = runtime.block_on(reached(Some(&argument), &seen));
  assert_eq!(calls, ["argument", "argument"]);
  assert_eq!(
    runtime.block_on(reached(None, &seen)),
    ["service", "service"]
  );
  // SAFETY: as above; the calls before have ended.
  unsafe { std::env::remove_var("VIGRISE_ENDPOINT_URL_SITE_PROTECTION") };
  assert_eq!(runtime.block_on(reached(None, &seen)), ["shared", "shared"]);
}
