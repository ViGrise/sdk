// Verification of Standard Webhooks signatures with Web Crypto. Each service
// passes the error it raises.

const SECRET_PREFIX = "whsec_";
const BASE64 = /^[A-Za-z0-9+/]*={0,2}$/;
const encoder = new TextEncoder();

export type WebhookFailure = "headers" | "timestamp" | "secret" | "signature" | "payload";

/** Builds the error that refuses a webhook. */
export type Refuse = (reason: WebhookFailure, message: string) => Error;

export interface VerifyWebhookOptions {
  /** How far the timestamp may be from the clock; 300 by default. */
  toleranceSeconds?: number;
  /** The time to check the timestamp against; the current time by default. */
  now?: Date;
}

export type HeaderSource = Headers | Record<string, string | string[] | undefined>;

export function header(headers: HeaderSource, name: string, refuse: Refuse): string {
  let value: string | string[] | undefined | null;
  if (headers instanceof Headers) {
    value = headers.get(name);
  } else {
    const key = Object.keys(headers).find((candidate) => candidate.toLowerCase() === name);
    value = key === undefined ? undefined : headers[key];
  }
  const text = Array.isArray(value) ? value[0] : value;
  if (!text) throw refuse("headers", `the ${name} header is missing`);
  return text;
}

function decodeBase64(text: string): Uint8Array {
  const binary = atob(text);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

/** Compares in time that depends only on the lengths. */
function sameBytes(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false;
  let difference = 0;
  for (let index = 0; index < a.length; index += 1) difference |= a[index]! ^ b[index]!;
  return difference === 0;
}

/** Checks the signature headers of a webhook against the raw body. Runs wherever Web Crypto does. */
export async function verifySignature(
  secret: string,
  headers: HeaderSource,
  rawBody: string | Uint8Array,
  options: VerifyWebhookOptions,
  refuse: Refuse,
): Promise<void> {
  const id = header(headers, "webhook-id", refuse);
  const timestamp = header(headers, "webhook-timestamp", refuse);
  const signatures = header(headers, "webhook-signature", refuse);
  const seconds = Number(timestamp);
  if (!Number.isInteger(seconds)) throw refuse("timestamp", "the webhook timestamp is not a number");
  const now = Math.floor((options.now ?? new Date()).getTime() / 1000);
  if (Math.abs(now - seconds) > (options.toleranceSeconds ?? 300)) {
    throw refuse("timestamp", "the webhook timestamp is outside the tolerance");
  }
  const encodedKey = secret.startsWith(SECRET_PREFIX) ? secret.slice(SECRET_PREFIX.length) : secret;
  if (!BASE64.test(encodedKey) || encodedKey.length % 4 !== 0)
    throw refuse("secret", "the webhook secret is not base64");
  const body = typeof rawBody === "string" ? encoder.encode(rawBody) : rawBody;
  const prefix = encoder.encode(`${id}.${timestamp}.`);
  const message = new Uint8Array(prefix.length + body.length);
  message.set(prefix);
  message.set(body, prefix.length);
  const key = await crypto.subtle.importKey(
    "raw",
    decodeBase64(encodedKey) as Uint8Array<ArrayBuffer>,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const expected = new Uint8Array(await crypto.subtle.sign("HMAC", key, message));
  let matched = false;
  for (const entry of signatures.split(/\s+/)) {
    if (!entry.startsWith("v1,") || !BASE64.test(entry.slice(3)) || entry.slice(3).length % 4 !== 0) continue;
    if (sameBytes(decodeBase64(entry.slice(3)), expected)) matched = true;
  }
  if (!matched) throw refuse("signature", "no webhook signature matches");
}

/** The JSON body of a webhook whose signature was checked. */
export function parseBody(rawBody: string | Uint8Array, refuse: Refuse): any {
  try {
    return JSON.parse(typeof rawBody === "string" ? rawBody : new TextDecoder().decode(rawBody));
  } catch (error) {
    throw refuse("payload", `the webhook body is not JSON: ${(error as Error).message}`);
  }
}
