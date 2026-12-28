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
import { SpeechError } from "./error.js";
import type { WebhookEvent } from "./dto.js";

export type { VerifyWebhookOptions, WebhookFailure };

/** A webhook was refused; `reason` says why. */
export class WebhookVerificationError extends SpeechError {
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

/** Verifies a webhook and parses its event. `rawBody` is the request body as received, before any JSON parsing. */
export async function verifyWebhook(
  secret: string,
  headers: HeaderSource,
  rawBody: string | Uint8Array,
  options: VerifyWebhookOptions = {},
): Promise<WebhookEvent> {
  await verifyWebhookSignature(secret, headers, rawBody, options);
  const body = parseBody(rawBody, refuse);
  return {
    id: header(headers, "webhook-id", refuse),
    type: body.type,
    timestamp: new Date(body.timestamp),
    data: camelize(body.data),
  };
}
