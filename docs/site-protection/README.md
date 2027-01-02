# Site Protection

A captcha for your own pages. The widget on your page gives the visitor a token,
and your server verifies that token before it acts. Without the verification the
captcha protects nothing: a script can post your form and skip the page.

| | Rust | TypeScript | Python |
| --- | --- | --- | --- |
| Package | `vigrise`, feature `site-protection` | `@vigrise/sdk/site-protection` | `vigrise.site_protection` (extra `site-protection`) |
| Verification | `verify_captcha` | `verifyCaptcha` | `verify_captcha`, `averify_captcha` |
| Management | `SiteProtectionClient` | `SiteProtectionClient` | `SiteProtectionClient`, `AsyncSiteProtectionClient` |
| Runs in | Tokio | Node 24; management also in browsers | Python 3.9+ |

## Verify a token

Verification needs the secret of the site and no VGR4 credentials. Call it on
your server, and keep the secret out of pages and repositories. Name the action
and the hosts you expect, so that a token solved for another form or on another
page is refused.

```rust
use vigrise::site_protection::{CaptchaVerification, VerifyOptions, verify_captcha};

let options = VerifyOptions {
    expected_action: Some("login".into()),
    expected_hostnames: Some(vec!["shop.example".into()]),
    ..Default::default()
};
match verify_captcha(&secret, &token, &options).await {
    Ok(CaptchaVerification::Accepted(_)) => println!("let the visitor in"),
    Ok(CaptchaVerification::Refused { error_codes }) => println!("refused: {error_codes:?}"),
    Err(unavailable) => println!("not verified: {unavailable}"),
}
```

```ts
import { CaptchaUnavailableError, verifyCaptcha } from "@vigrise/sdk/site-protection";

try {
  const captcha = await verifyCaptcha({
    secret,
    response: token,
    expected: { action: "login", hostname: "shop.example" },
  });
  console.log(captcha.success ? "let the visitor in" : `refused: ${captcha.errorCodes}`);
} catch (error) {
  if (!(error instanceof CaptchaUnavailableError)) throw error;
  console.log(`not verified: ${error.message}`);
}
```

```python
from vigrise.site_protection import CaptchaUnavailable, verify_captcha

try:
    captcha = verify_captcha(
        secret, token, expected_action="login", expected_hostname="shop.example"
    )
    print("let the visitor in" if captcha else f"refused: {captcha.error_codes}")
except CaptchaUnavailable as unavailable:
    print(f"not verified: {unavailable}")
```

An accepted token comes with the time it was solved (`challenge_ts`,
`challengeTs`), the `hostname` of the page, and the `action` and `cdata` you gave
the widget. A token is good for one verification. Give the address of the visitor
as `remote_ip` (`remoteIp`) when you have it. Internationalized hostnames are
written in punycode.

### Refusals

| Code | Cause |
| --- | --- |
| `missing-input-response` | The request holds no token; the SDK answers without a call |
| `invalid-input-response` | Not a token of this site |
| `timeout-or-duplicate` | The token expired or was verified before |
| `action-mismatch`, `hostname-mismatch` | The token is good, and is not for what you expect |
| `bad-request` | The service cannot read the request, for example an `idempotency_key` of a wrong form |
| `invalid-input-secret`, `missing-input-secret` | **Your configuration is wrong**: the secret is not one of an active site |

A wrong secret refuses every visitor, and looks to them like a failed captcha.
Write `invalid-input-secret` and `missing-input-secret` to your logs and alert on
them, apart from the refusals that a visitor causes.

### When the service does not answer

Each attempt waits 2 seconds (`timeout`, `timeoutMs`). A call that times out,
loses the connection or meets `503` is repeated once with the same idempotency
key, so the token is not spent twice. When there is still no verification, the
call fails: `VerifyError` in Rust, `CaptchaUnavailableError` in TypeScript,
`CaptchaUnavailable` in Python. The same happens on `429` and on an answer that
is not one of the service, such as the page of a proxy. A failure is never an
accepted token. Your application decides what follows: refusing the action and
asking the visitor to try again keeps the protection, while letting it through
removes the protection for as long as the failure lasts.

## Manage sites

Management calls are VGR4-signed for the `site-protection` service. A site has a
public site key for the widget and a secret for your server. The secret is shown
once, by the call that creates the site or rotates it, and debug output of the
answer redacts it. In TypeScript the JSON of that answer holds the secret, so it
goes to a secret store and into no log.

```rust
use std::sync::Arc;
use vigrise::auth::Credentials;
use vigrise::site_protection::*;

let sites = SiteProtectionClient::new(Arc::new(Credentials::resolve()?));
let options = CreateSiteOptions {
    idempotency_key: Some("shop-1".into()),
    ..Default::default()
};
let created = sites.create_site("Shop", &["shop.example".into()], &options).await?;
let secret = created.secret; // Store it now.
let rotated = sites.rotate_secret(&created.site.id, &RotateSecretOptions::default()).await?;
```

```ts
import { SiteProtectionClient } from "@vigrise/sdk/site-protection";

const sites = new SiteProtectionClient();
const created = await sites.createSite("Shop", ["shop.example"], { idempotencyKey: "shop-1" });
const secret = created.secret; // Store it now.
const rotated = await sites.rotateSecret(created.site.id);
```

```python
from vigrise.site_protection import SiteProtectionClient

with SiteProtectionClient() as sites:
    created = sites.create_site("Shop", ["shop.example"], idempotency_key="shop-1")
    secret = created.secret  # Store it now.
    rotated = sites.rotate_secret(created.site.id)
```

A repeated create with the same idempotency key answers the site without a
secret; rotate the secret if the first answer was lost. After a rotation the
previous secret keeps working for `previous_expires_in` seconds
(`previousExpiresIn`, a day by default), and `end_secret` (`endSecret`) ends it at
once. While two secrets are valid, another rotation is refused with `InvalidState`
(409).

| Operation | What it does |
| --- | --- |
| `list_sites`, `create_site`, `get_site`, `delete_site` | The sites of the project |
| `update_site` | Name, hostnames and the development setting |
| `update_captcha` | Mode, challenge types, strictness and what a visitor of high risk gets |
| `rotate_secret`, `end_secret` | Secrets |
| `statistics` | Counts day by day, at most 92 days, the last 30 by default |
| `audit_events` | Recorded changes of a site, newest first |
| `usage` | Sites and verifications of the month against the limits |

TypeScript names the operations in camel case. A hostname is a lower-case host
with a dot, or `*.` before one. With `development` a site takes local hosts
alone: `localhost`, names that end with `.localhost`, and `127.0.0.1`. Automated
browsers get tokens there and are refused on every other site. In
`update_captcha`, `types` set to `null` (`Some(None)` in Rust, `None` in Python)
returns to the default of the service.

## Errors

A refused management call carries the HTTP status, the `code` and `message` of
the error envelope, and its extra fields, such as `quota` on `LimitExceeded`.
Transport, timeout and signing failures are separate error types. A management
call is sent once; pass `idempotency_key` (`idempotencyKey`) to `create_site` to
repeat it safely.

## Endpoint

The service lives on `https://site-protection-api.vigrise.com`. To call another
address, pass `endpoint` or set `VIGRISE_ENDPOINT_URL_SITE_PROTECTION` (or
`VIGRISE_ENDPOINT_URL`), in the order of
[every service](../auth/README.md#endpoints).

## Examples

`rust/vigrise/examples/site_protection.rs`,
`typescript/sdk/examples/site-protection.mjs` and
`python/examples/site_protection.py` verify a token, or list the sites.
