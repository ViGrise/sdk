import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import {
  StatusPagesError,
  verifyWebhook,
  WebhookVerificationError,
  type WebhookEvent,
} from "../../src/services/status-pages/index.js";

const { messages } = JSON.parse(
  readFileSync(join(import.meta.dirname, "../../../../test-vectors/status-pages/messages.json"), "utf8"),
) as { messages: any[] };

const secret = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw";
const now = new Date("2026-12-29T10:00:01Z");
const timestamp = Math.floor(now.getTime() / 1000);
const at = new Date("2026-12-29T10:00:00Z");

const signedHeaders = (body: string) => ({
  "webhook-id": "evt_1",
  "webhook-timestamp": String(timestamp),
  "webhook-signature":
    "v1," +
    createHmac("sha256", Buffer.from(secret.slice(6), "base64"))
      .update(`evt_1.${timestamp}.${body}`)
      .digest("base64"),
});

function check(event: WebhookEvent, sent: any) {
  switch (event.kind) {
    case "subscription":
      expect(event.type).toBe("subscription.confirm");
      expect(event.data.confirmUrl).toBe(sent.data.confirm_url);
      break;
    case "incident":
      expect(event.type).toMatch(/^incident\./);
      expect(event.data.page.name).toBe("Acme");
      expect(event.data.incident.startedAt).toEqual(at);
      expect(event.data.incident.components[0]!.status).toBe("partial_outage");
      expect(event.data.incident.updates[0]!.createdAt).toEqual(at);
      break;
    case "maintenance":
      expect(event.type).toMatch(/^maintenance\./);
      expect(event.data.maintenance.startsAt).toEqual(at);
      expect(event.data.maintenance.components[0]!.name).toBe("API");
      expect(event.data.unsubscribeUrl).toBe(sent.data.unsubscribe_url);
      break;
    default:
      expect(event.type).toBe("component.added_later");
      expect(event.data).toEqual(sent.data);
  }
}

describe("verifyWebhook", () => {
  it.each(messages.map((message) => [message.type, message]))("types the data of %s", async (_, message) => {
    const body = JSON.stringify(message);
    const event = await verifyWebhook(secret, signedHeaders(body), body, { now });
    expect([event.id, event.type, event.timestamp]).toEqual(["evt_1", message.type, at]);
    check(event, message);
  });

  it("refuses a changed body with an error of this client", async () => {
    const body = JSON.stringify(messages[1]);
    const changed = body.replace("inc_1", "inc_2");
    const error = await verifyWebhook(secret, signedHeaders(body), changed, { now }).catch((e) => e);
    expect(error).toBeInstanceOf(WebhookVerificationError);
    expect(error).toBeInstanceOf(StatusPagesError);
    expect(error.reason).toBe("signature");
  });
});
