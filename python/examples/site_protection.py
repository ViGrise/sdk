"""Verifies a captcha token, or lists the sites of the project.

`python examples/site_protection.py <token>` verifies it with the secret in `CAPTCHA_SECRET`.
Without a token it prints the sites, with credentials from the environment or
`~/.vigrise/credentials`. `VIGRISE_ENDPOINT_URL_SITE_PROTECTION` names another address.
"""

import os
import sys

from vigrise.site_protection import SiteProtectionClient, verify_captcha


def main() -> None:
  if len(sys.argv) > 1:
    captcha = verify_captcha(os.environ["CAPTCHA_SECRET"], sys.argv[1])
    print(f"accepted from {captcha.hostname}" if captcha else f"refused: {captcha.error_codes}")
    return
  with SiteProtectionClient() as sites:
    cursor = None
    while True:
      page = sites.list_sites(cursor=cursor)
      for site in page.data:
        print(site.id, site.state, site.name)
      cursor = page.next_cursor
      if cursor is None:
        break


if __name__ == "__main__":
  main()
