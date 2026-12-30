// Verifies a captcha token, or lists the sites of the project.
//
// `node examples/site-protection.mjs <token>` verifies it with the secret in CAPTCHA_SECRET. Without
// a token it prints the sites, with credentials from VIGRISE_ACCESS_KEY_ID and
// VIGRISE_SECRET_ACCESS_KEY. VIGRISE_ENDPOINT_URL_SITE_PROTECTION names another address.
import { SiteProtectionClient, verifyCaptcha } from "@vigrise/sdk/site-protection";

const [token] = process.argv.slice(2);
if (token) {
  const captcha = await verifyCaptcha({ secret: process.env.CAPTCHA_SECRET, response: token });
  console.log(captcha.success ? `accepted from ${captcha.hostname}` : `refused: ${captcha.errorCodes}`);
} else {
  const sites = new SiteProtectionClient();
  let cursor;
  do {
    const page = await sites.listSites({ cursor });
    for (const site of page.data) console.log(site.id, site.state, site.name);
    cursor = page.nextCursor;
  } while (cursor);
}
