#![cfg(feature = "site-protection")]

use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde_json::{Value, json};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use vigrise::site_protection::{CaptchaVerification, VerifyError, VerifyOptions, verify_captcha};

#[derive(Clone)]
struct Seen {
  head: String,
  body: Value,
}

type Log = Arc<Mutex<Vec<Seen>>>;

/// Reads one request and answers as the reply says; a `drop` closes the
/// connection without an answer and `slow` answers after the client gave up.
async fn serve_one(mut stream: TcpStream, replies: Arc<Vec<Value>>, log: Log) {
  let mut data = Vec::new();
  let mut chunk = [0u8; 4096];
  let (head, body) = loop {
    let read = stream.read(&mut chunk).await.unwrap_or(0);
    if read == 0 {
      return;
    }
    data.extend_from_slice(&chunk[..read]);
    let text = String::from_utf8_lossy(&data).into_owned();
    let Some((head, body)) = text.split_once("\r\n\r\n") else {
      continue;
    };
    let length = head
      .lines()
      .find_map(|line| {
        let (name, value) = line.split_once(':')?;
        name
          .eq_ignore_ascii_case("content-length")
          .then(|| value.trim().parse::<usize>().unwrap())
      })
      .unwrap_or(0);
    if body.len() >= length {
      break (head.to_string(), body.to_string());
    }
  };
  let reply = {
    let mut log = log.lock().unwrap();
    log.push(Seen {
      head,
      body: serde_json::from_str(&body).unwrap_or(Value::Null),
    });
    replies[(log.len() - 1).min(replies.len() - 1)].clone()
  };
  if reply["drop"] == json!(true) {
    return;
  }
  let reply = if reply["slow"] == json!(true) {
    tokio::time::sleep(Duration::from_secs(3)).await;
    json!({"status": 200, "text": "late"})
  } else {
    reply
  };
  let payload = match reply.get("text") {
    Some(text) => text.as_str().unwrap().to_string(),
    None => reply["body"].to_string(),
  };
  let location = reply["location"]
    .as_str()
    .map(|to| format!("location: {to}\r\n"))
    .unwrap_or_default();
  let answer = format!(
    "HTTP/1.1 {} X\r\n{location}content-length: {}\r\nconnection: close\r\n\r\n{payload}",
    reply["status"],
    payload.len()
  );
  let _ = stream.write_all(answer.as_bytes()).await;
}

async fn fake(replies: Vec<Value>) -> (String, Log) {
  let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  let (replies, log) = (Arc::new(replies), Log::default());
  let seen = log.clone();
  tokio::spawn(async move {
    loop {
      let (stream, _) = listener.accept().await.unwrap();
      tokio::spawn(serve_one(stream, replies.clone(), log.clone()));
    }
  });
  (url, seen)
}

fn vectors() -> Value {
  let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
    .join("../../test-vectors/site-protection/verify.json");
  serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
}

fn text(value: &Value) -> Option<String> {
  value.as_str().map(str::to_string)
}

fn options(case: &Value, endpoint: &str) -> VerifyOptions {
  let hostname = &case["expected"]["hostname"];
  VerifyOptions {
    remote_ip: text(&case["remote_ip"]),
    idempotency_key: text(&case["idempotency_key"]),
    expected_action: text(&case["expected"]["action"]),
    expected_hostnames: match hostname {
      Value::String(name) => Some(vec![name.clone()]),
      Value::Array(names) => Some(names.iter().filter_map(text).collect()),
      _ => None,
    },
    endpoint: Some(endpoint.to_string()),
    timeout: Some(Duration::from_millis(400)),
  }
}

fn as_vector(outcome: &Result<CaptchaVerification, VerifyError>) -> Value {
  match outcome {
    Ok(CaptchaVerification::Accepted(passed)) => json!({
      "success": true,
      "challenge_ts": passed.challenge_ts.to_rfc3339_opts(chrono::SecondsFormat::AutoSi, true),
      "hostname": passed.hostname,
      "action": passed.action,
      "cdata": passed.cdata,
    }),
    Ok(CaptchaVerification::Refused { error_codes }) => {
      json!({"success": false, "error_codes": error_codes})
    }
    Err(error) => match error.status() {
      Some(status) => json!({"unavailable": true, "status": status}),
      None => json!({"unavailable": true}),
    },
  }
}

#[tokio::test]
async fn every_shared_vector() {
  let vectors = vectors();
  let secret = vectors["secret"].as_str().unwrap();
  for case in vectors["cases"].as_array().unwrap() {
    let name = case["name"].as_str().unwrap();
    let (url, log) = fake(case["replies"].as_array().unwrap().clone()).await;
    let response = case["response"].as_str().unwrap();
    let outcome = verify_captcha(secret, response, &options(case, &url)).await;
    assert_eq!(as_vector(&outcome), case["result"], "{name}");
    let accepted = case["result"]["success"] == json!(true);
    assert_eq!(
      outcome.as_ref().is_ok_and(CaptchaVerification::success),
      accepted,
      "{name}"
    );
    assert!(!format!("{outcome:?}").contains(secret), "{name}");
    if let Err(error) = &outcome {
      assert!(!error.to_string().contains(secret), "{name}");
    }

    let seen = log.lock().unwrap();
    assert_eq!(seen.len() as u64, case["requests"], "{name}");
    let Some(first) = seen.first() else { continue };
    assert!(
      first
        .head
        .starts_with("POST /v1/captcha/siteverify HTTP/1.1"),
      "{name}"
    );
    assert!(
      !first.head.to_lowercase().contains("authorization:"),
      "{name}"
    );
    let key = first.body["idempotency_key"].as_str().unwrap().to_string();
    match text(&case["idempotency_key"]).filter(|key| !key.is_empty()) {
      Some(given) => assert_eq!(key, given, "{name}"),
      None => assert!(
        (16..=128).contains(&key.len()) && key.bytes().all(|b| b.is_ascii_graphic()),
        "{name}: {key}"
      ),
    }
    let mut body = json!({"secret": secret, "response": response, "idempotency_key": key});
    if let Some(remote_ip) = case["remote_ip"].as_str() {
      body["remoteip"] = remote_ip.into();
    }
    for request in seen.iter() {
      assert_eq!(request.body, body, "{name}");
    }
  }
}

#[tokio::test]
async fn each_call_makes_a_key_of_its_own() {
  let reply = json!({"status": 200, "body": {"success": false, "error-codes": []}});
  let (url, log) = fake(vec![reply]).await;
  let options = VerifyOptions {
    endpoint: Some(url),
    ..Default::default()
  };
  for _ in 0..2 {
    verify_captcha("sps_x", "token", &options).await.unwrap();
  }
  let seen = log.lock().unwrap();
  assert_ne!(
    seen[0].body["idempotency_key"],
    seen[1].body["idempotency_key"]
  );
}

#[tokio::test]
async fn an_attempt_waits_two_seconds_without_a_timeout_of_the_caller() {
  let answer = json!({"status": 200, "body": {"success": false, "error-codes": []}});
  let (url, log) = fake(vec![json!({"slow": true}), answer]).await;
  let options = VerifyOptions {
    endpoint: Some(url),
    ..Default::default()
  };
  let started = std::time::Instant::now();
  verify_captcha("sps_x", "token", &options).await.unwrap();
  let waited = started.elapsed();
  assert!(
    waited >= Duration::from_millis(1900) && waited < Duration::from_millis(2900),
    "{waited:?}"
  );
  assert_eq!(log.lock().unwrap().len(), 2);
}

#[tokio::test]
async fn a_page_that_echoes_the_request_does_not_bring_the_secret_into_the_error() {
  let echo = json!({"status": 502, "text": "upstream refused {\"secret\":\"sps_echo\"}"});
  let (url, _) = fake(vec![echo]).await;
  let options = VerifyOptions {
    endpoint: Some(url),
    ..Default::default()
  };
  let error = verify_captcha("sps_echo", "token", &options)
    .await
    .unwrap_err();
  assert!(
    !format!("{error} {error:?}").contains("sps_echo"),
    "{error:?}"
  );
}
