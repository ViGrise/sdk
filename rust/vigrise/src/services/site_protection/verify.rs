//! Verification of a captcha token. It is authenticated by the secret of the
//! site and needs no VGR4 credentials.

use std::sync::OnceLock;
use std::time::Duration;

use chrono::{DateTime, Utc};
use serde_json::{Value, json};

use crate::common::agent::client_builder;
use crate::common::endpoint::resolve_endpoint;

const TIMEOUT: Duration = Duration::from_secs(2);

/// What a verification takes besides the secret and the token.
#[derive(Debug, Clone, Default)]
pub struct VerifyOptions {
  /// Address of the visitor.
  pub remote_ip: Option<String>,
  /// 1 to 128 printable ASCII characters that name this verification, so that
  /// a repeat of your own gets the same answer. A call without one makes one.
  pub idempotency_key: Option<String>,
  /// The `action` the widget was given. Another one refuses the token with
  /// `action-mismatch`.
  pub expected_action: Option<String>,
  /// The hosts the token may come from, internationalized ones in punycode.
  /// Another one refuses the token with `hostname-mismatch`.
  pub expected_hostnames: Option<Vec<String>>,
  /// Address of the service.
  pub endpoint: Option<String>,
  /// How long each of the two attempts may take; 2 seconds by default.
  pub timeout: Option<Duration>,
}

/// A token the service accepted.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AcceptedCaptcha {
  /// When the captcha was solved.
  pub challenge_ts: DateTime<Utc>,
  /// The host of the page that showed it.
  pub hostname: String,
  /// The `action` of the widget, empty without one.
  pub action: String,
  /// The `cdata` of the widget, empty without one.
  pub cdata: String,
}

/// The answer about a token.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CaptchaVerification {
  /// The token is good, and is spent by this answer.
  Accepted(AcceptedCaptcha),
  /// The token is refused.
  Refused {
    /// Why, such as `timeout-or-duplicate`. `invalid-input-secret` and
    /// `missing-input-secret` are faults of your configuration, which refuse
    /// every visitor: write them to your logs.
    error_codes: Vec<String>,
  },
}

impl CaptchaVerification {
  /// Whether the token was accepted.
  pub fn success(&self) -> bool {
    matches!(self, Self::Accepted(_))
  }
}

/// The service gave no verification: the token is neither accepted nor refused.
#[derive(Debug, thiserror::Error)]
pub enum VerifyError {
  /// No answer came in time.
  #[error("the captcha service did not answer in time")]
  Timeout,
  /// The service could not be reached, or the connection was lost.
  #[error("the captcha service could not be reached: {0}")]
  Transport(String),
  /// The answer holds no verification: the service is unavailable or limits the
  /// calls, or something in between answered for it.
  #[error("the captcha service gave no verification (status {status})")]
  Unreadable {
    /// HTTP status of the answer.
    status: u16,
  },
}

impl VerifyError {
  /// The HTTP status, when there was an answer.
  pub fn status(&self) -> Option<u16> {
    match self {
      Self::Unreadable { status } => Some(*status),
      _ => None,
    }
  }

  fn from_transport(error: reqwest::Error) -> Self {
    if error.is_timeout() {
      Self::Timeout
    } else {
      Self::Transport(error.without_url().to_string())
    }
  }

  /// Whether the same request may be sent again.
  fn is_passing(&self) -> bool {
    !matches!(self, Self::Unreadable { status } if *status != 503)
  }
}

/// A client that follows no redirect, which would take the secret elsewhere.
fn http() -> &'static reqwest::Client {
  static CLIENT: OnceLock<reqwest::Client> = OnceLock::new();
  CLIENT.get_or_init(|| {
    client_builder()
      .redirect(reqwest::redirect::Policy::none())
      .build()
      .expect("reqwest client builds with static configuration")
  })
}

/// Checks the token `response` of a captcha with the `secret` of its site.
///
/// A token is good for one verification. A call that times out, loses the
/// connection or meets `503` is repeated once with the same idempotency key. An
/// error means that there is no verification; decide what your application does
/// then, and treat the token as unchecked.
pub async fn verify_captcha(
  secret: &str,
  response: &str,
  options: &VerifyOptions,
) -> Result<CaptchaVerification, VerifyError> {
  if response.is_empty() {
    return Ok(CaptchaVerification::Refused {
      error_codes: vec!["missing-input-response".into()],
    });
  }
  let given = |value: &Option<String>| value.clone().filter(|value| !value.is_empty());
  let mut body = json!({
    "secret": secret,
    "response": response,
    "idempotency_key": given(&options.idempotency_key)
      .unwrap_or_else(|| uuid::Uuid::new_v4().to_string()),
  });
  if let Some(remote_ip) = given(&options.remote_ip) {
    body["remoteip"] = remote_ip.into();
  }
  let url = format!(
    "{}/v1/captcha/siteverify",
    resolve_endpoint("site-protection", options.endpoint.as_deref())
  );
  let timeout = options.timeout.unwrap_or(TIMEOUT);
  let answer = match attempt(&url, &body, timeout).await {
    Err(error) if error.is_passing() => attempt(&url, &body, timeout).await,
    answer => answer,
  }?;
  Ok(expect(answer, options))
}

async fn attempt(
  url: &str,
  body: &Value,
  timeout: Duration,
) -> Result<CaptchaVerification, VerifyError> {
  let response = http()
    .post(url)
    .timeout(timeout)
    .json(body)
    .send()
    .await
    .map_err(VerifyError::from_transport)?;
  let status = response.status().as_u16();
  let body = response
    .bytes()
    .await
    .map_err(VerifyError::from_transport)?;
  read(status, &body).ok_or(VerifyError::Unreadable { status })
}

/// The verification an answer holds. Status 400 can only refuse.
fn read(status: u16, body: &[u8]) -> Option<CaptchaVerification> {
  if !matches!(status, 200 | 400) {
    return None;
  }
  let answer: Value = serde_json::from_slice(body).ok()?;
  let text = |name: &str| Some(answer.get(name)?.as_str()?.to_string());
  if !answer.get("success")?.as_bool()? {
    let error_codes = answer
      .get("error-codes")?
      .as_array()?
      .iter()
      .map(|code| code.as_str().map(str::to_string))
      .collect::<Option<_>>()?;
    return Some(CaptchaVerification::Refused { error_codes });
  }
  if status != 200 {
    return None;
  }
  Some(CaptchaVerification::Accepted(AcceptedCaptcha {
    challenge_ts: DateTime::parse_from_rfc3339(&text("challenge_ts")?)
      .ok()?
      .with_timezone(&Utc),
    hostname: text("hostname")?,
    action: text("action")?,
    cdata: text("cdata")?,
  }))
}

/// Refuses an accepted token of another action or host than the caller expects.
fn expect(answer: CaptchaVerification, options: &VerifyOptions) -> CaptchaVerification {
  let CaptchaVerification::Accepted(captcha) = &answer else {
    return answer;
  };
  let mut error_codes = Vec::new();
  if options
    .expected_action
    .as_ref()
    .is_some_and(|action| *action != captcha.action)
  {
    error_codes.push("action-mismatch".to_string());
  }
  if options.expected_hostnames.as_ref().is_some_and(|names| {
    !names
      .iter()
      .any(|name| name.eq_ignore_ascii_case(&captcha.hostname))
  }) {
    error_codes.push("hostname-mismatch".to_string());
  }
  if error_codes.is_empty() {
    answer
  } else {
    CaptchaVerification::Refused { error_codes }
  }
}
