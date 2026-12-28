import { camelize } from "../../common/case.js";
import { environmentCredentials } from "../../common/credentials.js";
import { configuredEndpoint } from "../../common/endpoint.js";
import { SignedHttp } from "../../common/signed.js";
import type { Page } from "../../common/pagination.js";
import type { Credentials, CredentialsProvider } from "../../auth/types.js";
import { errorFromResponse, StatusPagesError, StatusPagesSigningError, StatusPagesTransportError } from "./error.js";
import type * as dto from "./dto.js";
import type { Channel, ComponentStatus, MetricSource } from "./enums.js";

export interface StatusPagesClientOptions {
  /** Base URL of the service; `VIGRISE_ENDPOINT_URL_STATUS_PAGES` or `VIGRISE_ENDPOINT_URL` when omitted. There is no default host. */
  endpoint?: string;
  /** Fixed credentials or a provider called before each request. Omitted, Node reads VIGRISE_ACCESS_KEY_ID and VIGRISE_SECRET_ACCESS_KEY; other runtimes need them passed. */
  credentials?: Credentials | CredentialsProvider;
}

type Query = Record<string, string | number | undefined>;

interface Call {
  method?: string;
  path: string;
  query?: Query;
  json?: unknown;
  body?: Uint8Array;
  contentType?: string;
  idempotencyKey?: string;
}

function target(path: string, query: Query | undefined): string {
  const pairs = Object.entries(query ?? {})
    .filter(([, value]) => value !== undefined)
    .map(([name, value]) => `${name}=${encodeURIComponent(String(value))}`);
  return pairs.length ? `${path}?${pairs.join("&")}` : path;
}

const segment = (value: string) => encodeURIComponent(value);

/** The path of a page, or of what lies under it. */
const pagePath = (pageId: string, rest = "") => `/v1/pages/${segment(pageId)}${rest}`;

/** Drops the keys that were left out; `null` stays and clears the field. */
function defined(fields: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(fields).filter(([, value]) => value !== undefined));
}

const time = (value: Date | undefined) => value?.toISOString().replace(".000Z", "Z");

const pageFields = (options: dto.UpdatePageOptions) => ({
  description: options.description,
  language: options.language,
  time_zone: options.timeZone,
  visibility: options.visibility,
  support_url: options.supportUrl,
  auto_incidents: options.autoIncidents,
});

const providerLink = (link: dto.ProviderLink | null | undefined) =>
  link && { provider_id: link.providerId, component_id: link.componentId };

const componentFields = (options: dto.UpdateComponentOptions) => ({
  description: options.description,
  group_id: options.groupId,
  show_uptime: options.showUptime,
  provider: options.provider === null ? null : providerLink(options.provider),
});

const incidentTemplateFields = (template: dto.UpdateIncidentTemplateOptions) => ({
  name: template.name,
  title: template.title,
  impact: template.impact,
  state: template.state,
  body: template.body,
  component_ids: template.componentIds,
});

const maintenanceFields = (options: dto.UpdateMaintenanceOptions) => ({
  title: options.title,
  starts_at: time(options.startsAt),
  ends_at: time(options.endsAt),
  component_ids: options.componentIds,
});

const monitorFields = (options: dto.UpdateMonitorOptions) => ({
  name: options.name,
  component_id: options.componentId,
  url: options.url,
  method: options.method,
  expected_status: options.expectedStatus,
  body_contains: options.bodyContains,
  headers: options.headers,
  interval_seconds: options.intervalSeconds,
  timeout_ms: options.timeoutMs,
  degraded_above_ms: options.degradedAboveMs,
  enabled: options.enabled,
});

const metricFields = (options: dto.UpdateMetricOptions) => ({
  name: options.name,
  unit: options.unit,
  visible: options.visible,
  position: options.position,
});

/** Turns the `at` of a check result or a metric point into a date. */
const timed = <T>(entry: { at: string | Date }): T => ({ ...entry, at: new Date(entry.at) }) as T;

const REDACT = Symbol.for("nodejs.util.inspect.custom");

/** Keeps the one-time secret of an answer out of what Node's `console.log` and `util.inspect` show. */
function hideSecret<T extends { secret?: string }>(answer: T): T {
  if (answer.secret === undefined) return answer;
  return Object.defineProperty(answer, REDACT, { value: () => ({ ...answer, secret: "<redacted>" }) });
}

/** A client for ViGrise Status Pages. Every call is VGR4-signed for the `status-pages` service. */
export class StatusPagesClient {
  private readonly http: SignedHttp;

  constructor(options: StatusPagesClientOptions = {}) {
    const endpoint = configuredEndpoint("status-pages", options.endpoint);
    if (!endpoint) throw new StatusPagesError("no endpoint: pass `endpoint`, or set VIGRISE_ENDPOINT_URL_STATUS_PAGES");
    this.http = new SignedHttp({
      service: "status-pages",
      endpoint,
      credentials: options.credentials,
      defaultCredentials: environmentCredentials,
      failures: {
        signing: (message, cause) => new StatusPagesSigningError(message, { cause }),
        transport: (message, cause) => new StatusPagesTransportError(message, { cause }),
        response: errorFromResponse,
      },
    });
  }

  private async send(call: Call): Promise<Response> {
    // A URL drops or folds these segments, so the request would reach another route.
    if (
      call.path
        .split("/")
        .slice(1)
        .some((part) => part === "" || part === "." || part === "..")
    )
      throw new StatusPagesError("an id is empty, `.` or `..`");
    const headers: Record<string, string> = {};
    let body: string | Uint8Array | undefined;
    if (call.json !== undefined) {
      headers["content-type"] = "application/json";
      body = JSON.stringify(call.json);
    } else if (call.body !== undefined) {
      headers["content-type"] = call.contentType ?? "application/octet-stream";
      body = call.body;
    }
    if (call.idempotencyKey !== undefined) headers["idempotency-key"] = call.idempotencyKey;
    return this.http.send({ method: call.method ?? "GET", target: target(call.path, call.query), headers, body });
  }

  /** The parsed answer with the keys of the service. */
  private async raw(call: Call): Promise<any> {
    const response = await this.send(call);
    try {
      return await response.json();
    } catch (error) {
      throw new StatusPagesTransportError(`the answer is not JSON: ${(error as Error).message}`, { cause: error });
    }
  }

  private async json<T>(call: Call): Promise<T> {
    return camelize(await this.raw(call));
  }

  private async nothing(call: Call): Promise<void> {
    await this.send(call);
  }

  /** One page of a list, each item read by `item`. */
  private async list<T>(
    path: string,
    options: dto.ListOptions,
    filters: Query = {},
    item: (entry: any) => T = camelize,
  ): Promise<Page<T>> {
    const answer = await this.raw({ path, query: { cursor: options.cursor, limit: options.limit, ...filters } });
    return { data: answer.items.map(item), nextCursor: answer.next_cursor ?? undefined };
  }

  private create<T>(path: string, fields: Record<string, unknown>, options: dto.CreateOptions): Promise<T> {
    return this.json({ method: "POST", path, json: defined(fields), idempotencyKey: options.idempotencyKey });
  }

  private patch<T>(path: string, fields: Record<string, unknown>): Promise<T> {
    return this.json({ method: "PATCH", path, json: defined(fields) });
  }

  /** One page of the project's status pages. */
  listPages(options: dto.ListOptions = {}): Promise<Page<dto.StatusPage>> {
    return this.list("/v1/pages", options);
  }

  /** Creates a status page in the draft state. */
  createPage(name: string, slug: string, options: dto.CreatePageOptions = {}): Promise<dto.StatusPage> {
    return this.create("/v1/pages", { name, slug, ...pageFields(options) }, options);
  }

  getPage(pageId: string): Promise<dto.StatusPage> {
    return this.json({ path: pagePath(pageId) });
  }

  updatePage(pageId: string, options: dto.UpdatePageOptions): Promise<dto.StatusPage> {
    return this.patch(pagePath(pageId), { name: options.name, slug: options.slug, ...pageFields(options) });
  }

  deletePage(pageId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId) });
  }

  /** Makes a status page reachable by visitors. */
  publishPage(pageId: string): Promise<dto.StatusPage> {
    return this.json({ method: "POST", path: pagePath(pageId, "/publish") });
  }

  /** Returns a status page to the draft state. */
  unpublishPage(pageId: string): Promise<dto.StatusPage> {
    return this.json({ method: "POST", path: pagePath(pageId, "/unpublish") });
  }

  /** Sets the logo: a PNG, JPEG or WebP image of at most 1 MB. */
  setPageLogo(pageId: string, image: Uint8Array, contentType: string): Promise<dto.StatusPage> {
    return this.json({ method: "PUT", path: pagePath(pageId, "/logo"), body: image, contentType });
  }

  deletePageLogo(pageId: string): Promise<dto.StatusPage> {
    return this.json({ method: "DELETE", path: pagePath(pageId, "/logo") });
  }

  listComponentGroups(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.ComponentGroup>> {
    return this.list(pagePath(pageId, "/component-groups"), options);
  }

  createComponentGroup(pageId: string, name: string, options: dto.CreateOptions = {}): Promise<dto.ComponentGroup> {
    return this.create(pagePath(pageId, "/component-groups"), { name }, options);
  }

  updateComponentGroup(
    pageId: string,
    groupId: string,
    options: dto.UpdateComponentGroupOptions,
  ): Promise<dto.ComponentGroup> {
    return this.patch(pagePath(pageId, `/component-groups/${segment(groupId)}`), { name: options.name });
  }

  deleteComponentGroup(pageId: string, groupId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/component-groups/${segment(groupId)}`) });
  }

  listComponents(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Component>> {
    return this.list(pagePath(pageId, "/components"), options);
  }

  createComponent(pageId: string, name: string, options: dto.CreateComponentOptions = {}): Promise<dto.Component> {
    return this.create(pagePath(pageId, "/components"), { name, ...componentFields(options) }, options);
  }

  getComponent(pageId: string, componentId: string): Promise<dto.Component> {
    return this.json({ path: pagePath(pageId, `/components/${segment(componentId)}`) });
  }

  updateComponent(pageId: string, componentId: string, options: dto.UpdateComponentOptions): Promise<dto.Component> {
    return this.patch(pagePath(pageId, `/components/${segment(componentId)}`), {
      name: options.name,
      ...componentFields(options),
    });
  }

  deleteComponent(pageId: string, componentId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/components/${segment(componentId)}`) });
  }

  /** Sets the status of a component by hand; `null` returns it to automatic. */
  setComponentStatus(pageId: string, componentId: string, status: ComponentStatus | null): Promise<dto.Component> {
    return this.json({
      method: "PUT",
      path: pagePath(pageId, `/components/${segment(componentId)}/status`),
      json: { status },
    });
  }

  /** Sets the order of groups and components. */
  orderComponents(pageId: string, order: dto.ComponentOrder): Promise<void> {
    const components = order.components.map(({ id, groupId }) => ({ id, group_id: groupId }));
    return this.nothing({
      method: "PUT",
      path: pagePath(pageId, "/components/order"),
      json: { groups: order.groups, components },
    });
  }

  listIncidents(pageId: string, options: dto.ListIncidentsOptions = {}): Promise<Page<dto.Incident>> {
    return this.list(pagePath(pageId, "/incidents"), options, { state: options.state });
  }

  /** Opens an incident. Its components take the statuses given. */
  createIncident(
    pageId: string,
    incident: dto.NewIncident,
    options: dto.CreateIncidentOptions = {},
  ): Promise<dto.Incident> {
    const fields = {
      title: incident.title,
      impact: incident.impact,
      state: incident.state,
      body: incident.body,
      components: incident.components,
      notify: options.notify,
      started_at: time(options.startedAt),
    };
    return this.create(pagePath(pageId, "/incidents"), fields, options);
  }

  getIncident(pageId: string, incidentId: string): Promise<dto.Incident> {
    return this.json({ path: pagePath(pageId, `/incidents/${segment(incidentId)}`) });
  }

  updateIncident(pageId: string, incidentId: string, options: dto.UpdateIncidentOptions): Promise<dto.Incident> {
    return this.patch(pagePath(pageId, `/incidents/${segment(incidentId)}`), {
      title: options.title,
      impact: options.impact,
    });
  }

  deleteIncident(pageId: string, incidentId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/incidents/${segment(incidentId)}`) });
  }

  /** Adds a message to an incident and moves it to the message's state. */
  createIncidentUpdate(
    pageId: string,
    incidentId: string,
    update: dto.NewIncidentUpdate,
    options: dto.CreateIncidentUpdateOptions = {},
  ): Promise<dto.Incident> {
    const fields = {
      state: update.state,
      body: update.body,
      notify: options.notify,
      components: options.components,
    };
    return this.create(pagePath(pageId, `/incidents/${segment(incidentId)}/updates`), fields, options);
  }

  /** Corrects the text of a message; the earlier text is kept. */
  editIncidentUpdate(pageId: string, incidentId: string, updateId: string, body: string): Promise<dto.Incident> {
    const path = pagePath(pageId, `/incidents/${segment(incidentId)}/updates/${segment(updateId)}`);
    return this.patch(path, { body });
  }

  listIncidentTemplates(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.IncidentTemplate>> {
    return this.list(pagePath(pageId, "/incident-templates"), options);
  }

  createIncidentTemplate(
    pageId: string,
    template: dto.NewIncidentTemplate,
    options: dto.CreateOptions = {},
  ): Promise<dto.IncidentTemplate> {
    return this.create(pagePath(pageId, "/incident-templates"), incidentTemplateFields(template), options);
  }

  updateIncidentTemplate(
    pageId: string,
    templateId: string,
    options: dto.UpdateIncidentTemplateOptions,
  ): Promise<dto.IncidentTemplate> {
    const path = pagePath(pageId, `/incident-templates/${segment(templateId)}`);
    return this.patch(path, incidentTemplateFields(options));
  }

  deleteIncidentTemplate(pageId: string, templateId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/incident-templates/${segment(templateId)}`) });
  }

  listMaintenances(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Maintenance>> {
    return this.list(pagePath(pageId, "/maintenances"), options);
  }

  /** Schedules a maintenance. */
  createMaintenance(
    pageId: string,
    maintenance: dto.NewMaintenance,
    options: dto.CreateMaintenanceOptions = {},
  ): Promise<dto.Maintenance> {
    const fields = { ...maintenanceFields(maintenance), body: maintenance.body, notify: options.notify };
    return this.create(pagePath(pageId, "/maintenances"), fields, options);
  }

  getMaintenance(pageId: string, maintenanceId: string): Promise<dto.Maintenance> {
    return this.json({ path: pagePath(pageId, `/maintenances/${segment(maintenanceId)}`) });
  }

  updateMaintenance(
    pageId: string,
    maintenanceId: string,
    options: dto.UpdateMaintenanceOptions,
  ): Promise<dto.Maintenance> {
    return this.patch(pagePath(pageId, `/maintenances/${segment(maintenanceId)}`), maintenanceFields(options));
  }

  deleteMaintenance(pageId: string, maintenanceId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/maintenances/${segment(maintenanceId)}`) });
  }

  createMaintenanceUpdate(
    pageId: string,
    maintenanceId: string,
    body: string,
    options: dto.CreateMaintenanceUpdateOptions = {},
  ): Promise<dto.Maintenance> {
    const path = pagePath(pageId, `/maintenances/${segment(maintenanceId)}/updates`);
    return this.create(path, { body, notify: options.notify }, options);
  }

  private maintenanceAction(pageId: string, maintenanceId: string, action: string): Promise<dto.Maintenance> {
    return this.json({
      method: "POST",
      path: pagePath(pageId, `/maintenances/${segment(maintenanceId)}/${action}`),
    });
  }

  /** Starts a scheduled maintenance now. */
  startMaintenance(pageId: string, maintenanceId: string): Promise<dto.Maintenance> {
    return this.maintenanceAction(pageId, maintenanceId, "start");
  }

  /** Ends a running maintenance now. */
  completeMaintenance(pageId: string, maintenanceId: string): Promise<dto.Maintenance> {
    return this.maintenanceAction(pageId, maintenanceId, "complete");
  }

  /** Calls a maintenance off. */
  cancelMaintenance(pageId: string, maintenanceId: string): Promise<dto.Maintenance> {
    return this.maintenanceAction(pageId, maintenanceId, "cancel");
  }

  listMonitors(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Monitor>> {
    return this.list(pagePath(pageId, "/monitors"), options);
  }

  createMonitor(pageId: string, monitor: dto.NewMonitor, options: dto.CreateMonitorOptions = {}): Promise<dto.Monitor> {
    const { name, componentId, url } = monitor;
    return this.create(pagePath(pageId, "/monitors"), monitorFields({ ...options, name, componentId, url }), options);
  }

  getMonitor(pageId: string, monitorId: string): Promise<dto.Monitor> {
    return this.json({ path: pagePath(pageId, `/monitors/${segment(monitorId)}`) });
  }

  updateMonitor(pageId: string, monitorId: string, options: dto.UpdateMonitorOptions): Promise<dto.Monitor> {
    return this.patch(pagePath(pageId, `/monitors/${segment(monitorId)}`), monitorFields(options));
  }

  deleteMonitor(pageId: string, monitorId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/monitors/${segment(monitorId)}`) });
  }

  /** The check results of a monitor, newest first. */
  listCheckResults(pageId: string, monitorId: string, options: dto.ListOptions = {}): Promise<Page<dto.CheckResult>> {
    const path = pagePath(pageId, `/monitors/${segment(monitorId)}/results`);
    return this.list(path, options, {}, (entry) => timed<dto.CheckResult>(camelize(entry)));
  }

  listMetrics(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Metric>> {
    return this.list(pagePath(pageId, "/metrics"), options);
  }

  /** Creates a metric: a `custom` one takes points from the project. */
  createMetric(
    pageId: string,
    name: string,
    source: MetricSource,
    options: dto.CreateMetricOptions = {},
  ): Promise<dto.Metric> {
    const fields = { name, source, monitor_id: options.monitorId, unit: options.unit, visible: options.visible };
    return this.create(pagePath(pageId, "/metrics"), fields, options);
  }

  updateMetric(pageId: string, metricId: string, options: dto.UpdateMetricOptions): Promise<dto.Metric> {
    return this.patch(pagePath(pageId, `/metrics/${segment(metricId)}`), metricFields(options));
  }

  deleteMetric(pageId: string, metricId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/metrics/${segment(metricId)}`) });
  }

  /** Sends points: at most 1000, none older than 24 hours. */
  putMetricPoints(pageId: string, metricId: string, points: dto.MetricPoint[]): Promise<void> {
    return this.nothing({
      method: "POST",
      path: pagePath(pageId, `/metrics/${segment(metricId)}/points`),
      json: { points: points.map(({ at, value }) => ({ at: time(at), value })) },
    });
  }

  /** The points of a metric, averaged per step. */
  async getMetricPoints(
    pageId: string,
    metricId: string,
    options: dto.MetricPointsOptions = {},
  ): Promise<dto.MetricSeries> {
    const answer = await this.raw({
      path: pagePath(pageId, `/metrics/${segment(metricId)}/points`),
      query: { from: time(options.from), to: time(options.to), step: options.stepSeconds },
    });
    const points = answer.points.map((point: { at: string }) => timed<dto.MetricPoint>(point));
    return { stepSeconds: answer.step, points };
  }

  listSubscribers(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Subscriber>> {
    return this.list(pagePath(pageId, "/subscribers"), options);
  }

  /** Adds a subscriber, who must confirm before messages go out. A new webhook subscriber comes with its `secret`. */
  async createSubscriber(
    pageId: string,
    channel: Channel,
    address: string,
    options: dto.CreateSubscriberOptions = {},
  ): Promise<dto.Subscriber> {
    const fields = { channel, address, component_ids: options.componentIds };
    return hideSecret(await this.create<dto.Subscriber>(pagePath(pageId, "/subscribers"), fields, options));
  }

  deleteSubscriber(pageId: string, subscriberId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/subscribers/${segment(subscriberId)}`) });
  }

  /** Replaces the secret of a webhook subscriber. It is shown this once. */
  async rotateSubscriberSecret(pageId: string, subscriberId: string): Promise<dto.WebhookSecret> {
    const path = pagePath(pageId, `/subscribers/${segment(subscriberId)}/rotate-secret`);
    return hideSecret(await this.json<dto.WebhookSecret>({ method: "POST", path }));
  }

  listDomains(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Domain>> {
    return this.list(pagePath(pageId, "/domains"), options);
  }

  createDomain(pageId: string, host: string, options: dto.CreateOptions = {}): Promise<dto.Domain> {
    return this.create(pagePath(pageId, "/domains"), { host }, options);
  }

  deleteDomain(pageId: string, domainId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/domains/${segment(domainId)}`) });
  }

  /** Checks the DNS records of a domain now. */
  checkDomain(pageId: string, domainId: string): Promise<dto.Domain> {
    return this.json({ method: "POST", path: pagePath(pageId, `/domains/${segment(domainId)}/check`) });
  }

  listAudienceGroups(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.AudienceGroup>> {
    return this.list(pagePath(pageId, "/audience-groups"), options);
  }

  createAudienceGroup(
    pageId: string,
    name: string,
    options: dto.CreateAudienceGroupOptions = {},
  ): Promise<dto.AudienceGroup> {
    return this.create(pagePath(pageId, "/audience-groups"), { name, component_ids: options.componentIds }, options);
  }

  updateAudienceGroup(
    pageId: string,
    groupId: string,
    options: dto.UpdateAudienceGroupOptions,
  ): Promise<dto.AudienceGroup> {
    return this.patch(pagePath(pageId, `/audience-groups/${segment(groupId)}`), {
      name: options.name,
      component_ids: options.componentIds,
    });
  }

  deleteAudienceGroup(pageId: string, groupId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/audience-groups/${segment(groupId)}`) });
  }

  listVisitors(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.Visitor>> {
    return this.list(pagePath(pageId, "/visitors"), options);
  }

  /** Lets an address or a domain open a private page. */
  createVisitor(
    pageId: string,
    address: dto.VisitorAddress,
    options: dto.CreateVisitorOptions = {},
  ): Promise<dto.Visitor> {
    const who = "email" in address ? { email: address.email } : { email_domain: address.emailDomain };
    return this.create(
      pagePath(pageId, "/visitors"),
      { ...who, audience_group_ids: options.audienceGroupIds },
      options,
    );
  }

  updateVisitor(pageId: string, visitorId: string, options: dto.UpdateVisitorOptions): Promise<dto.Visitor> {
    return this.patch(pagePath(pageId, `/visitors/${segment(visitorId)}`), {
      audience_group_ids: options.audienceGroupIds,
    });
  }

  /** Removes a visitor and ends their sessions. */
  deleteVisitor(pageId: string, visitorId: string): Promise<void> {
    return this.nothing({ method: "DELETE", path: pagePath(pageId, `/visitors/${segment(visitorId)}`) });
  }

  /** The providers a component can follow. */
  async listProviders(): Promise<dto.Provider[]> {
    return (await this.json<{ items: dto.Provider[] }>({ path: "/v1/providers" })).items;
  }

  /** The recorded changes of a page. */
  listAuditEvents(pageId: string, options: dto.ListOptions = {}): Promise<Page<dto.AuditEvent>> {
    return this.list(pagePath(pageId, "/audit-events"), options, {}, (entry) => ({
      ...camelize(entry),
      details: entry.details,
    }));
  }

  /** How much of the counted limits is used. */
  getUsage(pageId: string): Promise<dto.Usage> {
    return this.json({ path: pagePath(pageId, "/usage") });
  }
}
