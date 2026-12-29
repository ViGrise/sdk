#![cfg(feature = "status-pages")]

use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use axum::Router;
use axum::body::Body;
use axum::extract::{Request, State};
use axum::http::HeaderMap;
use axum::response::Response;
use chrono::{TimeZone, Utc};
use serde_json::{Value, json};
use vigrise::auth::Credentials;
use vigrise::status_pages::*;

#[derive(Clone, Debug)]
struct Seen {
  method: String,
  target: String,
  headers: HeaderMap,
  body: Vec<u8>,
}

impl Seen {
  fn header(&self, name: &str) -> Option<&str> {
    self.headers.get(name).and_then(|value| value.to_str().ok())
  }
}

#[derive(Clone)]
struct Shared {
  seen: Arc<Mutex<Vec<Seen>>>,
  answer: Arc<Mutex<(u16, String)>>,
}

struct Fake {
  url: String,
  shared: Shared,
}

impl Fake {
  fn answer(&self, status: u16, body: impl ToString) {
    *self.shared.answer.lock().unwrap() = (status, body.to_string());
  }

  fn last(&self) -> Seen {
    let seen = self.shared.seen.lock().unwrap();
    seen.last().cloned().expect("a request")
  }
}

async fn handle(State(shared): State<Shared>, request: Request) -> Response {
  let (parts, body) = request.into_parts();
  let body = axum::body::to_bytes(body, usize::MAX).await.unwrap();
  shared.seen.lock().unwrap().push(Seen {
    method: parts.method.to_string(),
    target: parts
      .uri
      .path_and_query()
      .map(|target| target.to_string())
      .unwrap_or_default(),
    headers: parts.headers,
    body: body.to_vec(),
  });
  let (status, body) = shared.answer.lock().unwrap().clone();
  Response::builder()
    .status(status)
    .header("content-type", "application/json")
    .body(Body::from(body))
    .unwrap()
}

async fn fake() -> Fake {
  let shared = Shared {
    seen: Arc::default(),
    answer: Arc::new(Mutex::new((200, "{}".into()))),
  };
  let app = Router::new().fallback(handle).with_state(shared.clone());
  let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
  let url = format!("http://{}", listener.local_addr().unwrap());
  tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
  Fake { url, shared }
}

fn client(fake: &Fake) -> StatusPagesClient {
  StatusPagesClient::new(Arc::new(Credentials::new("VGAKTEST", "secret"))).with_endpoint(&fake.url)
}

fn vectors() -> Value {
  let path =
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../test-vectors/status-pages/requests.json");
  serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
}

fn answer(vectors: &Value, name: &str) -> (u16, String) {
  let objects = &vectors["objects"];
  if let Some(item) = name.strip_prefix("list:") {
    let body = json!({"items": [objects[item]], "next_cursor": vectors["next_cursor"]});
    (200, body.to_string())
  } else if name == "providers" {
    (200, json!({"items": [objects["provider"]]}).to_string())
  } else if name == "none" {
    (204, String::new())
  } else {
    (200, objects[name].to_string())
  }
}

fn key() -> Option<String> {
  Some("key-1".into())
}

fn text(value: &str) -> Option<String> {
  Some(value.into())
}

/// Takes an answer that only has to have been read.
fn done<T>(_: T) {}

/// Calls the operation of a vector with the arguments its request stands for.
async fn call(c: &StatusPagesClient, operation: &str) -> Result<(), StatusPagesError> {
  let at = Utc.with_ymd_and_hms(2026, 12, 29, 10, 0, 0).unwrap();
  let later = Utc.with_ymd_and_hms(2026, 12, 29, 11, 0, 0).unwrap();
  let list = ListOptions::default();
  let p = "pg_1";
  match operation {
    "list_pages" => done(
      c.list_pages(&ListOptions {
        cursor: text("a/b c"),
        limit: Some(10),
      })
      .await?,
    ),
    "create_page" => done(
      c.create_page(
        "Acme",
        "acme",
        &CreatePageOptions {
          description: text("Our systems"),
          language: Some(Language::Vi),
          time_zone: text("Asia/Ho_Chi_Minh"),
          visibility: Some(Visibility::Private),
          support_url: text("https://acme.test/help"),
          auto_incidents: Some(false),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "get_page" => done(c.get_page("pg/1").await?),
    "update_page" => done(
      c.update_page(
        p,
        &UpdatePageOptions {
          name: text("Acme 2"),
          support_url: Some(None),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_page" => c.delete_page(p).await?,
    "publish_page" => done(c.publish_page(p).await?),
    "unpublish_page" => done(c.unpublish_page(p).await?),
    "delete_page_logo" => done(c.delete_page_logo(p).await?),
    "list_component_groups" => done(c.list_component_groups(p, &list).await?),
    "create_component_group" => done(
      c.create_component_group(
        p,
        "Core",
        &CreateComponentGroupOptions {
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "update_component_group" => done(
      c.update_component_group(
        p,
        "grp_1",
        &UpdateComponentGroupOptions { name: text("Edge") },
      )
      .await?,
    ),
    "delete_component_group" => c.delete_component_group(p, "grp_1").await?,
    "list_components" => done(
      c.list_components(
        p,
        &ListOptions {
          limit: Some(100),
          ..Default::default()
        },
      )
      .await?,
    ),
    "create_component" => done(
      c.create_component(
        p,
        "API",
        &CreateComponentOptions {
          description: text("Public API"),
          group_id: text("grp_1"),
          show_uptime: Some(false),
          provider: Some(ProviderLink {
            provider_id: "cloud".into(),
            component_id: "dns".into(),
          }),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "get_component" => done(c.get_component(p, "cmp_1").await?),
    "update_component" => done(
      c.update_component(
        p,
        "cmp_1",
        &UpdateComponentOptions {
          group_id: Some(None),
          provider: Some(None),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_component" => c.delete_component(p, "cmp_1").await?,
    "set_component_status" => done(
      c.set_component_status(p, "cmp_1", Some(ComponentStatus::MajorOutage))
        .await?,
    ),
    "return_component_status_to_automatic" => done(c.set_component_status(p, "cmp_1", None).await?),
    "order_components" => {
      c.order_components(
        p,
        &ComponentOrder {
          groups: vec!["grp_1".into()],
          components: vec![
            ComponentPlacement {
              id: "cmp_2".into(),
              group_id: text("grp_1"),
            },
            ComponentPlacement {
              id: "cmp_1".into(),
              group_id: None,
            },
          ],
        },
      )
      .await?
    }
    "list_incidents" => done(
      c.list_incidents(
        p,
        &ListIncidentsOptions {
          state: Some(IncidentFilter::Open),
          ..Default::default()
        },
      )
      .await?,
    ),
    "create_incident" => done(
      c.create_incident(
        p,
        &{
          let mut incident = NewIncident::new(
            "Errors",
            Impact::Major,
            IncidentState::Investigating,
            "Looking",
          );
          incident.components = vec![AffectedComponent {
            id: "cmp_1".into(),
            status: ComponentStatus::PartialOutage,
          }];
          incident
        },
        &CreateIncidentOptions {
          notify: Some(false),
          started_at: Some(at),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "get_incident" => done(c.get_incident(p, "inc_1").await?),
    "update_incident" => done(
      c.update_incident(
        p,
        "inc_1",
        &UpdateIncidentOptions {
          impact: Some(Impact::Minor),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_incident" => c.delete_incident(p, "inc_1").await?,
    "create_incident_update" => done(
      c.create_incident_update(
        p,
        "inc_1",
        &NewIncidentUpdate::new(IncidentState::Resolved, "Fixed"),
        &CreateIncidentUpdateOptions {
          notify: Some(true),
          idempotency_key: key(),
          ..Default::default()
        },
      )
      .await?,
    ),
    "edit_incident_update" => done(
      c.edit_incident_update(p, "inc_1", "upd_1", "Fixed now")
        .await?,
    ),
    "list_maintenances" => done(c.list_maintenances(p, &list).await?),
    "create_maintenance" => done(
      c.create_maintenance(
        p,
        &{
          let mut maintenance = NewMaintenance::new("Upgrade", at, later, "Planned");
          maintenance.component_ids = vec!["cmp_1".into()];
          maintenance
        },
        &CreateMaintenanceOptions {
          notify: Some(false),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "get_maintenance" => done(c.get_maintenance(p, "mnt_1").await?),
    "update_maintenance" => done(
      c.update_maintenance(
        p,
        "mnt_1",
        &UpdateMaintenanceOptions {
          ends_at: Some(Utc.with_ymd_and_hms(2026, 12, 29, 12, 0, 0).unwrap()),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_maintenance" => c.delete_maintenance(p, "mnt_1").await?,
    "create_maintenance_update" => done(
      c.create_maintenance_update(
        p,
        "mnt_1",
        "Halfway",
        &CreateMaintenanceUpdateOptions {
          notify: Some(true),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "start_maintenance" => done(c.start_maintenance(p, "mnt_1").await?),
    "complete_maintenance" => done(c.complete_maintenance(p, "mnt_1").await?),
    "cancel_maintenance" => done(c.cancel_maintenance(p, "mnt_1").await?),
    "list_incident_templates" => done(c.list_incident_templates(p, &list).await?),
    "create_incident_template" => done(
      c.create_incident_template(
        p,
        &{
          let mut template = NewIncidentTemplate::new(
            "Outage",
            "API down",
            Impact::Critical,
            IncidentState::Investigating,
            "We look",
          );
          template.component_ids = vec!["cmp_1".into()];
          template
        },
        &CreateIncidentTemplateOptions {
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "update_incident_template" => done(
      c.update_incident_template(
        p,
        "tpl_1",
        &UpdateIncidentTemplateOptions {
          component_ids: Some(vec![]),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_incident_template" => c.delete_incident_template(p, "tpl_1").await?,
    "list_monitors" => done(c.list_monitors(p, &list).await?),
    "create_monitor" => done(
      c.create_monitor(
        p,
        &NewMonitor::new("Health", "cmp_1", "https://acme.test/health"),
        &CreateMonitorOptions {
          method: Some(MonitorMethod::Head),
          expected_status: Some(vec!["2xx".into(), "301".into()]),
          body_contains: text("ok"),
          headers: Some(MonitorHeaders::from([
            ("authorization", "Bearer t"),
            ("x-api-key", "k"),
          ])),
          interval_seconds: Some(60),
          timeout_ms: Some(5000),
          degraded_above_ms: Some(800),
          enabled: Some(false),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "get_monitor" => done(c.get_monitor(p, "mon_1").await?),
    "update_monitor" => done(
      c.update_monitor(
        p,
        "mon_1",
        &UpdateMonitorOptions {
          body_contains: Some(None),
          degraded_above_ms: Some(None),
          headers: Some(MonitorHeaders::default()),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_monitor" => c.delete_monitor(p, "mon_1").await?,
    "list_check_results" => done(
      c.list_check_results(
        p,
        "mon_1",
        &ListOptions {
          limit: Some(2),
          ..Default::default()
        },
      )
      .await?,
    ),
    "list_metrics" => done(c.list_metrics(p, &list).await?),
    "create_metric" => done(
      c.create_metric(
        p,
        "Latency",
        MetricSource::Monitor,
        &CreateMetricOptions {
          monitor_id: text("mon_1"),
          unit: text("ms"),
          visible: Some(false),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "update_metric" => done(
      c.update_metric(
        p,
        "met_1",
        &UpdateMetricOptions {
          visible: Some(true),
          position: Some(2),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_metric" => c.delete_metric(p, "met_1").await?,
    "put_metric_points" => {
      c.put_metric_points(p, "met_1", &[MetricPoint { at, value: 1.5 }])
        .await?
    }
    "get_metric_points" => done(
      c.get_metric_points(
        p,
        "met_1",
        &MetricPointsOptions {
          from: Some(at),
          to: Some(later),
          step_seconds: Some(300),
        },
      )
      .await?,
    ),
    "list_subscribers" => done(c.list_subscribers(p, &list).await?),
    "create_subscriber" => done(
      c.create_subscriber(
        p,
        Channel::Email,
        "reader@example.com",
        &CreateSubscriberOptions {
          component_ids: Some(vec!["cmp_1".into()]),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "delete_subscriber" => c.delete_subscriber(p, "sub_1").await?,
    "rotate_subscriber_secret" => done(c.rotate_subscriber_secret(p, "sub_2").await?),
    "list_domains" => done(c.list_domains(p, &list).await?),
    "create_domain" => done(
      c.create_domain(
        p,
        "status.example.com",
        &CreateDomainOptions {
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "delete_domain" => c.delete_domain(p, "dom_1").await?,
    "check_domain" => done(c.check_domain(p, "dom_1").await?),
    "list_audience_groups" => done(c.list_audience_groups(p, &list).await?),
    "create_audience_group" => done(
      c.create_audience_group(
        p,
        "Partners",
        &CreateAudienceGroupOptions {
          component_ids: Some(vec!["cmp_1".into()]),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "update_audience_group" => done(
      c.update_audience_group(
        p,
        "aud_1",
        &UpdateAudienceGroupOptions {
          name: text("Resellers"),
          ..Default::default()
        },
      )
      .await?,
    ),
    "delete_audience_group" => c.delete_audience_group(p, "aud_1").await?,
    "list_visitors" => done(c.list_visitors(p, &list).await?),
    "create_visitor" => done(
      c.create_visitor(
        p,
        &VisitorAddress::EmailDomain("example.com".into()),
        &CreateVisitorOptions {
          audience_group_ids: Some(vec!["aud_1".into()]),
          idempotency_key: key(),
        },
      )
      .await?,
    ),
    "update_visitor" => done(
      c.update_visitor(
        p,
        "vis_1",
        &UpdateVisitorOptions {
          audience_group_ids: Some(vec![]),
        },
      )
      .await?,
    ),
    "delete_visitor" => c.delete_visitor(p, "vis_1").await?,
    "list_providers" => done(c.list_providers().await?),
    "list_audit_events" => done(c.list_audit_events(p, &list).await?),
    "get_usage" => done(c.get_usage(p).await?),
    other => panic!("no call for the vector {other}"),
  }
  Ok(())
}

#[tokio::test]
async fn every_vector_is_sent_and_its_answer_read() {
  let vectors = vectors();
  let fake = fake().await;
  let client = client(&fake);
  for case in vectors["requests"].as_array().unwrap() {
    let operation = case["operation"].as_str().unwrap();
    let (status, body) = answer(&vectors, case["answer"].as_str().unwrap());
    fake.answer(status, body);
    call(&client, operation)
      .await
      .unwrap_or_else(|error| panic!("{operation}: {error}"));
    let seen = fake.last();
    assert_eq!(seen.method, case["method"], "{operation}");
    assert_eq!(seen.target, case["target"], "{operation}");
    let sent: Value = if seen.body.is_empty() {
      Value::Null
    } else {
      assert_eq!(
        seen.header("content-type"),
        Some("application/json"),
        "{operation}"
      );
      serde_json::from_slice(&seen.body).unwrap()
    };
    assert_eq!(sent, case["body"], "{operation}");
    assert_eq!(
      seen.header("idempotency-key"),
      case["idempotency_key"].as_str(),
      "{operation}"
    );
    let authorization = seen.header("authorization").unwrap();
    assert!(authorization.contains("/status-pages/vgr4_request"));
  }
}

#[tokio::test]
async fn a_logo_is_sent_as_its_bytes() {
  let vectors = vectors();
  let fake = fake().await;
  fake.answer(200, &vectors["objects"]["page"]);
  let page = client(&fake)
    .set_page_logo("pg_1", &b"\x89PNG"[..], "image/png")
    .await
    .unwrap();
  let seen = fake.last();
  assert_eq!(
    (seen.method.as_str(), seen.target.as_str()),
    ("PUT", "/v1/pages/pg_1/logo")
  );
  assert_eq!(seen.header("content-type"), Some("image/png"));
  assert_eq!(seen.body, b"\x89PNG");
  assert_eq!(page.id, "pg_1");
}

#[tokio::test]
async fn answers_become_typed_objects() {
  let vectors = vectors();
  let fake = fake().await;
  let client = client(&fake);
  let list = ListOptions::default();

  fake.answer(200, answer(&vectors, "list:component").1);
  let components = client.list_components("pg_1", &list).await.unwrap();
  assert_eq!(components.next_cursor.as_deref(), Some("next-1"));
  let component = &components.data[0];
  assert_eq!(component.status, ComponentStatus::Degraded);
  assert_eq!(component.status_source, StatusSource::Person);
  assert_eq!(component.group_id, None);
  assert_eq!(component.uptime_90d, Some(99.5));
  assert_eq!(component.provider.as_ref().unwrap().provider_id, "cloud");

  fake.answer(200, answer(&vectors, "incident").1);
  let incident = client.get_incident("pg_1", "inc_1").await.unwrap();
  assert_eq!(incident.resolved_at, None);
  assert_eq!(
    incident.components[0].status,
    ComponentStatus::PartialOutage
  );
  assert_eq!(incident.updates[0].author, UpdateAuthor::Person);

  fake.answer(200, answer(&vectors, "usage").1);
  let usage = client.get_usage("pg_1").await.unwrap();
  assert_eq!(
    (usage.monitors.limit, usage.components.limit),
    (None, Some(10))
  );

  fake.answer(200, answer(&vectors, "monitor").1);
  let monitor = client.get_monitor("pg_1", "mon_1").await.unwrap();
  assert_eq!(
    (monitor.interval_seconds, monitor.effective_interval_seconds),
    (60, 300)
  );

  fake.answer(200, answer(&vectors, "points").1);
  let series = client
    .get_metric_points("pg_1", "met_1", &MetricPointsOptions::default())
    .await
    .unwrap();
  assert_eq!((series.step_seconds, series.points[0].value), (300, 1.5));

  fake.answer(201, answer(&vectors, "webhook_subscriber").1);
  let subscriber = client
    .create_subscriber(
      "pg_1",
      Channel::Webhook,
      "https://hooks.example.com/a1b2",
      &CreateSubscriberOptions::default(),
    )
    .await
    .unwrap();
  let secret = subscriber.secret.clone().unwrap();
  assert!(secret.starts_with("whsec_"));
  assert!(!format!("{subscriber:?}").contains(&secret[6..]));

  fake.answer(200, answer(&vectors, "subscriber").1);
  let repeated = client
    .create_subscriber(
      "pg_1",
      Channel::Email,
      "reader@example.com",
      &CreateSubscriberOptions::default(),
    )
    .await
    .unwrap();
  assert_eq!(repeated.secret, None);

  fake.answer(200, answer(&vectors, "domain").1);
  let domain = client.check_domain("pg_1", "dom_1").await.unwrap();
  assert_eq!(domain.problem, Some(DomainProblem::Proxied));
  assert_eq!(domain.cname_target, "acme.pages.test");
  assert_eq!(domain.current_target.as_deref(), Some("old.pages.test"));

  for (sent, known) in [
    ("certificate", DomainProblem::Certificate),
    ("provider", DomainProblem::Provider),
  ] {
    let mut domain = vectors["objects"]["domain"].clone();
    domain["problem"] = json!(sent);
    fake.answer(200, domain);
    let domain = client.check_domain("pg_1", "dom_1").await.unwrap();
    assert_eq!(domain.problem, Some(known));
  }

  fake.answer(200, answer(&vectors, "list:audit_event").1);
  let events = client.list_audit_events("pg_1", &list).await.unwrap();
  assert_eq!(
    events.data[0].details,
    vectors["objects"]["audit_event"]["details"]
  );
}

#[tokio::test]
async fn values_added_later_are_kept() {
  let vectors = vectors();
  let fake = fake().await;
  let mut page = vectors["objects"]["page"].clone();
  page["status"] = json!("on_fire");
  page["added_later"] = json!(1);
  fake.answer(200, page);
  let page = client(&fake).get_page("pg_1").await.unwrap();
  assert_eq!(page.status, ComponentStatus::Other("on_fire".into()));
}

#[tokio::test]
async fn refusals_carry_the_code_and_the_quota() {
  let fake = fake().await;
  fake.answer(
    429,
    r#"{"error":{"code":"LimitExceeded","message":"too many","quota":{"service":"status-pages","code":"pages","value":1}}}"#,
  );
  let error = client(&fake)
    .create_page("Acme", "acme", &CreatePageOptions::default())
    .await
    .unwrap_err();
  match error {
    StatusPagesError::Service {
      status,
      code,
      details,
      ..
    } => {
      assert_eq!((status, code.as_str()), (429, "LimitExceeded"));
      assert_eq!(details["quota"]["value"], 1);
    }
    other => panic!("{other:?}"),
  }
}

#[tokio::test]
async fn without_an_address_no_request_is_made() {
  // No test of this binary sets the endpoint variables.
  if std::env::var_os("VIGRISE_ENDPOINT_URL").is_some()
    || std::env::var_os("VIGRISE_ENDPOINT_URL_STATUS_PAGES").is_some()
  {
    return;
  }
  let client = StatusPagesClient::new(Arc::new(Credentials::new("VGAKTEST", "secret")));
  let error = client.get_page("pg_1").await.unwrap_err();
  assert!(
    matches!(error, StatusPagesError::MissingEndpoint),
    "{error:?}"
  );
}

#[test]
fn monitor_headers_are_not_shown_in_debug_output() {
  let options = CreateMonitorOptions {
    headers: Some(MonitorHeaders::from([("authorization", "Bearer t0ken")])),
    ..Default::default()
  };
  let shown = format!("{options:?}");
  assert!(
    shown.contains("authorization") && !shown.contains("t0ken"),
    "{shown}"
  );
}

#[tokio::test]
async fn an_id_that_would_change_the_route_is_refused_before_sending() {
  let fake = fake().await;
  let client = client(&fake);
  for id in ["", ".", ".."] {
    for error in [
      client.get_page(id).await.unwrap_err(),
      client.delete_component("pg_1", id).await.unwrap_err(),
      client.start_maintenance("pg_1", id).await.unwrap_err(),
    ] {
      assert!(
        matches!(error, StatusPagesError::InvalidId),
        "{id:?}: {error:?}"
      );
    }
  }
  assert!(fake.shared.seen.lock().unwrap().is_empty());
}
