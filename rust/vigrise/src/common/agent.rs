//! How the SDK names itself on the wire.

const USER_AGENT: &str = concat!("vigrise-sdk-rust/", env!("CARGO_PKG_VERSION"));

/// The builder of every HTTP client the crate creates. A header of a request
/// and a client that a caller passes in keep their own agent.
pub(crate) fn client_builder() -> reqwest::ClientBuilder {
  reqwest::Client::builder().user_agent(USER_AGENT)
}
