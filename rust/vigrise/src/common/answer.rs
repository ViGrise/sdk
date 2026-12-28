//! What an error quotes of an answer. A body of any origin is quoted on one
//! line: its control characters become spaces.

/// The longest quote of a body that is not one of the services' own, in
/// characters.
const QUOTED: usize = 200;

fn one_line(text: impl Iterator<Item = char>) -> String {
  text.map(|c| if c.is_control() { ' ' } else { c }).collect()
}

/// The start of a foreign `body` as text.
pub(crate) fn excerpt(body: &[u8]) -> String {
  one_line(String::from_utf8_lossy(body).trim().chars().take(QUOTED))
}

/// Whether `body` is an error of Accounts (`{"error": "...", ...}`) or of
/// Platform and the services (`{"error": {...}}`).
#[cfg(any(feature = "sts", feature = "accounts"))]
fn is_ours(body: &[u8]) -> bool {
  serde_json::from_slice::<serde_json::Value>(body).is_ok_and(|value| {
    value
      .get("error")
      .is_some_and(|error| error.is_string() || error.is_object())
  })
}

/// The status, followed by the body when there is one: the whole of our own
/// errors and the start of any other.
#[cfg(any(feature = "sts", feature = "accounts"))]
pub(crate) fn described(status: reqwest::StatusCode, body: &[u8]) -> String {
  let quote = if is_ours(body) {
    one_line(String::from_utf8_lossy(body).trim().chars())
  } else {
    excerpt(body)
  };
  if quote.is_empty() {
    status.to_string()
  } else {
    format!("{status}: {quote}")
  }
}
