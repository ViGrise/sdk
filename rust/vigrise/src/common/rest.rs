//! Paths, queries and lists of the JSON APIs with a cursor.

use percent_encoding::{AsciiSet, NON_ALPHANUMERIC, utf8_percent_encode};
use serde::Deserialize;

/// Characters left as they are in a path segment or query value.
const UNRESERVED: &AsciiSet = &NON_ALPHANUMERIC
  .remove(b'-')
  .remove(b'.')
  .remove(b'_')
  .remove(b'~');

/// A path segment or query value.
pub(crate) fn encode(value: &str) -> String {
  utf8_percent_encode(value, UNRESERVED).to_string()
}

/// Appends `?name=value&...` for the pairs that have a value.
pub(crate) fn with_query(path: String, pairs: &[(&str, Option<String>)]) -> String {
  let query: Vec<String> = pairs
    .iter()
    .filter_map(|(name, value)| {
      value
        .as_ref()
        .map(|value| format!("{name}={}", encode(value)))
    })
    .collect();
  if query.is_empty() {
    path
  } else {
    format!("{path}?{}", query.join("&"))
  }
}

/// Whether the path of `target` has a segment that a URL drops or folds, so
/// that the request would reach another route.
pub(crate) fn changes_route(target: &str) -> bool {
  let path = target.split('?').next().unwrap_or_default();
  path
    .split('/')
    .skip(1)
    .any(|segment| matches!(segment, "" | "." | ".."))
}

/// A list as a service answers it.
#[derive(Deserialize)]
pub(crate) struct Listing<T> {
  pub items: Vec<T>,
  #[serde(default)]
  pub next_cursor: Option<String>,
}
