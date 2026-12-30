import { camelize } from "../../common/case.js";
import { environmentCredentials } from "../../common/credentials.js";
import { resolveEndpoint } from "../../common/endpoint.js";
import type { Page } from "../../common/pagination.js";
import { changesRoute, defined, segment, target, type Query } from "../../common/rest.js";
import { SignedHttp } from "../../common/signed.js";
import type { Credentials, CredentialsProvider } from "../../auth/types.js";
import type * as dto from "./dto.js";
import {
  errorFromResponse,
  SiteProtectionError,
  SiteProtectionSigningError,
  SiteProtectionTransportError,
} from "./error.js";

export interface SiteProtectionClientOptions {
  /** Base URL of the service; `VIGRISE_ENDPOINT_URL_SITE_PROTECTION`, `VIGRISE_ENDPOINT_URL` or `https://site-protection-api.vigrise.com` when omitted. */
  endpoint?: string;
  /** Fixed credentials or a provider called before each request. Omitted, Node reads VIGRISE_ACCESS_KEY_ID and VIGRISE_SECRET_ACCESS_KEY; other runtimes need them passed. */
  credentials?: Credentials | CredentialsProvider;
}

interface Call {
  method?: string;
  path: string;
  query?: Query;
  json?: unknown;
  idempotencyKey?: string;
}

const sitePath = (siteId: string, rest = "") => `/v1/sites/${segment(siteId)}${rest}`;

const captchaFields = (options: dto.UpdateCaptchaOptions) =>
  defined({
    mode: options.mode,
    types: options.types,
    strictness: options.strictness,
    at_high_risk: options.atHighRisk,
  });

const unreadable = () => new SiteProtectionTransportError("the answer is not the expected object");

const REDACT = Symbol.for("nodejs.util.inspect.custom");

/** Keeps the one-time secret of an answer out of what `console.log` and `JSON.stringify` show. */
function hideSecret(answer: dto.SiteWithSecret): dto.SiteWithSecret {
  if (answer.secret === undefined) return answer;
  const redacted = () => ({ site: answer.site, secret: "<redacted>" });
  return Object.defineProperties(answer, { [REDACT]: { value: redacted }, toJSON: { value: redacted } });
}

/** A client for the sites of a project. Every call is VGR4-signed for the `site-protection` service. */
export class SiteProtectionClient {
  private readonly http: SignedHttp;

  constructor(options: SiteProtectionClientOptions = {}) {
    this.http = new SignedHttp({
      service: "site-protection",
      endpoint: resolveEndpoint("site-protection", options.endpoint),
      credentials: options.credentials,
      defaultCredentials: environmentCredentials,
      failures: {
        signing: (message, cause) => new SiteProtectionSigningError(message, { cause }),
        transport: (message, cause) => new SiteProtectionTransportError(message, { cause }),
        response: errorFromResponse,
      },
    });
  }

  private async send(call: Call): Promise<Response> {
    if (changesRoute(call.path)) throw new SiteProtectionError("an id is empty, `.` or `..`");
    const headers: Record<string, string> = {};
    let body: string | undefined;
    if (call.json !== undefined) {
      headers["content-type"] = "application/json";
      body = JSON.stringify(call.json);
    }
    if (call.idempotencyKey !== undefined) headers["idempotency-key"] = call.idempotencyKey;
    return this.http.send({ method: call.method ?? "GET", target: target(call.path, call.query), headers, body });
  }

  /** The parsed answer, which has to hold the object `field`. The parser's message stays out: it quotes the body. */
  private async raw(call: Call, field: string): Promise<any> {
    const response = await this.send(call);
    let answer: any;
    try {
      answer = await response.json();
    } catch {
      throw unreadable();
    }
    if (!answer?.[field] || (field === "site" && typeof answer.site !== "object")) throw unreadable();
    return answer;
  }

  private async site(call: Call): Promise<dto.Site> {
    return camelize(await this.raw(call, "id"));
  }

  private async withSecret(call: Call): Promise<dto.SiteWithSecret> {
    return hideSecret(camelize(await this.raw(call, "site")));
  }

  /** One page of a list, each item read by `item`. */
  private async list<T>(path: string, options: dto.ListOptions, item: (entry: any) => T): Promise<Page<T>> {
    const answer = await this.raw({ path, query: { cursor: options.cursor, limit: options.limit } }, "items");
    return { data: answer.items.map(item), nextCursor: answer.next_cursor ?? undefined };
  }

  /** One page of the sites of the project. */
  listSites(options: dto.ListOptions = {}): Promise<Page<dto.Site>> {
    return this.list("/v1/sites", options, camelize);
  }

  /** Creates a site. The answer holds its secret, which is shown this once. */
  createSite(name: string, hostnames: string[], options: dto.CreateSiteOptions = {}): Promise<dto.SiteWithSecret> {
    const json = defined({
      name,
      hostnames,
      development: options.development,
      captcha: options.captcha && captchaFields(options.captcha),
    });
    return this.withSecret({ method: "POST", path: "/v1/sites", json, idempotencyKey: options.idempotencyKey });
  }

  getSite(siteId: string): Promise<dto.Site> {
    return this.site({ path: sitePath(siteId) });
  }

  /** Changes the name, hostnames or development setting of a site. */
  updateSite(siteId: string, options: dto.UpdateSiteOptions): Promise<dto.Site> {
    const { name, hostnames, development } = options;
    return this.site({ method: "PATCH", path: sitePath(siteId), json: defined({ name, hostnames, development }) });
  }

  updateCaptcha(siteId: string, options: dto.UpdateCaptchaOptions): Promise<dto.Site> {
    return this.site({ method: "PATCH", path: sitePath(siteId, "/captcha"), json: captchaFields(options) });
  }

  /** Deletes a site; its widget and secrets stop within a minute. */
  async deleteSite(siteId: string): Promise<void> {
    await this.send({ method: "DELETE", path: sitePath(siteId) });
  }

  /** Gives a site a new secret, shown this once, beside the previous one. */
  rotateSecret(siteId: string, options: dto.RotateSecretOptions = {}): Promise<dto.SiteWithSecret> {
    const json = defined({ previous_expires_in: options.previousExpiresIn });
    return this.withSecret({ method: "POST", path: sitePath(siteId, "/secrets"), json });
  }

  /** Ends a secret at once. The last valid one stays. */
  async endSecret(siteId: string, secretId: string): Promise<void> {
    await this.send({ method: "DELETE", path: sitePath(siteId, `/secrets/${segment(secretId)}`) });
  }

  /** What happened on a site, day by day. */
  async statistics(siteId: string, options: dto.StatisticsOptions = {}): Promise<dto.Statistics> {
    const query = { from: options.from, to: options.to };
    const answer = await this.raw({ path: sitePath(siteId, "/statistics"), query }, "days");
    // The keys of `refused` are error codes and stay as they are.
    const days = answer.days.map((day: any) => ({ ...camelize(day), refused: day.refused }));
    return { from: answer.from, to: answer.to, days };
  }

  /** One page of the recorded changes of a site, newest first. */
  auditEvents(siteId: string, options: dto.ListOptions = {}): Promise<Page<dto.AuditEvent>> {
    // `details` names fields as the service spells them.
    const event = (entry: any): dto.AuditEvent => ({ ...camelize(entry), details: entry.details });
    return this.list(sitePath(siteId, "/audit-events"), options, event);
  }

  /** How much of the limits of the project is used. */
  async usage(): Promise<dto.Usage> {
    return camelize(await this.raw({ path: "/v1/usage" }, "sites"));
  }
}
