use serde_json::{Map, Value};

use crate::common::answer::excerpt;
use crate::common::envelope::parse_error_envelope;
use crate::common::signed::SendError;

/// Errors of Status Pages calls.
#[derive(Debug, thiserror::Error)]
pub enum StatusPagesError {
  /// The service answered with an error, such as `SlugTaken`.
  #[error("{code} ({status}): {message}")]
  Service {
    /// HTTP status of the answer.
    status: u16,
    /// Error code of the service, such as `SlugTaken`.
    code: String,
    /// Human-readable message.
    message: String,
    /// The resource an answer refers to.
    resource_id: Option<String>,
    /// The other fields of the error, such as `quota` on limit refusals.
    details: Map<String, Value>,
  },
  /// The client has no address of the service: pass one to `with_endpoint` or
  /// set `VIGRISE_ENDPOINT_URL_STATUS_PAGES`.
  #[error("no endpoint: call with_endpoint or set VIGRISE_ENDPOINT_URL_STATUS_PAGES")]
  MissingEndpoint,
  /// An id is empty, `.` or `..`, which would change the route of the request;
  /// nothing was sent.
  #[error("an id is empty, `.` or `..`")]
  InvalidId,
  /// The request could not be sent, or the answer could not be read.
  #[error("request failed: {0}")]
  Transport(String),
  /// The request timed out.
  #[error("request timed out: {0}")]
  Timeout(String),
  /// The request could not be signed.
  #[error("signing failed: {0}")]
  Signing(String),
}

impl StatusPagesError {
  /// The service's error code, when the service answered with one.
  pub fn code(&self) -> Option<&str> {
    match self {
      Self::Service { code, .. } => Some(code),
      _ => None,
    }
  }

  /// The HTTP status, when the service answered.
  pub fn status(&self) -> Option<u16> {
    match self {
      Self::Service { status, .. } => Some(*status),
      _ => None,
    }
  }

  pub(crate) fn from_transport(error: reqwest::Error) -> Self {
    if error.is_timeout() {
      Self::Timeout(error.to_string())
    } else {
      Self::Transport(error.to_string())
    }
  }
}

/// The error an error response carries: `{"error": {"code", "message", ...}}`,
/// or the status when the body is not that envelope.
fn from_response(status: u16, body: &[u8]) -> StatusPagesError {
  match parse_error_envelope(body) {
    Some(envelope) => StatusPagesError::Service {
      status,
      code: envelope.code.unwrap_or_else(|| "UnknownError".into()),
      message: envelope.message,
      resource_id: envelope.resource_id,
      details: envelope.details,
    },
    None => StatusPagesError::Service {
      status,
      code: "UnknownError".into(),
      message: excerpt(body),
      resource_id: None,
      details: Map::new(),
    },
  }
}

impl From<SendError> for StatusPagesError {
  fn from(error: SendError) -> Self {
    match error {
      SendError::InvalidUrl(message) => Self::Transport(message),
      SendError::Signing(message) => Self::Signing(message),
      SendError::Transport(error) => Self::from_transport(error),
      SendError::Refused { status, body } => from_response(status, &body),
    }
  }
}
