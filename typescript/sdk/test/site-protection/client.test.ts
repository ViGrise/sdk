import { readFileSync } from "node:fs";
import { join } from "node:path";
import { inspect } from "node:util";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  SiteProtectionClient,
  SiteProtectionError,
  SiteProtectionServiceError,
  SiteProtectionTransportError,
  verifyCaptcha,
} from "../../src/services/site-protection/index.js";
import { fakeServer, jsonReply, type FakeServer } from "../helpers/fake-server.js";

interface Case {
  operation: string;
  method: string;
  target: string;
  body: unknown;
  answer: string;
  status: number;
  idempotency_key?: string;
}

const vectors = JSON.parse(
  readFileSync(join(import.meta.dirname, "../../../../test-vectors/site-protection/requests.json"), "utf8"),
) as { objects: Record<string, any>; next_cursor: string; requests: Case[] };

function answer(name: string, status: number) {
  if (name === "none") return { status };
  const body = name.startsWith("list:")
    ? { items: [vectors.objects[name.slice(5)]], next_cursor: vectors.next_cursor }
    : vectors.objects[name];
  return jsonReply(body, status);
}

const servers: FakeServer[] = [];
afterEach(async () => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  while (servers.length) await servers.pop()!.close();
});

async function siteProtection(respond: Parameters<typeof fakeServer>[0]) {
  const server = await fakeServer(respond);
  servers.push(server);
  const credentials = { accessKeyId: "VGAKTEST", secretAccessKey: "secret" };
  return { server, client: new SiteProtectionClient({ endpoint: server.url, credentials }) };
}

const hostnames = ["shop.example"];
const idempotencyKey = "key-1";

/** Calls the operation of a vector with the arguments its request stands for. */
const calls: Record<string, (c: SiteProtectionClient) => Promise<unknown>> = {
  list_sites: (c) => c.listSites({ cursor: "a/b c", limit: 10 }),
  create_site: (c) =>
    c.createSite("Shop", hostnames, {
      development: true,
      captcha: { mode: "non-interactive", types: ["background", "slider"], strictness: "strict", atHighRisk: "refuse" },
      idempotencyKey,
    }),
  create_site_again: (c) => c.createSite("Shop", hostnames, { idempotencyKey }),
  get_site: (c) => c.getSite("site/1"),
  update_site: (c) => c.updateSite("site_1", { name: "Shop 2", hostnames, development: false }),
  update_captcha: (c) =>
    c.updateCaptcha("site_1", { mode: "invisible", strictness: "relaxed", atHighRisk: "challenge" }),
  default_types: (c) => c.updateCaptcha("site_1", { types: null }),
  delete_site: (c) => c.deleteSite("site_1"),
  rotate_secret: (c) => c.rotateSecret("site_1", { previousExpiresIn: 0 }),
  rotate_secret_default: (c) => c.rotateSecret("site_1"),
  end_secret: (c) => c.endSecret("site_1", "sec_1"),
  statistics: (c) => c.statistics("site_1", { from: "2026-12-01", to: "2026-12-30" }),
  audit_events: (c) => c.auditEvents("site_1", { limit: 100 }),
  usage: (c) => c.usage(),
};

describe("SiteProtectionClient", () => {
  it("sends every shared vector and reads its answer", async () => {
    let next = { status: 200 } as ReturnType<typeof answer>;
    const { server, client } = await siteProtection(() => next);
    const answers: Record<string, any> = {};
    for (const c of vectors.requests) {
      next = answer(c.answer, c.status);
      answers[c.operation] = await calls[c.operation]!(client);
      const request = server.last();
      expect([request.method, request.target], c.operation).toEqual([c.method, c.target]);
      expect(request.body.length ? request.json() : null, c.operation).toEqual(c.body);
      expect(request.headers["idempotency-key"], c.operation).toBe(c.idempotency_key);
      expect(request.headers.authorization, c.operation).toContain("/site-protection/");
    }

    const site = answers.get_site;
    expect(site).toMatchObject({ siteKey: "spk_1", captcha: { mode: "managed", atHighRisk: "challenge" } });
    expect(site.captcha.types).toBeUndefined();
    expect(site.createdAt).toEqual(new Date("2026-12-29T10:00:00Z"));
    expect(site.secrets[0]).toMatchObject({ lastFour: "x7Qa" });
    expect(answers.list_sites).toMatchObject({ data: [{ id: "site_1" }], nextCursor: "next-1" });
    expect(answers.statistics.days[0]).toEqual({
      day: "2026-12-30",
      types: [{ type: "background", shown: 120, solved: 118, missed: 0, fast: 2 }],
      verified: 110,
      refused: { "invalid-input-response": 1, "timeout-or-duplicate": 3 },
      refusedChallenges: 4,
    });
    expect(answers.usage.sites).toEqual({ used: 2, limit: 3 });
    expect(answers.usage.verifications).toEqual({ month: "2026-12", used: 4210 });
    expect(answers.audit_events.data[0]).toMatchObject({
      actorVrn: "operator",
      details: { fields: ["at_high_risk"], values: { at_high_risk: "refuse" } },
    });
    expect(answers.create_site_again.secret).toBeUndefined();
    for (const created of [answers.create_site, answers.rotate_secret]) {
      expect(created.secret).toBe("sps_shown_once");
      expect(inspect(created, { depth: 10 })).not.toContain("sps_shown_once");
      // JSON is how the value reaches a secret store.
      expect(JSON.parse(JSON.stringify(created)).secret).toBe("sps_shown_once");
    }
  });

  it("keeps the code and the quota of a refusal", async () => {
    const error = { code: "LimitExceeded", message: "too many sites", quota: "sites" };
    const { client } = await siteProtection(() => jsonReply({ error }, 429));
    const refused = await client.createSite("Shop", hostnames).catch((raised) => raised);
    expect(refused).toBeInstanceOf(SiteProtectionServiceError);
    expect(refused).toMatchObject({ status: 429, code: "LimitExceeded", details: { quota: "sites" } });
  });

  it.each(['{"site":{},"secret":"sps_cut', '{"site":"sps_cut","secret":null}', "<html>sps_cut</html>", "{}", "null"])(
    "reports the unreadable answer %s without the secret of its body",
    async (body) => {
      const { client } = await siteProtection(() => ({ status: 201, body }));
      for (const call of [() => client.createSite("Shop", hostnames), () => client.listSites(), () => client.usage()]) {
        const error = await call().then(
          () => expect.fail("the answer is not readable"),
          (raised: Error) => raised,
        );
        expect(error).toBeInstanceOf(SiteProtectionTransportError);
        expect(inspect(error, { depth: 10 })).not.toContain("sps_cut");
      }
    },
  );

  it.each([
    [200, "<html>Sign in</html>"],
    [200, "{}"],
    [202, ""],
    [303, ""],
  ])("does not count a delete answered with %i %s as done", async (status, body) => {
    const { client } = await siteProtection((request) =>
      request.target === "/login"
        ? { status: 200, body: "<html>Sign in</html>" }
        : { status, body, headers: status === 303 ? { location: "/login" } : {} },
    );
    await expect(client.deleteSite("site_1")).rejects.toThrow(SiteProtectionTransportError);
    await expect(client.endSecret("site_1", "sec_1")).rejects.toThrow(SiteProtectionTransportError);
  });

  it("needs the secret in the answer that creates or rotates", async () => {
    const { site } = vectors.objects.created;
    let body: unknown = { site };
    const { client } = await siteProtection(() => jsonReply(body, 201));
    await expect(client.createSite("Shop", hostnames)).rejects.toThrow(SiteProtectionTransportError);
    await expect(client.rotateSecret("site_1")).rejects.toThrow(SiteProtectionTransportError);
    body = { site, secret: null };
    await expect(client.rotateSecret("site_1")).rejects.toThrow(SiteProtectionTransportError);
  });

  it.each([{ items: "x" }, { items: {} }, { items: [null] }, { days: "x" }, { days: {} }, { days: [null] }])(
    "reports the wrong type in %j as an unreadable answer",
    async (body) => {
      const { client } = await siteProtection(() => jsonReply(body));
      const call = "items" in body ? () => client.auditEvents("site_1") : () => client.statistics("site_1");
      await expect(call()).rejects.toThrow(SiteProtectionTransportError);
    },
  );

  it("calls the address of the option, then of the service variable, then of the shared one", async () => {
    const asked: string[] = [];
    vi.stubGlobal("fetch", async (input: string | URL | Request) => {
      asked.push(new URL(input instanceof Request ? input.url : String(input)).host);
      return Response.json({ success: false, "error-codes": [] });
    });
    const credentials = { accessKeyId: "VGAKTEST", secretAccessKey: "secret" };
    const call = async (endpoint?: string) => {
      await verifyCaptcha({ secret: "sps_x", response: "token", endpoint });
      await new SiteProtectionClient({ endpoint, credentials }).deleteSite("site_1").catch(() => {});
      return asked.splice(0);
    };
    vi.stubEnv("VIGRISE_ENDPOINT_URL_SITE_PROTECTION", "https://service.test/");
    vi.stubEnv("VIGRISE_ENDPOINT_URL", "https://shared.test");
    expect(await call("https://given.test")).toEqual(["given.test", "given.test"]);
    expect(await call()).toEqual(["service.test", "service.test"]);
    vi.stubEnv("VIGRISE_ENDPOINT_URL_SITE_PROTECTION", "");
    expect(await call()).toEqual(["shared.test", "shared.test"]);
    vi.stubEnv("VIGRISE_ENDPOINT_URL", "");
    expect(await call()).toEqual(["site-protection-api.vigrise.com", "site-protection-api.vigrise.com"]);
  });

  it("sends nothing for an id that would change the route", async () => {
    const { server, client } = await siteProtection(() => ({ status: 204 }));
    for (const id of ["", ".", ".."]) {
      await expect(client.endSecret("site_1", id)).rejects.toThrow(SiteProtectionError);
      await expect(client.deleteSite(id)).rejects.toThrow(SiteProtectionError);
    }
    expect(server.requests).toHaveLength(0);
  });
});
