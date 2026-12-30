# vigrise

The ViGrise SDK for Python: request signing, credentials and clients for
ViGrise services, each service in its own subpackage. Requires Python 3.9; the core has no dependencies.

```sh
pip install "vigrise[site-protection,speech,status-pages,storage]"
```

| Extra | Pulls | For |
| --- | --- | --- |
| `requests` | `requests` | `vigrise.auth.requests_auth.ViGriseAuth` |
| `httpx` | `httpx` | `vigrise.auth.httpx_auth.ViGriseHttpxAuth` |
| `site-protection`, `speech`, `status-pages`, `storage` | `httpx` | `vigrise.site_protection`, `vigrise.speech`, `vigrise.status_pages`, `vigrise.storage` |
| `accounts` | `httpx`, `PyJWT[crypto]` | `vigrise.accounts`: OAuth2/OIDC and back-channel logout |
| `all` | every extra | |

Each client has a sync class and an async class (`SpeechClient` and
`AsyncSpeechClient`, and so on) with the same operations.

## Guides

Signing with delegation headers is covered in the [signing guide](https://github.com/ViGrise/sdk/blob/main/docs/auth/README.md#signing-a-request). Each service has a guide with examples in
[`docs/`](https://github.com/ViGrise/sdk/tree/main/docs), and runnable examples live in
[`python/examples/`](https://github.com/ViGrise/sdk/tree/main/python/examples).

## Development

```bash
pip install -e ".[test]" && python -m pytest -q
```

## License

Apache-2.0
