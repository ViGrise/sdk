//! Verifies a captcha token, or lists the sites of the project.
//!
//! `cargo run --example site_protection --features site-protection -- <token>`
//! verifies it with the secret in `CAPTCHA_SECRET`. Without a token it prints
//! the sites, with credentials from the environment or `~/.vigrise/credentials`.
//! `VIGRISE_ENDPOINT_URL_SITE_PROTECTION` names another address of the service.

use std::sync::Arc;

use vigrise::auth::Credentials;
use vigrise::site_protection::{
  CaptchaVerification, ListOptions, SiteProtectionClient, VerifyOptions, verify_captcha,
};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
  if let Some(token) = std::env::args().nth(1) {
    let secret = std::env::var("CAPTCHA_SECRET")?;
    match verify_captcha(&secret, &token, &VerifyOptions::default()).await? {
      CaptchaVerification::Accepted(captcha) => println!("accepted from {}", captcha.hostname),
      CaptchaVerification::Refused { error_codes } => println!("refused: {error_codes:?}"),
    }
    return Ok(());
  }
  let sites = SiteProtectionClient::new(Arc::new(Credentials::resolve()?));
  let mut options = ListOptions::default();
  loop {
    let page = sites.list_sites(&options).await?;
    for site in &page.data {
      println!("{} {} {}", site.id, site.state, site.name);
    }
    if page.next_cursor.is_none() {
      return Ok(());
    }
    options.cursor = page.next_cursor;
  }
}
