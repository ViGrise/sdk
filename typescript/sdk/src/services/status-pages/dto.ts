import type {
  Channel,
  CheckError,
  ComponentStatus,
  DomainProblem,
  DomainState,
  Impact,
  IncidentFilter,
  IncidentState,
  Language,
  MaintenanceState,
  MetricSource,
  MonitorMethod,
  PageState,
  PausedReason,
  StatusSource,
  SubscriberState,
  UpdateAuthor,
  Visibility,
} from "./enums.js";

/** What every stored object has. */
export interface Resource {
  id: string;
  createdAt: Date;
  updatedAt: Date;
}

/** Paging of a list. */
export interface ListOptions {
  /** The `nextCursor` of the previous page. */
  cursor?: string;
  /** Most items per page, 1 to 100. */
  limit?: number;
}

export interface CreateOptions {
  /** Makes the call safe to repeat: the service creates one resource per key. */
  idempotencyKey?: string;
}

export interface StatusPage extends Resource {
  name: string;
  /** First label of the page's host. */
  slug: string;
  /** Address visitors open. */
  url: string;
  description: string;
  language: Language;
  timeZone: string;
  state: PageState;
  visibility: Visibility;
  logoUrl?: string;
  supportUrl?: string;
  /** Whether monitors open incidents. */
  autoIncidents: boolean;
  /** Worst status of its components. */
  status: ComponentStatus;
  publishedAt?: Date;
  suspendedReason?: string;
}

export interface CreatePageOptions extends CreateOptions {
  description?: string;
  language?: Language;
  /** Such as `Europe/Paris`. */
  timeZone?: string;
  visibility?: Visibility;
  supportUrl?: string;
  autoIncidents?: boolean;
}

/** The fields to change; a field that is left out stays. */
export interface UpdatePageOptions {
  name?: string;
  slug?: string;
  description?: string;
  language?: Language;
  timeZone?: string;
  visibility?: Visibility;
  /** `null` removes it. */
  supportUrl?: string | null;
  autoIncidents?: boolean;
}

export interface ComponentGroup extends Resource {
  name: string;
  position: number;
}

export interface UpdateComponentGroupOptions {
  name?: string;
}

/** A component of a provider that a component follows. */
export interface ProviderLink {
  providerId: string;
  componentId: string;
}

export interface Component extends Resource {
  name: string;
  description: string;
  groupId?: string;
  /** Place in its group. */
  position: number;
  status: ComponentStatus;
  statusSource: StatusSource;
  provider?: ProviderLink;
  showUptime: boolean;
  /** Uptime of the last 90 days in percent. */
  uptime90d?: number;
}

export interface CreateComponentOptions extends CreateOptions {
  description?: string;
  groupId?: string;
  showUptime?: boolean;
  provider?: ProviderLink;
}

/** The fields to change; a field that is left out stays. */
export interface UpdateComponentOptions {
  name?: string;
  description?: string;
  /** `null` takes the component out of its group. */
  groupId?: string | null;
  showUptime?: boolean;
  /** `null` stops following a provider. */
  provider?: ProviderLink | null;
}

/** The order of groups and components of a page, first to last. */
export interface ComponentOrder {
  groups: string[];
  components: { id: string; groupId: string | null }[];
}

/** A component an incident affects and the status it gets. */
export interface AffectedComponent {
  id: string;
  status: ComponentStatus;
}

export interface IncidentUpdate extends Resource {
  state: IncidentState;
  body: string;
  /** When the text was corrected. */
  editedAt?: Date;
  author: UpdateAuthor;
}

export interface Incident extends Resource {
  title: string;
  impact: Impact;
  state: IncidentState;
  /** Whether a monitor opened it. */
  automatic: boolean;
  startedAt: Date;
  resolvedAt?: Date;
  components: AffectedComponent[];
  /** Newest first. A list holds the latest 3, each text cut after 2,000 characters; the incident read by itself holds all in full. */
  updates: IncidentUpdate[];
  /** How many updates it has. */
  updatesCount: number;
}

export interface NewIncident {
  title: string;
  impact: Impact;
  state: IncidentState;
  /** Text of the first message. */
  body: string;
  components?: AffectedComponent[];
}

export interface CreateIncidentOptions extends CreateOptions {
  /** Whether subscribers are told; they are when left out. */
  notify?: boolean;
  /** Now when left out. */
  startedAt?: Date;
}

export interface ListIncidentsOptions extends ListOptions {
  state?: IncidentFilter;
}

export interface UpdateIncidentOptions {
  title?: string;
  impact?: Impact;
}

export interface NewIncidentUpdate {
  /** State of the incident from now; `resolved` resolves it. */
  state: IncidentState;
  body: string;
}

export interface CreateIncidentUpdateOptions extends CreateOptions {
  /** Whether subscribers are told; they are when left out. */
  notify?: boolean;
  /** Changes the affected components. */
  components?: AffectedComponent[];
}

export interface IncidentTemplate extends Resource {
  name: string;
  title: string;
  impact: Impact;
  state: IncidentState;
  body: string;
  componentIds: string[];
}

export type NewIncidentTemplate = Omit<IncidentTemplate, keyof Resource | "componentIds"> & {
  componentIds?: string[];
};
export type UpdateIncidentTemplateOptions = Partial<NewIncidentTemplate>;

export interface MaintenanceUpdate extends Resource {
  body: string;
}

export interface Maintenance extends Resource {
  title: string;
  state: MaintenanceState;
  startsAt: Date;
  endsAt: Date;
  componentIds: string[];
  /** Newest first. A list holds the latest 3, each text cut after 2,000 characters; the maintenance read by itself holds all in full. */
  updates: MaintenanceUpdate[];
  /** How many updates it has. */
  updatesCount: number;
}

export interface NewMaintenance {
  title: string;
  startsAt: Date;
  endsAt: Date;
  componentIds?: string[];
  /** Text of the announcement. */
  body: string;
}

export interface CreateMaintenanceOptions extends CreateOptions {
  notify?: boolean;
}

export interface UpdateMaintenanceOptions {
  title?: string;
  startsAt?: Date;
  endsAt?: Date;
  componentIds?: string[];
}

export interface CreateMaintenanceUpdateOptions extends CreateOptions {
  /** Whether subscribers are told; they are when left out. */
  notify?: boolean;
}

export interface Monitor extends Resource {
  name: string;
  componentId: string;
  url: string;
  method: MonitorMethod;
  /** Such as `2xx` or `301`. */
  expectedStatus: string[];
  bodyContains?: string;
  /** Names of the request headers; the values are never returned. */
  headerNames: string[];
  /** The chosen time between checks. */
  intervalSeconds: number;
  /** The time between checks as they run; longer than the chosen one while the plan allows no shorter. */
  effectiveIntervalSeconds: number;
  timeoutMs: number;
  degradedAboveMs?: number;
  enabled: boolean;
  pausedReason?: PausedReason;
  status: ComponentStatus;
  lastCheckedAt?: Date;
}

export interface NewMonitor {
  name: string;
  componentId: string;
  url: string;
}

/** The service has a default for each field that is left out. */
export interface CreateMonitorOptions extends CreateOptions {
  method?: MonitorMethod;
  expectedStatus?: string[];
  bodyContains?: string;
  /** Headers of the request; their values are secrets. */
  headers?: Record<string, string>;
  /** 30, 60, 300, 600 or 1800. */
  intervalSeconds?: number;
  /** 1000 to 10000. */
  timeoutMs?: number;
  degradedAboveMs?: number;
  enabled?: boolean;
}

/** The fields to change; a field that is left out stays. */
export interface UpdateMonitorOptions {
  name?: string;
  componentId?: string;
  url?: string;
  method?: MonitorMethod;
  expectedStatus?: string[];
  /** `null` removes it. */
  bodyContains?: string | null;
  /** Replaces all headers; `{}` removes them. Needed again when the scheme, host or port of `url` changes. */
  headers?: Record<string, string>;
  intervalSeconds?: number;
  timeoutMs?: number;
  /** `null` removes it. */
  degradedAboveMs?: number | null;
  enabled?: boolean;
}

export interface CheckResult {
  at: Date;
  probe: string;
  ok: boolean;
  statusCode?: number;
  latencyMs?: number;
  error?: CheckError;
}

export interface Metric extends Resource {
  name: string;
  unit: string;
  source: MetricSource;
  monitorId?: string;
  visible: boolean;
  position: number;
}

export interface CreateMetricOptions extends CreateOptions {
  /** The monitor whose latency it takes, with the source `monitor`. */
  monitorId?: string;
  unit?: string;
  visible?: boolean;
}

export interface UpdateMetricOptions {
  name?: string;
  unit?: string;
  visible?: boolean;
  position?: number;
}

export interface MetricPoint {
  at: Date;
  value: number;
}

/** The points of a metric over a span. */
export interface MetricSeries {
  /** Length of one averaged step. */
  stepSeconds: number;
  /** Oldest first; `at` is the start of a step. */
  points: MetricPoint[];
}

/** The service has a default for each field that is left out. */
export interface MetricPointsOptions {
  from?: Date;
  to?: Date;
  /** Length of one averaged step. */
  stepSeconds?: number;
}

export interface Subscriber extends Resource {
  channel: Channel;
  /** The email address, or the host and last four characters of other addresses. */
  address: string;
  state: SubscriberState;
  /** Empty means all components. */
  componentIds: string[];
  confirmedAt?: Date;
  /**
   * The secret that signs its webhooks, in the answer that creates a webhook
   * subscriber and in no other; a repeated creation leaves it out. Node's
   * `console.log` and `util.inspect` do not show it; `JSON.stringify` and a
   * browser console do.
   */
  secret?: string;
}

export interface CreateSubscriberOptions extends CreateOptions {
  /** All components when left out. */
  componentIds?: string[];
}

export interface WebhookSecret {
  /** `whsec_` followed by base64. */
  secret: string;
}

export interface Domain extends Resource {
  /** A subdomain of the customer. */
  host: string;
  state: DomainState;
  /**
   * Target of the one CNAME record to set for the host: the address of the page.
   * The record must not be proxied, and needs the new target after the slug of
   * the page changes.
   */
  cnameTarget: string;
  /** What the record named at the last check. */
  currentTarget?: string;
  checkedAt?: Date;
  /** What the last check found wrong. */
  problem?: DomainProblem;
}

export interface AudienceGroup extends Resource {
  name: string;
  componentIds: string[];
}

export interface CreateAudienceGroupOptions extends CreateOptions {
  componentIds?: string[];
}

export interface UpdateAudienceGroupOptions {
  name?: string;
  componentIds?: string[];
}

/** One email address, or every address of a domain. */
export type VisitorAddress = { email: string } | { emailDomain: string };

export interface Visitor extends Resource {
  email?: string;
  emailDomain?: string;
  /** Empty means the whole page. */
  audienceGroupIds: string[];
  lastSeenAt?: Date;
}

export interface CreateVisitorOptions extends CreateOptions {
  audienceGroupIds?: string[];
}

export interface UpdateVisitorOptions {
  audienceGroupIds?: string[];
}

export interface Provider {
  id: string;
  name: string;
  components: { id: string; name: string }[];
}

export interface AuditEvent extends Omit<Resource, "updatedAt"> {
  action: string;
  targetId: string;
  actorVrn: string;
  /** The person behind a role session. */
  sourceIdentity?: string;
  /** What changed, with the keys as they were recorded. */
  details: unknown;
}

export interface UsageCount {
  used: number;
  /** Left out when there is no limit. */
  limit?: number;
}

export interface Usage {
  components: UsageCount;
  monitors: UsageCount;
  confirmedSubscribers: UsageCount;
}

/** The page a webhook message is about. */
export interface WebhookPage {
  id: string;
  name: string;
  url: string;
}

export interface WebhookIncident {
  id: string;
  title: string;
  impact: Impact;
  state: IncidentState;
  startedAt: Date;
  resolvedAt?: Date;
  url: string;
  components: { id: string; name: string; status: ComponentStatus }[];
  /** Newest first. */
  updates: { id: string; state: IncidentState; body: string; createdAt: Date }[];
}

export interface WebhookMaintenance {
  id: string;
  title: string;
  state: MaintenanceState;
  startsAt: Date;
  endsAt: Date;
  url: string;
  components: { id: string; name: string }[];
  /** Newest first. */
  updates: { id: string; body: string; createdAt: Date }[];
}

export interface SubscriptionConfirmData {
  page: WebhookPage;
  /** Where the subscription is confirmed. */
  confirmUrl: string;
}

export interface IncidentEventData {
  page: WebhookPage;
  incident: WebhookIncident;
  /** Where the receiver leaves. */
  unsubscribeUrl: string;
}

export interface MaintenanceEventData {
  page: WebhookPage;
  maintenance: WebhookMaintenance;
  /** Where the receiver leaves. */
  unsubscribeUrl: string;
}

/** A verified webhook; `subject` tells which data `type` carries. */
export type WebhookEvent = {
  /** Id of the delivery, from the `webhook-id` header. */
  id: string;
  timestamp: Date;
} & (
  | { subject: "subscription"; type: "subscription.confirm"; data: SubscriptionConfirmData }
  | {
      subject: "incident";
      type: "incident.created" | "incident.updated" | "incident.resolved";
      data: IncidentEventData;
    }
  | {
      subject: "maintenance";
      type:
        | "maintenance.scheduled"
        | "maintenance.started"
        | "maintenance.updated"
        | "maintenance.completed"
        | "maintenance.cancelled";
      data: MaintenanceEventData;
    }
  /** A message this version of the SDK does not know; `data` is as the service sent it. */
  | { subject: "unknown"; type: string; data: unknown }
);
