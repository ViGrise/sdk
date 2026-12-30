import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

import { assumeRole, signedFetch } from "../src/auth/index.js";
import { signedFetch as browserSignedFetch } from "../src/auth/browser.js";
import { IdTokenVerifier, Jwks, OAuth2Client } from "../src/services/accounts/server/index.js";
import { SiteProtectionClient, verifyCaptcha } from "../src/services/site-protection/index.js";
import { SpeechClient } from "../src/services/speech/index.js";
import { StatusPagesClient } from "../src/services/status-pages/index.js";
import { StorageClient } from "../src/services/storage/index.js";
import { fakeServer, type FakeServer } from "./helpers/fake-server.js";

const { version } = JSON.parse(readFileSync(join(import.meta.dirname, "../package.json"), "utf8"));
const agent = `vigrise-sdk-typescript/${version}`;
const credentials = { accessKeyId: "VGAKTEST", secretAccessKey: "secret" };

/** The page of a proxy, longer than what an error quotes. */
const page = `error code: 1010 ${"x".repeat(300)}`;
const quoted = page.slice(0, 200);

/** An unsigned RS256 token, enough to make a verifier fetch the keys. */
const token = "eyJhbGciOiJSUzI1NiIsImtpZCI6ImsifQ.e30.c2ln";

const servers: FakeServer[] = [];
afterEach(async () => {
  vi.unstubAllGlobals();
  while (servers.length) await servers.pop()!.close();
});

async function proxy() {
  const server = await fakeServer(() => ({ status: 403, headers: { "content-type": "text/plain" }, body: page }));
  servers.push(server);
  return server;
}

const calls: Record<string, (url: string) => Promise<unknown>> = {
  "site protection": (url) => new SiteProtectionClient({ endpoint: url, credentials }).usage(),
  speech: (url) => new SpeechClient({ endpoint: url, credentials }).listVoices(),
  storage: (url) => new StorageClient({ endpoint: url, credentials }).listBuckets(),
  "status pages": (url) => new StatusPagesClient({ endpoint: url, credentials }).getPage("pg_1"),
  "role sessions": (url) => assumeRole({ roleVrn: "r", roleSessionName: "web" }, { endpoint: url, credentials }),
  "code exchange": (url) =>
    new OAuth2Client({ tokenEndpoint: url, clientId: "id", redirectUri: "http://app" }).exchangeCode("c", "v"),
  "signing keys": (url) => new IdTokenVerifier({ issuer: "i", clientId: "id", jwks: Jwks.remote(url) }).verify(token),
};

describe("the name on the wire", () => {
  it.each(Object.keys(calls))("%s names the SDK and quotes an answer that is not ours", async (name) => {
    const server = await proxy();
    const error = await calls[name]!(server.url).then(
      () => expect.fail("the call was refused"),
      (refused: Error) => refused,
    );
    expect(server.last().headers["user-agent"]).toBe(agent);
    expect(error.message).toContain("403");
    expect(error.message).toContain(quoted);
    expect(error.message).not.toContain(page.slice(0, 201));
  });

  it("is sent by signed fetches and keeps the caller's own", async () => {
    const server = await proxy();
    const options = { service: "speech", credentials };
    for (const fetcher of [signedFetch, browserSignedFetch]) {
      await fetcher(server.url, {}, options);
      expect(server.last().headers["user-agent"]).toBe(agent);
      await fetcher(server.url, { headers: { "User-Agent": "their-app/1" } }, options);
      expect(server.last().headers["user-agent"]).toBe("their-app/1");
      expect(server.last().headers.authorization).not.toContain("user-agent");
    }
  });

  it("is left to the browser in a browser", async () => {
    const sent: Headers[] = [];
    vi.stubGlobal("window", {});
    vi.stubGlobal("fetch", async (_: unknown, init: RequestInit) => {
      sent.push(new Headers(init.headers));
      return new Response(JSON.stringify({ items: [] }));
    });
    await browserSignedFetch("https://speech.test/v1/voices", {}, { service: "speech", credentials });
    await new StatusPagesClient({ endpoint: "https://status.test", credentials }).listPages();
    expect(sent.map((headers) => headers.has("user-agent"))).toEqual([false, false]);
  });
});

it("names the SDK when it verifies a captcha", async () => {
  const server = await proxy();
  await expect(verifyCaptcha({ secret: "sps_x", response: "token", endpoint: server.url })).rejects.toThrow("403");
  expect(server.last().headers["user-agent"]).toBe(agent);
});

describe("a quoted answer", () => {
  async function answering(body: string) {
    const server = await fakeServer(() => ({ status: 400, headers: { "content-type": "text/plain" }, body }));
    servers.push(server);
    return server.url;
  }

  const message = (name: string, url: string) =>
    calls[name]!(url).then(
      () => expect.fail("the call was refused"),
      (refused: Error) => refused.message,
    );

  it.each(["speech", "storage", "role sessions", "code exchange"])(
    "of %s cannot start a line or drive a terminal",
    async (name) => {
      const text = await message(name, await answering("denied\r\nERROR forged\u001b[2J"));
      expect(text).toContain("denied  ERROR forged [2J");
      expect(text).not.toMatch(/[\u0000-\u001f\u007f-\u009f]/);
    },
  );

  it.each([
    ["Accounts", { error: "invalid_grant", error_description: "d".repeat(400) }],
    ["Platform", { error: { code: "AccessDenied", message: "d".repeat(400) } }],
  ])("is whole for an error of %s", async (_, body) => {
    expect(await message("code exchange", await answering(JSON.stringify(body)))).toContain("d".repeat(400));
  });
});
