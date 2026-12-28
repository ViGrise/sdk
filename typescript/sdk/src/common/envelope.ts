/** The fields of an error envelope: `{"error": {"code", "message", ...}}`. */
export interface ErrorEnvelope {
  code?: string;
  message: string;
  /** The resource an answer refers to. */
  resourceId?: string;
  /** The fields besides `code`, `message` and `resource_id`. */
  details: Record<string, unknown>;
}

/** The envelope a response body carries; undefined when the body is not one. */
export function parseErrorEnvelope(body: string): ErrorEnvelope | undefined {
  try {
    const envelope = JSON.parse(body)?.error;
    if (envelope && typeof envelope === "object") {
      const { code, message, resource_id: resourceId, ...details } = envelope as Record<string, unknown>;
      return {
        code: typeof code === "string" ? code : undefined,
        message: typeof message === "string" ? message : "",
        resourceId: typeof resourceId === "string" ? resourceId : undefined,
        details,
      };
    }
  } catch {
    // Not JSON.
  }
  return undefined;
}

/** The longest quote of a body that is not one of the services' own, in characters. */
const QUOTED = 200;

const CONTROL = /[\u0000-\u001f\u007f-\u009f]/g;

/** Whether a body is an error of Accounts (`{"error": "..."}`) or of Platform and the services (`{"error": {...}}`). */
function isOurs(body: string): boolean {
  try {
    const error = JSON.parse(body)?.error;
    return typeof error === "string" || (typeof error === "object" && error !== null);
  } catch {
    return false;
  }
}

/** A body as an error quotes it, on one line: the whole of our own errors and the start of any other. */
export function excerpt(body: string): string {
  const text = body.trim();
  const quote = isOurs(text)
    ? text
    : Array.from(text.slice(0, 2 * QUOTED))
        .slice(0, QUOTED)
        .join("");
  return quote.replace(CONTROL, " ");
}

/** The message of an error answer that is not the services' envelope, such as a proxy's page. */
export function foreignAnswer(status: number, body: string): string {
  const quote = excerpt(body);
  return quote ? `HTTP ${status}: ${quote}` : `HTTP ${status}`;
}
