import { camelize } from "../../common/case.js";
import {
  header,
  parseBody,
  verifySignature,
  type HeaderSource,
  type Refuse,
  type VerifyWebhookOptions,
  type WebhookFailure,
} from "../../common/webhook.js";
import { StatusPagesError } from "./error.js";
import type { WebhookEvent } from "./dto.js";

export type { VerifyWebhookOptions, WebhookFailure };

/** A webhook was refused; `reason` says why. */
export class WebhookVerificationError extends StatusPagesError {
  readonly reason: WebhookFailure;

  constructor(reason: WebhookFailure, message: string) {
    super(message);
    this.reason = reason;
  }
}

const refuse: Refuse = (reason, message) => new WebhookVerificationError(reason, message);

/** Checks the signature headers of a webhook against the raw body. Runs wherever Web Crypto does. */
export async function verifyWebhookSignature(
  secret: string,
  headers: HeaderSource,
  rawBody: string | Uint8Array,
  options: VerifyWebhookOptions = {},
): Promise<void> {
  await verifySignature(secret, headers, rawBody, options, refuse);
}

const isObject = (value: unknown) => typeof value === "object" && value !== null && !Array.isArray(value);

const SUBJECTS: Record<string, "subscription" | "incident" | "maintenance"> = {
  "subscription.confirm": "subscription",
  "incident.created": "incident",
  "incident.updated": "incident",
  "incident.resolved": "incident",
  "maintenance.scheduled": "maintenance",
  "maintenance.started": "maintenance",
  "maintenance.updated": "maintenance",
  "maintenance.completed": "maintenance",
  "maintenance.cancelled": "maintenance",
};

/** Verifies a webhook and parses its event. `rawBody` is the request body as received, before any JSON parsing. */
export async function verifyWebhook(
  secret: string,
  headers: HeaderSource,
  rawBody: string | Uint8Array,
  options: VerifyWebhookOptions = {},
): Promise<WebhookEvent> {
  await verifyWebhookSignature(secret, headers, rawBody, options);
  const body = parseBody(rawBody, refuse);
  const timestamp = new Date(typeof body?.timestamp === "string" ? body.timestamp : NaN);
  if (typeof body?.type !== "string" || Number.isNaN(timestamp.getTime()) || !isObject(body.data))
    throw refuse("payload", "the webhook body is not an event");
  const subject = Object.hasOwn(SUBJECTS, body.type) ? SUBJECTS[body.type]! : "unknown";
  return {
    id: header(headers, "webhook-id", refuse),
    type: body.type,
    timestamp,
    subject,
    data: subject === "unknown" ? body.data : camelize(body.data),
  } as WebhookEvent;
}
