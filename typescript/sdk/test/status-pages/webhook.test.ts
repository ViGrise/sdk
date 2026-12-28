import { createHmac } from "node:crypto";
import { describe, expect, it } from "vitest";

import { StatusPagesError, verifyWebhook, WebhookVerificationError } from "../../src/services/status-pages/index.js";

describe("verifyWebhook", () => {
  const secret = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw";
  const body = JSON.stringify({
    type: "incident.created",
    timestamp: "2026-12-29T10:00:00Z",
    data: { id: "inc_1", started_at: null },
  });
  const now = new Date("2026-12-29T10:00:01Z");
  const timestamp = Math.floor(now.getTime() / 1000);
  const headers = {
    "webhook-id": "evt_1",
    "webhook-timestamp": String(timestamp),
    "webhook-signature":
      "v1," +
      createHmac("sha256", Buffer.from(secret.slice(6), "base64"))
        .update(`evt_1.${timestamp}.${body}`)
        .digest("base64"),
  };

  it("returns the event with its data as sent", async () => {
    const event = await verifyWebhook(secret, headers, body, { now });
    expect(event).toEqual({
      id: "evt_1",
      type: "incident.created",
      timestamp: new Date("2026-12-29T10:00:00Z"),
      data: { id: "inc_1", started_at: null },
    });
  });

  it("refuses a changed body with an error of this client", async () => {
    const error = await verifyWebhook(secret, headers, body.replace("inc_1", "inc_2"), { now }).catch((e) => e);
    expect(error).toBeInstanceOf(WebhookVerificationError);
    expect(error).toBeInstanceOf(StatusPagesError);
    expect(error.reason).toBe("signature");
  });
});
