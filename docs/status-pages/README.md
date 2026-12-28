# Status Pages

Hosted status pages: pages with their components, incidents, scheduled
maintenance, HTTP monitors, metrics, subscribers, custom domains, private
audiences and webhooks. Every call is VGR4-signed for the `status-pages`
service.

| | Rust | TypeScript | Python |
| --- | --- | --- | --- |
| Package | `vigrise`, feature `status-pages` | `@vigrise/sdk/status-pages` | `vigrise.status_pages` (extra `status-pages`) |
| Client | `StatusPagesClient` | `StatusPagesClient` | `StatusPagesClient`, `AsyncStatusPagesClient` |
| Runs in | Tokio | Node 24 and browsers | Python 3.9+ |

## Endpoint

The service has no default host. Pass the address to the client, or set
`VIGRISE_ENDPOINT_URL_STATUS_PAGES` (or `VIGRISE_ENDPOINT_URL`). Without one, the
TypeScript and Python constructors fail, and every call of the Rust client
returns `StatusPagesError::MissingEndpoint`.

## Set the status of a component

```rust
use std::sync::Arc;
use vigrise::auth::Credentials;
use vigrise::status_pages::{ComponentStatus, StatusPagesClient};

let status_pages = StatusPagesClient::new(Arc::new(Credentials::resolve()?)).with_endpoint(endpoint);
status_pages.set_component_status(page_id, component_id, Some(ComponentStatus::PartialOutage)).await?;
// Back to what monitors, maintenance and providers say.
status_pages.set_component_status(page_id, component_id, None).await?;
```

```ts
import { StatusPagesClient } from "@vigrise/sdk/status-pages";

const statusPages = new StatusPagesClient({ endpoint });
await statusPages.setComponentStatus(pageId, componentId, "partial_outage");
await statusPages.setComponentStatus(pageId, componentId, null);
```

```python
from vigrise.status_pages import ComponentStatus, StatusPagesClient

with StatusPagesClient(endpoint=endpoint) as status_pages:
    status_pages.set_component_status(page_id, component_id, ComponentStatus.PARTIAL_OUTAGE)
    status_pages.set_component_status(page_id, component_id, None)
```

## Open and resolve an incident

An incident gives its components the statuses you name; resolving it returns them
to automatic. An update that reopens it sets the statuses in its `components`,
or applies the last ones again without them. Subscribers are told of an incident, a maintenance and their
messages unless `notify` is false.

```rust
use vigrise::status_pages::*;

let mut opened = NewIncident::new(
    "Errors on the API",
    Impact::Major,
    IncidentState::Investigating,
    "We are looking into it.",
);
opened.components = vec![AffectedComponent {
    id: component_id.into(),
    status: ComponentStatus::PartialOutage,
}];
let incident = status_pages
    .create_incident(
        page_id,
        &opened,
        &CreateIncidentOptions::default(),
    )
    .await?;
status_pages
    .create_incident_update(
        page_id,
        &incident.id,
        &NewIncidentUpdate::new(IncidentState::Resolved, "Fixed."),
        &CreateIncidentUpdateOptions::default(),
    )
    .await?;
```

```ts
const incident = await statusPages.createIncident(pageId, {
  title: "Errors on the API",
  impact: "major",
  state: "investigating",
  body: "We are looking into it.",
  components: [{ id: componentId, status: "partial_outage" }],
});
await statusPages.createIncidentUpdate(pageId, incident.id, { state: "resolved", body: "Fixed." });
```

```python
from vigrise.status_pages import AffectedComponent, ComponentStatus, Impact, IncidentState

incident = status_pages.create_incident(
    page_id,
    title="Errors on the API",
    impact=Impact.MAJOR,
    state=IncidentState.INVESTIGATING,
    body="We are looking into it.",
    components=[AffectedComponent(component_id, ComponentStatus.PARTIAL_OUTAGE)],
)
status_pages.create_incident_update(page_id, incident.id, state=IncidentState.RESOLVED, body="Fixed.")
```

## Change a field or clear it

An update changes only the fields you set. A field that can be empty also takes a
value that clears it.

| | Leave as it is | Clear |
| --- | --- | --- |
| Rust | `None` | `Some(None)` |
| TypeScript | leave the key out | `null` |
| Python | leave the argument out (`UNSET`) | `None` |

These are `support_url` of a page, `group_id` and `provider` of a component,
`body_contains` and `degraded_above_ms` of a monitor. The headers of a monitor are
replaced as a whole; an empty set removes them. Answers carry only their names. An
empty text clears a `description`.

## Ids

The clients refuse an id that is empty, `.` or `..` before they send anything,
because a URL drops such a segment.

## Lists

A list answers one page: its items in `data` and the cursor of the next page in
`next_cursor` (`nextCursor`), which is absent on the last page.

```ts
let cursor: string | undefined;
do {
  const pages = await statusPages.listPages({ cursor, limit: 100 });
  for (const page of pages.data) console.log(page.url, page.status);
  cursor = pages.nextCursor;
} while (cursor);
```

## Operations

The names below are those of Rust and Python; TypeScript uses their camelCase
form.

| Resource | Operations |
| --- | --- |
| Pages | `list_pages`, `create_page`, `get_page`, `update_page`, `delete_page`, `publish_page`, `unpublish_page`, `set_page_logo`, `delete_page_logo` |
| Component groups | `list_component_groups`, `create_component_group`, `update_component_group`, `delete_component_group` |
| Components | `list_components`, `create_component`, `get_component`, `update_component`, `delete_component`, `set_component_status`, `order_components` |
| Incidents | `list_incidents`, `create_incident`, `get_incident`, `update_incident`, `delete_incident`, `create_incident_update`, `edit_incident_update` |
| Incident templates | `list_incident_templates`, `create_incident_template`, `update_incident_template`, `delete_incident_template` |
| Maintenance | `list_maintenances`, `create_maintenance`, `get_maintenance`, `update_maintenance`, `delete_maintenance`, `create_maintenance_update`, `start_maintenance`, `complete_maintenance`, `cancel_maintenance` |
| Monitors | `list_monitors`, `create_monitor`, `get_monitor`, `update_monitor`, `delete_monitor`, `list_check_results` |
| Metrics | `list_metrics`, `create_metric`, `update_metric`, `delete_metric`, `put_metric_points`, `get_metric_points` |
| Subscribers | `list_subscribers`, `create_subscriber`, `delete_subscriber`, `rotate_subscriber_secret` |
| Custom domains | `list_domains`, `create_domain`, `delete_domain`, `check_domain` |
| Private pages | `list_audience_groups`, `create_audience_group`, `update_audience_group`, `delete_audience_group`, `list_visitors`, `create_visitor`, `update_visitor`, `delete_visitor` |
| Project | `list_providers`, `list_audit_events`, `get_usage` |

A metric has a source: `custom` takes the points you send, `monitor` shows the
latency of the monitor you name in `monitor_id`. `get_metric_points` averages
the points per step of 60 to 86400 seconds, and answers the step it used with
the points. It takes its span as `from` and `to`, in Python as `from_` and `to`.

## Custom domains

A custom domain is a subdomain such as `status.example.com`; a registrable domain
itself is refused. Set one CNAME record for the host that points to
`cname_target`, the address of the page (`<slug>.<pages domain>`). Do not proxy
the record on your side: a proxied host answers with addresses of the proxy and
shows no CNAME. After you change the slug of the page, point the record to the
new target: an `active` domain whose `current_target`, what the record named at
the last check, differs from `cname_target` needs this. `check_domain` checks the domain again, and `problem` names what it
found:

| `problem` | Meaning |
| --- | --- |
| `no_record` | The host has no CNAME record |
| `wrong_target` | The record points elsewhere |
| `proxied` | The host is proxied and shows no CNAME |
| `lookup_failed` | The record could not be looked up |
| `certificate` | Cloudflare has not issued a certificate for the host yet |
| `provider` | Cloudflare could not be reached or refused the host |

## Webhooks

Every webhook subscriber has a signing secret of its own. Creating the
subscriber answers it once as `secret`, and `rotate_subscriber_secret` replaces
it; a visitor who subscribes on the page reads it on the page that confirms the
subscription. Keep it when you receive it: no call reads it again. The secret
is left out of the Rust `Debug` output and the Python `repr` of a subscriber
and of a rotated secret, and of what Node's `console.log` and `util.inspect`
show in TypeScript; `JSON.stringify` and a browser console show it. The
`confirm_url` and `unsubscribe_url` of a message carry tokens of the receiver:
Rust `Debug` and Python `repr` leave them out, and TypeScript shows them.

```ts
const { id, secret } = await statusPages.createSubscriber(pageId, "webhook", "https://example.com/status-hook");
```

Verification follows Standard Webhooks and needs no credentials or network: it
checks `webhook-id`, `webhook-timestamp` and `webhook-signature` against the raw
body, refuses timestamps more than five minutes from the clock, and returns the
event with typed data.

| Type | Data |
| --- | --- |
| `subscription.confirm` | the page and `confirm_url` |
| `incident.created`, `incident.updated`, `incident.resolved` | the page, the incident and `unsubscribe_url` |
| `maintenance.scheduled`, `maintenance.started`, `maintenance.updated`, `maintenance.completed`, `maintenance.cancelled` | the page, the maintenance and `unsubscribe_url` |

A receiver gets types added later with their data as sent, and should accept
them.

```rust
use vigrise::status_pages::{WebhookData, verify_webhook};

let event = verify_webhook(&secret, &headers, &raw_body)?;
match event.data {
    WebhookData::Incident(data) => println!("{} {}", event.kind, data.incident.title),
    _ => println!("{}", event.kind),
}
```

```ts
import { verifyWebhook } from "@vigrise/sdk/status-pages";

const event = await verifyWebhook(secret, request.headers, rawBody);
if (event.subject === "incident") console.log(event.type, event.data.incident.title);
```

```python
from vigrise.status_pages import IncidentEventData, verify_webhook

event = verify_webhook(secret, request.headers, raw_body)
if isinstance(event.data, IncidentEventData):
    print(event.type, event.data.incident.title)
```

## Errors and retries

Service errors carry the HTTP status, the `code` and `message` of the error
envelope, and its extra fields, such as `quota` on limit refusals. Transport,
signing and timeout failures are separate error types. Nothing is retried
automatically; pass `idempotency_key` (`idempotencyKey`) to a call that creates
something to repeat it safely. A repeat answers the resource as it is, without
a secret that is shown once; when the resource is gone, it fails with
`IdempotencyReplayed`, whose `resource_id` names what the key created. A
repeated creation of a webhook subscriber therefore has no `secret`: if the
first answer was lost, call `rotate_subscriber_secret` with the id of the
subscriber for a new one.

## Examples

`rust/vigrise/examples/status_pages.rs`, `typescript/sdk/examples/status-pages.mjs`
and `python/examples/status_pages.py` list the pages, or set the status of a
component and return it to automatic.
