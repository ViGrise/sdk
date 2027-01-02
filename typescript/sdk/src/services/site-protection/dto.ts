import type { CaptchaMode, CaptchaType, HighRiskAction, SiteState, Strictness } from "./enums.js";

/** Paging of a list. */
export interface ListOptions {
  /** The `nextCursor` of the previous page. */
  cursor?: string;
  /** Most items per page, 1 to 100. */
  limit?: number;
}

export interface CaptchaSettings {
  mode: CaptchaMode;
  /** Challenges in use; left out for the default of the service. */
  types?: CaptchaType[];
  strictness: Strictness;
  atHighRisk: HighRiskAction;
}

/** A valid secret of a site, without its value. */
export interface SiteSecret {
  id: string;
  /** The end of its value. */
  lastFour: string;
  createdAt: Date;
  /** Left out while it has no end. */
  expiresAt?: Date;
}

/** A site that shows the captcha. */
export interface Site {
  id: string;
  name: string;
  /** Public key of the widget. */
  siteKey: string;
  state: SiteState;
  /** Whether the hostnames are local ones alone, such as `localhost`. */
  development: boolean;
  /** Hosts that may show the widget; `*.` before a host covers its subdomains. */
  hostnames: string[];
  captcha: CaptchaSettings;
  secrets: SiteSecret[];
  createdAt: Date;
  updatedAt: Date;
}

/**
 * A site with a secret that is shown once. `console.log` and `util.inspect` redact it. Its JSON holds the
 * secret, so it goes to a secret store and into no log.
 */
export interface SiteWithSecret {
  site: Site;
  /** Left out when a create is repeated with its idempotency key. */
  secret?: string;
}

/** The captcha settings to change; a field that is left out stays. */
export interface UpdateCaptchaOptions {
  mode?: CaptchaMode;
  /** `null` returns to the default of the service. */
  types?: CaptchaType[] | null;
  strictness?: Strictness;
  atHighRisk?: HighRiskAction;
}

export interface CreateSiteOptions {
  /** Takes local hosts alone, such as `localhost`. */
  development?: boolean;
  captcha?: UpdateCaptchaOptions;
  /** Makes the call safe to repeat: the service creates one site per key. */
  idempotencyKey?: string;
}

export interface UpdateSiteOptions {
  name?: string;
  /** The hostnames, all of them. */
  hostnames?: string[];
  development?: boolean;
}

export interface RotateSecretOptions {
  /** Seconds the previous secret keeps working, 0 to 604800; a day by default. */
  previousExpiresIn?: number;
}

/** The days of statistics as `YYYY-MM-DD`, at most 92; the last 30 by default. */
export interface StatisticsOptions {
  from?: string;
  to?: string;
}

export interface TypeStatistics {
  type: CaptchaType;
  shown: number;
  solved: number;
  /** Wrong answers of a puzzle. */
  missed: number;
  /** Solutions that came unusually soon. */
  fast: number;
}

export interface StatisticsDay {
  day: string;
  types: TypeStatistics[];
  /** Accepted tokens. */
  verified: number;
  /** Refused verifications by error code. */
  refused: Record<string, number>;
  /** Visitors that got no challenge. */
  refusedChallenges: number;
}

export interface Statistics {
  from: string;
  to: string;
  days: StatisticsDay[];
}

export interface Usage {
  /** `limit` is left out when there is none. */
  sites: { used: number; limit?: number };
  verifications: { month: string; used: number; limit?: number };
}

export interface AuditEvent {
  id: string;
  action: string;
  /** The site or secret it changed. */
  targetId: string;
  /** Who did it, or `operator` for a change by the operator of the service. */
  actorVrn: string;
  /** The person behind a role session. */
  sourceIdentity?: string;
  details: {
    /** Names of the changed fields, as the service spells them. */
    fields: string[];
    /** Values of the fields that every reader may see. */
    values?: Record<string, unknown>;
  };
  createdAt: Date;
}
