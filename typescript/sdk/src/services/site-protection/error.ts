import { foreignAnswer, parseErrorEnvelope } from "../../common/envelope.js";

/** Base of every error the management client raises. */
export class SiteProtectionError extends Error {
  constructor(message: string, options?: { cause?: unknown }) {
    super(message, options);
    this.name = new.target.name;
  }
}

/** The service answered with an error envelope, such as `LimitExceeded`. */
export class SiteProtectionServiceError extends SiteProtectionError {
  /** HTTP status of the answer. */
  readonly status: number;
  /** Error code of the service. */
  readonly code: string;
  /** The resource an answer refers to. */
  readonly resourceId?: string;
  /** The other fields of the envelope, such as `quota` on limit refusals. */
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    resourceId: string | undefined,
    details: Record<string, unknown>,
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.resourceId = resourceId;
    this.details = details;
  }
}

/** The request could not be sent, or the answer could not be read. */
export class SiteProtectionTransportError extends SiteProtectionError {}

/** The request could not be signed. */
export class SiteProtectionSigningError extends SiteProtectionError {}

/** The error an error response carries: `{"error": {"code", "message", ...}}`, or the status when the body is not that envelope. */
export function errorFromResponse(status: number, body: string): SiteProtectionServiceError {
  const envelope = parseErrorEnvelope(body);
  if (envelope)
    return new SiteProtectionServiceError(
      status,
      envelope.code ?? "UnknownError",
      envelope.message,
      envelope.resourceId,
      envelope.details,
    );
  return new SiteProtectionServiceError(status, "UnknownError", foreignAnswer(status, body), undefined, {});
}
