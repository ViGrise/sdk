//! ViGrise Site Protection: [`verify_captcha`] checks the token of a captcha
//! on your server, [`SiteProtectionClient`] manages sites.
//!
//! The default host is `https://site-protection-api.vigrise.com`; name another
//! with an `endpoint` or `VIGRISE_ENDPOINT_URL_SITE_PROTECTION`.
//!
//! ```no_run
//! use vigrise::site_protection::{CaptchaVerification, VerifyOptions, verify_captcha};
//!
//! # async fn run(secret: &str, token: &str) {
//! match verify_captcha(secret, token, &VerifyOptions::default()).await {
//!   Ok(CaptchaVerification::Accepted(captcha)) => println!("{}", captcha.hostname),
//!   Ok(CaptchaVerification::Refused { error_codes }) => println!("{error_codes:?}"),
//!   Err(unavailable) => println!("{unavailable}"),
//! }
//! # }
//! ```

mod client;
mod dto;
mod enums;
mod error;
mod verify;

pub use crate::common::pagination::Page;
pub use client::SiteProtectionClient;
pub use dto::*;
pub use enums::*;
pub use error::SiteProtectionError;
pub use verify::{
  AcceptedCaptcha, CaptchaVerification, VerifyError, VerifyOptions, verify_captcha,
};
