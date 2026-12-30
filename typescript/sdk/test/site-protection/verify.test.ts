import { readFileSync } from "node:fs";
import { createServer, type IncomingHttpHeaders } from "node:http";
import type { AddressInfo } from "node:net";
import { join } from "node:path";
import { inspect } from "node:util";
import { afterEach, describe, expect, it } from "vitest";

import { CaptchaUnavailableError, verifyCaptcha } from "../../src/services/site-protection/index.js";

interface Reply {
  status?: number;
  body?: unknown;
  text?: string;
  location?: string;
  slow?: boolean;
  drop?: boolean;
}

interface Case {
  name: string;
  response: string;
  remote_ip?: string;
  idempotency_key?: string;
  expected?: { action?: string; hostname?: string | string[] };
  replies: Reply[];
  result: Record<string, unknown>;
  requests: number;
}

const { secret, cases } = JSON.parse(
  readFileSync(join(import.meta.dirname, "../../../../test-vectors/site-protection/verify.json"), "utf8"),
) as { secret: string; cases: Case[] };

interface Seen {
  line: string;
  headers: IncomingHttpHeaders;
  body: any;
}

const closers: (() => void)[] = [];
afterEach(() => {
  while (closers.length) closers.pop()!();
});

/** A server that answers as the replies say, repeating the last one. */
async function fake(replies: Reply[]) {
  const seen: Seen[] = [];
  const server = createServer((req, res) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      seen.push({
        line: `${req.method} ${req.url}`,
        headers: req.headers,
        body: JSON.parse(Buffer.concat(chunks).toString()),
      });
      const reply = replies[Math.min(seen.length, replies.length) - 1]!;
      if (reply.drop) return void req.socket.destroy();
      if (reply.slow) return;
      res.writeHead(reply.status!, reply.location ? { location: reply.location } : {});
      res.end(reply.text ?? JSON.stringify(reply.body));
    });
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  closers.push(() => {
    server.closeAllConnections();
    server.close();
  });
  return { url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, seen };
}

async function outcome(call: ReturnType<typeof verifyCaptcha>) {
  try {
    const answer = await call;
    if (!answer.success) return { success: false, error_codes: answer.errorCodes };
    const { challengeTs, ...rest } = answer;
    return { ...rest, challenge_ts: challengeTs.toISOString().replace(".000Z", "Z") };
  } catch (error) {
    if (!(error instanceof CaptchaUnavailableError)) throw error;
    expect(inspect(error, { depth: 10 }) + JSON.stringify(error)).not.toContain(secret);
    return error.status === undefined ? { unavailable: true } : { unavailable: true, status: error.status };
  }
}

describe("verifyCaptcha", () => {
  it.each(cases.map((c) => [c.name, c] as const))("%s", async (_, c) => {
    const { url, seen } = await fake(c.replies);
    const call = verifyCaptcha({
      secret,
      response: c.response,
      remoteIp: c.remote_ip,
      idempotencyKey: c.idempotency_key,
      expected: c.expected,
      endpoint: url,
      timeoutMs: 400,
    });
    expect(await outcome(call)).toStrictEqual(c.result);
    expect(seen).toHaveLength(c.requests);
    const first = seen[0];
    if (!first) return;
    expect(first.line).toBe("POST /v1/captcha/siteverify");
    expect(first.headers.authorization).toBeUndefined();
    const key: string = first.body.idempotency_key;
    if (c.idempotency_key) expect(key).toBe(c.idempotency_key);
    else expect(key).toMatch(/^[!-~]{16,128}$/);
    const body = { secret, response: c.response, idempotency_key: key, ...(c.remote_ip && { remoteip: c.remote_ip }) };
    for (const request of seen) expect(request.body).toStrictEqual(body);
  });

  it("makes a key of its own for each call", async () => {
    const { url, seen } = await fake([{ status: 200, body: { success: false, "error-codes": [] } }]);
    for (let call = 0; call < 2; call++) await verifyCaptcha({ secret, response: "token", endpoint: url });
    expect(seen[0]!.body.idempotency_key).not.toBe(seen[1]!.body.idempotency_key);
  });

  it("waits two seconds for an attempt without a timeout of the caller", async () => {
    const { url, seen } = await fake([{ slow: true }, { status: 200, body: { success: false, "error-codes": [] } }]);
    const started = performance.now();
    await verifyCaptcha({ secret, response: "token", endpoint: url });
    const waited = performance.now() - started;
    expect(waited).toBeGreaterThan(1900);
    expect(waited).toBeLessThan(2900);
    expect(seen).toHaveLength(2);
  });

  it("answers a missing response without a call", async () => {
    const response = undefined as unknown as string;
    const answer = await verifyCaptcha({ secret, response, endpoint: "http://127.0.0.1:9" });
    expect(answer).toStrictEqual({ success: false, errorCodes: ["missing-input-response"] });
  });

  it("keeps the secret of an echoing page or a failing fetch out of the error", async () => {
    const { url } = await fake([{ status: 502, text: `upstream refused ${secret}` }]);
    const echo = () => verifyCaptcha({ secret, response: "token", endpoint: url });
    const failing = () =>
      verifyCaptcha({
        secret,
        response: "token",
        fetch: async (_, init) => {
          throw new Error(`could not send ${init?.body}`);
        },
      });
    for (const call of [echo, failing]) {
      const error = await call().then(
        () => expect.fail("there is no verification"),
        (refused: Error) => refused,
      );
      expect(error).toBeInstanceOf(CaptchaUnavailableError);
      expect(inspect(error, { depth: 10 })).not.toContain(secret);
    }
  });

  it("sends through the fetch of the caller to the default host", async () => {
    const sent: [string, RequestInit][] = [];
    await verifyCaptcha({
      secret,
      response: "token",
      fetch: async (url, init) => {
        sent.push([String(url), init!]);
        return new Response(JSON.stringify({ success: false, "error-codes": [] }));
      },
    });
    expect(sent[0]![0]).toBe("https://site-protection-api.vigrise.com/v1/captcha/siteverify");
    expect(sent[0]![1].redirect).toBe("manual");
  });
});
