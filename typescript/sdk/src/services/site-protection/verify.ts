import { withUserAgent } from "../../common/agent.js";
import { resolveEndpoint } from "../../common/endpoint.js";

const TIMEOUT_MS = 2000;

const RFC_3339 = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)$/i;

export interface VerifyCaptchaOptions {
  /** Secret of the site. */
  secret: string;
  /** The token the widget gave the visitor. */
  response: string;
  /** Address of the visitor. */
  remoteIp?: string;
  /** 1 to 128 printable ASCII characters that name this verification, so that a repeat of your own gets the same answer. */
  idempotencyKey?: string;
  /**
   * What the token has to be for: the `action` the widget was given, and the hosts it may come from
   * (internationalized ones in punycode). Another one refuses the token with `action-mismatch` or
   * `hostname-mismatch`.
   */
  expected?: { action?: string; hostname?: string | string[] };
  /** Address of the service; `VIGRISE_ENDPOINT_URL_SITE_PROTECTION`, `VIGRISE_ENDPOINT_URL` or `https://site-protection-api.vigrise.com` when omitted. */
  endpoint?: string;
  /** How long each of the two attempts may take; 2000 by default. */
  timeoutMs?: number;
  fetch?: typeof fetch;
}

/**
 * The answer about a token. `invalid-input-secret` and `missing-input-secret` are faults of your
 * configuration, which refuse every visitor: write them to your logs.
 */
export type CaptchaVerification =
  | {
      success: true;
      /** When the captcha was solved. */
      challengeTs: Date;
      /** The host of the page that showed it. */
      hostname: string;
      /** The `action` of the widget, empty without one. */
      action: string;
      /** The `cdata` of the widget, empty without one. */
      cdata: string;
    }
  | { success: false; errorCodes: string[] };

/** The service gave no verification: the token is neither accepted nor refused. */
export class CaptchaUnavailableError extends Error {
  /** HTTP status of the answer, when there was one. */
  readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "CaptchaUnavailableError";
    if (status !== undefined) this.status = status;
  }
}

/** The verification an answer holds. Status 400 can only refuse. */
function read(status: number, body: string): CaptchaVerification | undefined {
  if (status !== 200 && status !== 400) return undefined;
  let answer: any;
  try {
    answer = JSON.parse(body);
  } catch {
    return undefined;
  }
  if (answer?.success === false) {
    const codes: unknown = answer["error-codes"];
    if (!Array.isArray(codes) || !codes.every((code) => typeof code === "string")) return undefined;
    return { success: false, errorCodes: codes };
  }
  if (answer?.success !== true || status !== 200) return undefined;
  const { challenge_ts: solved, hostname, action, cdata } = answer;
  if (![solved, hostname, action, cdata].every((value) => typeof value === "string")) return undefined;
  const challengeTs = new Date(solved);
  if (!RFC_3339.test(solved) || Number.isNaN(challengeTs.getTime())) return undefined;
  return { success: true, challengeTs, hostname, action, cdata };
}

/** Refuses an accepted token of another action or host than the caller expects. */
function expect(answer: CaptchaVerification, expected: VerifyCaptchaOptions["expected"]): CaptchaVerification {
  if (!answer.success || !expected) return answer;
  const errorCodes: string[] = [];
  if (expected.action !== undefined && expected.action !== answer.action) errorCodes.push("action-mismatch");
  if (expected.hostname !== undefined) {
    const hostname = answer.hostname.toLowerCase();
    if (![expected.hostname].flat().some((name) => name.toLowerCase() === hostname))
      errorCodes.push("hostname-mismatch");
  }
  return errorCodes.length ? { success: false, errorCodes } : answer;
}

/** The message of a failed request. The error of `fetch` stays out: it may hold the request and so the secret. */
function lost(error: unknown): CaptchaUnavailableError {
  if ((error as Error)?.name === "TimeoutError")
    return new CaptchaUnavailableError("the captcha service did not answer in time");
  const code = (error as { cause?: { code?: unknown } })?.cause?.code;
  const reason = typeof code === "string" ? `: ${code}` : "";
  return new CaptchaUnavailableError(`the captcha service could not be reached${reason}`);
}

/**
 * Checks the token of a captcha with the secret of its site. Call it on your server.
 *
 * A token is good for one verification. A call that times out, loses the connection or meets `503` is
 * repeated once with the same idempotency key. `CaptchaUnavailableError` means that there is no
 * verification; decide what your application does then, and treat the token as unchecked.
 */
export async function verifyCaptcha(options: VerifyCaptchaOptions): Promise<CaptchaVerification> {
  if (!options.response) return { success: false, errorCodes: ["missing-input-response"] };
  const url = `${resolveEndpoint("site-protection", options.endpoint)}/v1/captcha/siteverify`;
  const body = JSON.stringify({
    secret: options.secret,
    response: options.response,
    idempotency_key: options.idempotencyKey || crypto.randomUUID(),
    remoteip: options.remoteIp || undefined,
  });
  const attempt = async () => {
    let status: number;
    let text: string;
    try {
      const response = await (options.fetch ?? fetch)(url, {
        method: "POST",
        headers: withUserAgent({ "content-type": "application/json" }),
        body,
        // A redirect would take the secret elsewhere.
        redirect: "manual",
        signal: AbortSignal.timeout(options.timeoutMs ?? TIMEOUT_MS),
      });
      status = response.status;
      text = await response.text();
    } catch (error) {
      throw lost(error);
    }
    const answer = read(status, text);
    if (answer) return answer;
    throw new CaptchaUnavailableError(`the captcha service gave no verification (status ${status})`, status);
  };
  const answer = await attempt().catch((error: CaptchaUnavailableError) => {
    if (error.status !== undefined && error.status !== 503) throw error;
    return attempt();
  });
  return expect(answer, options.expected);
}
