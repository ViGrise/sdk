//! What an error quotes of an answer that is not one of the services' own.

/// The longest quote of a body, in characters.
const QUOTED: usize = 200;

/// The start of `body` as text.
pub(crate) fn excerpt(body: &[u8]) -> String {
  String::from_utf8_lossy(body)
    .trim()
    .chars()
    .take(QUOTED)
    .collect()
}

/// The status, followed by the start of the body when there is one.
#[cfg(any(feature = "sts", feature = "accounts"))]
pub(crate) fn described(status: reqwest::StatusCode, body: &[u8]) -> String {
  let excerpt = excerpt(body);
  if excerpt.is_empty() {
    status.to_string()
  } else {
    format!("{status}: {excerpt}")
  }
}
