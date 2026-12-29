import { readFileSync } from "node:fs";
import { join } from "node:path";
import { inspect } from "node:util";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StatusPagesClient, StatusPagesError, StatusPagesServiceError } from "../../src/services/status-pages/index.js";
import { fakeServer, jsonReply, type FakeReply, type FakeServer } from "../helpers/fake-server.js";

interface Case {
  operation: string;
  method: string;
  target: string;
  body: unknown;
  answer: string;
  idempotency_key?: string;
}

const vectors = JSON.parse(
  readFileSync(join(import.meta.dirname, "../../../../test-vectors/status-pages/requests.json"), "utf8"),
) as { objects: Record<string, any>; next_cursor: string; requests: Case[] };

function answer(name: string): FakeReply {
  const { objects } = vectors;
  if (name.startsWith("list:")) return jsonReply({ items: [objects[name.slice(5)]], next_cursor: vectors.next_cursor });
  if (name === "providers") return jsonReply({ items: [objects.provider] });
  if (name === "none") return { status: 204 };
  return jsonReply(objects[name]);
}

const credentials = { accessKeyId: "VGAKTEST", secretAccessKey: "secret" };

const servers: FakeServer[] = [];
afterEach(async () => {
  vi.unstubAllEnvs();
  while (servers.length) await servers.pop()!.close();
});

async function statusPages(respond: Parameters<typeof fakeServer>[0]) {
  const server = await fakeServer(respond);
  servers.push(server);
  return { server, client: new StatusPagesClient({ endpoint: server.url, credentials }) };
}

const at = new Date("2026-12-29T10:00:00Z");
const later = new Date("2026-12-29T11:00:00Z");
const p = "pg_1";
const idempotencyKey = "key-1";

/** Calls the operation of a vector with the arguments its request stands for. */
const calls: Record<string, (c: StatusPagesClient) => Promise<unknown>> = {
  list_pages: (c) => c.listPages({ cursor: "a/b c", limit: 10 }),
  create_page: (c) =>
    c.createPage("Acme", "acme", {
      description: "Our systems",
      language: "vi",
      timeZone: "Asia/Ho_Chi_Minh",
      visibility: "private",
      supportUrl: "https://acme.test/help",
      autoIncidents: false,
      idempotencyKey,
    }),
  get_page: (c) => c.getPage("pg/1"),
  update_page: (c) => c.updatePage(p, { name: "Acme 2", supportUrl: null }),
  delete_page: (c) => c.deletePage(p),
  publish_page: (c) => c.publishPage(p),
  unpublish_page: (c) => c.unpublishPage(p),
  delete_page_logo: (c) => c.deletePageLogo(p),
  list_component_groups: (c) => c.listComponentGroups(p),
  create_component_group: (c) => c.createComponentGroup(p, "Core", { idempotencyKey }),
  update_component_group: (c) => c.updateComponentGroup(p, "grp_1", { name: "Edge" }),
  delete_component_group: (c) => c.deleteComponentGroup(p, "grp_1"),
  list_components: (c) => c.listComponents(p, { limit: 100 }),
  create_component: (c) =>
    c.createComponent(p, "API", {
      description: "Public API",
      groupId: "grp_1",
      showUptime: false,
      provider: { providerId: "cloud", componentId: "dns" },
      idempotencyKey,
    }),
  get_component: (c) => c.getComponent(p, "cmp_1"),
  update_component: (c) => c.updateComponent(p, "cmp_1", { groupId: null, provider: null }),
  delete_component: (c) => c.deleteComponent(p, "cmp_1"),
  set_component_status: (c) => c.setComponentStatus(p, "cmp_1", "major_outage"),
  return_component_status_to_automatic: (c) => c.setComponentStatus(p, "cmp_1", null),
  order_components: (c) =>
    c.orderComponents(p, {
      groups: ["grp_1"],
      components: [
        { id: "cmp_2", groupId: "grp_1" },
        { id: "cmp_1", groupId: null },
      ],
    }),
  list_incidents: (c) => c.listIncidents(p, { state: "open" }),
  create_incident: (c) =>
    c.createIncident(
      p,
      {
        title: "Errors",
        impact: "major",
        state: "investigating",
        body: "Looking",
        components: [{ id: "cmp_1", status: "partial_outage" }],
      },
      { notify: false, startedAt: at, idempotencyKey },
    ),
  get_incident: (c) => c.getIncident(p, "inc_1"),
  update_incident: (c) => c.updateIncident(p, "inc_1", { impact: "minor" }),
  delete_incident: (c) => c.deleteIncident(p, "inc_1"),
  create_incident_update: (c) =>
    c.createIncidentUpdate(p, "inc_1", { state: "resolved", body: "Fixed" }, { notify: true, idempotencyKey }),
  edit_incident_update: (c) => c.editIncidentUpdate(p, "inc_1", "upd_1", "Fixed now"),
  list_maintenances: (c) => c.listMaintenances(p),
  create_maintenance: (c) =>
    c.createMaintenance(
      p,
      { title: "Upgrade", startsAt: at, endsAt: later, componentIds: ["cmp_1"], body: "Planned" },
      { notify: false, idempotencyKey },
    ),
  get_maintenance: (c) => c.getMaintenance(p, "mnt_1"),
  update_maintenance: (c) => c.updateMaintenance(p, "mnt_1", { endsAt: new Date("2026-12-29T12:00:00Z") }),
  delete_maintenance: (c) => c.deleteMaintenance(p, "mnt_1"),
  create_maintenance_update: (c) => c.createMaintenanceUpdate(p, "mnt_1", "Halfway", { notify: true, idempotencyKey }),
  start_maintenance: (c) => c.startMaintenance(p, "mnt_1"),
  complete_maintenance: (c) => c.completeMaintenance(p, "mnt_1"),
  cancel_maintenance: (c) => c.cancelMaintenance(p, "mnt_1"),
  list_incident_templates: (c) => c.listIncidentTemplates(p),
  create_incident_template: (c) =>
    c.createIncidentTemplate(
      p,
      {
        name: "Outage",
        title: "API down",
        impact: "critical",
        state: "investigating",
        body: "We look",
        componentIds: ["cmp_1"],
      },
      { idempotencyKey },
    ),
  update_incident_template: (c) => c.updateIncidentTemplate(p, "tpl_1", { componentIds: [] }),
  delete_incident_template: (c) => c.deleteIncidentTemplate(p, "tpl_1"),
  list_monitors: (c) => c.listMonitors(p),
  create_monitor: (c) =>
    c.createMonitor(
      p,
      { name: "Health", componentId: "cmp_1", url: "https://acme.test/health" },
      {
        method: "HEAD",
        expectedStatus: ["2xx", "301"],
        bodyContains: "ok",
        headers: { authorization: "Bearer t", "x-api-key": "k" },
        intervalSeconds: 60,
        timeoutMs: 5000,
        degradedAboveMs: 800,
        enabled: false,
        idempotencyKey,
      },
    ),
  get_monitor: (c) => c.getMonitor(p, "mon_1"),
  update_monitor: (c) => c.updateMonitor(p, "mon_1", { bodyContains: null, degradedAboveMs: null, headers: {} }),
  delete_monitor: (c) => c.deleteMonitor(p, "mon_1"),
  list_check_results: (c) => c.listCheckResults(p, "mon_1", { limit: 2 }),
  list_metrics: (c) => c.listMetrics(p),
  create_metric: (c) =>
    c.createMetric(p, "Latency", "monitor", { monitorId: "mon_1", unit: "ms", visible: false, idempotencyKey }),
  update_metric: (c) => c.updateMetric(p, "met_1", { visible: true, position: 2 }),
  delete_metric: (c) => c.deleteMetric(p, "met_1"),
  put_metric_points: (c) => c.putMetricPoints(p, "met_1", [{ at, value: 1.5 }]),
  get_metric_points: (c) => c.getMetricPoints(p, "met_1", { from: at, to: later, stepSeconds: 300 }),
  list_subscribers: (c) => c.listSubscribers(p),
  create_subscriber: (c) =>
    c.createSubscriber(p, "email", "reader@example.com", { componentIds: ["cmp_1"], idempotencyKey }),
  delete_subscriber: (c) => c.deleteSubscriber(p, "sub_1"),
  rotate_subscriber_secret: (c) => c.rotateSubscriberSecret(p, "sub_2"),
  list_domains: (c) => c.listDomains(p),
  create_domain: (c) => c.createDomain(p, "status.example.com", { idempotencyKey }),
  delete_domain: (c) => c.deleteDomain(p, "dom_1"),
  check_domain: (c) => c.checkDomain(p, "dom_1"),
  list_audience_groups: (c) => c.listAudienceGroups(p),
  create_audience_group: (c) => c.createAudienceGroup(p, "Partners", { componentIds: ["cmp_1"], idempotencyKey }),
  update_audience_group: (c) => c.updateAudienceGroup(p, "aud_1", { name: "Resellers" }),
  delete_audience_group: (c) => c.deleteAudienceGroup(p, "aud_1"),
  list_visitors: (c) => c.listVisitors(p),
  create_visitor: (c) =>
    c.createVisitor(p, { emailDomain: "example.com" }, { audienceGroupIds: ["aud_1"], idempotencyKey }),
  update_visitor: (c) => c.updateVisitor(p, "vis_1", { audienceGroupIds: [] }),
  delete_visitor: (c) => c.deleteVisitor(p, "vis_1"),
  list_providers: (c) => c.listProviders(),
  list_audit_events: (c) => c.listAuditEvents(p),
  get_usage: (c) => c.getUsage(p),
};

describe("StatusPagesClient", () => {
  it("sends every shared vector and reads its answer", async () => {
    let reply: FakeReply = {};
    const { server, client } = await statusPages(() => reply);
    for (const vector of vectors.requests) {
      reply = answer(vector.answer);
      await calls[vector.operation]!(client);
      const seen = server.last();
      expect([seen.method, seen.target], vector.operation).toEqual([vector.method, vector.target]);
      expect(seen.body.length ? seen.json() : null, vector.operation).toEqual(vector.body);
      if (vector.body !== null) expect(seen.headers["content-type"], vector.operation).toBe("application/json");
      expect(seen.headers["idempotency-key"], vector.operation).toBe(vector.idempotency_key);
      expect(seen.headers.authorization, vector.operation).toContain("/status-pages/vgr4_request");
    }
    expect(server.requests.length).toBe(vectors.requests.length);
  });

  it("sends a logo as its bytes", async () => {
    const { server, client } = await statusPages(() => answer("page"));
    const page = await client.setPageLogo("pg_1", new Uint8Array([0x89, 0x50]), "image/png");
    const seen = server.last();
    expect([seen.method, seen.target]).toEqual(["PUT", "/v1/pages/pg_1/logo"]);
    expect(seen.headers["content-type"]).toBe("image/png");
    expect([...seen.body]).toEqual([0x89, 0x50]);
    expect(page.id).toBe("pg_1");
  });

  it("returns typed objects", async () => {
    let reply: FakeReply = answer("list:component");
    const { client } = await statusPages(() => reply);

    const components = await client.listComponents("pg_1");
    expect(components.nextCursor).toBe("next-1");
    expect(components.data[0]).toMatchObject({
      status: "degraded",
      statusSource: "person",
      uptime90d: 99.5,
      provider: { providerId: "cloud", componentId: "dns" },
    });
    expect(components.data[0]!.groupId).toBeUndefined();
    expect(components.data[0]!.createdAt).toEqual(at);

    reply = answer("list:check_result");
    expect((await client.listCheckResults("pg_1", "mon_1")).data[0]!.at).toEqual(at);
    reply = answer("domain");
    const domain = await client.checkDomain("pg_1", "dom_1");
    expect([domain.problem, domain.cnameTarget]).toEqual(["proxied", "acme.pages.test"]);
    expect(domain.currentTarget).toBe("old.pages.test");
    expect(domain).not.toHaveProperty("txtName");
    reply = answer("incident");
    expect((await client.getIncident("pg_1", "inc_1")).updatesCount).toBe(5);
    reply = answer("maintenance");
    expect((await client.getMaintenance("pg_1", "mnt_1")).updatesCount).toBe(5);
    reply = answer("monitor");
    const monitor = await client.getMonitor("pg_1", "mon_1");
    expect([monitor.intervalSeconds, monitor.effectiveIntervalSeconds]).toEqual([60, 300]);
    reply = answer("points");
    expect(await client.getMetricPoints("pg_1", "met_1")).toEqual({ stepSeconds: 300, points: [{ at, value: 1.5 }] });
    reply = answer("usage");
    const usage = await client.getUsage("pg_1");
    expect([usage.components.limit, usage.monitors.limit]).toEqual([10, undefined]);
  });

  it("returns a one-time secret that logging does not show", async () => {
    let reply: FakeReply = answer("webhook_subscriber");
    const { client } = await statusPages(() => reply);
    const created = await client.createSubscriber("pg_1", "webhook", "https://hooks.example.com/a");
    reply = answer("webhook_secret");
    const rotated = await client.rotateSubscriberSecret("pg_1", "sub_2");
    for (const holder of [created, rotated]) {
      const secret = holder.secret!;
      expect(secret).toMatch(/^whsec_/);
      expect(inspect(holder)).not.toContain(secret.slice(6));
      expect(inspect({ nested: [holder] }, { depth: 5 })).not.toContain(secret.slice(6));
      expect(JSON.parse(JSON.stringify(holder)).secret).toBe(secret);
    }
    reply = answer("subscriber");
    const repeated = await client.createSubscriber("pg_1", "email", "reader@example.com");
    expect(repeated.secret).toBeUndefined();
  });

  it("keeps the keys of audit details as they were recorded", async () => {
    let reply: FakeReply = answer("list:audit_event");
    const { client } = await statusPages(() => reply);
    const [event] = (await client.listAuditEvents("pg_1")).data;
    expect(event!.details).toEqual(vectors.objects.audit_event.details);
    expect(event!.actorVrn).toBe("vrn:vigrise:iam::p:user/u");
  });

  it("raises the code and the quota of a refusal", async () => {
    const { client } = await statusPages(() =>
      jsonReply(
        {
          error: {
            code: "LimitExceeded",
            message: "too many",
            quota: { service: "status-pages", code: "pages", value: 1 },
          },
        },
        429,
      ),
    );
    const error = await client.createPage("Acme", "acme").catch((e) => e);
    expect(error).toBeInstanceOf(StatusPagesServiceError);
    expect(error).toMatchObject({
      status: 429,
      code: "LimitExceeded",
      details: { quota: { service: "status-pages", code: "pages", value: 1 } },
    });
  });

  it.each(["", ".", ".."])("refuses the id %j before anything is sent", async (bad) => {
    const { server, client } = await statusPages(() => answer("page"));
    const calls = [
      client.getPage(bad),
      client.deleteComponent("pg_1", bad),
      client.startMaintenance("pg_1", bad),
      client.getMetricPoints("pg_1", bad),
      client.listCheckResults("pg_1", bad),
    ];
    for (const refused of calls) await expect(refused).rejects.toBeInstanceOf(StatusPagesError);
    expect(server.requests).toEqual([]);
  });

  it("calls the default host unless the option or the environment names another", async () => {
    vi.stubEnv("VIGRISE_ENDPOINT_URL", "");
    vi.stubEnv("VIGRISE_ENDPOINT_URL_STATUS_PAGES", "");
    const asked: string[] = [];
    vi.stubGlobal("fetch", async (input: string | URL | Request) => {
      asked.push(input instanceof Request ? input.url : String(input));
      return Response.json(vectors.objects.page);
    });
    await new StatusPagesClient({ credentials }).getPage("pg_1");
    vi.stubEnv("VIGRISE_ENDPOINT_URL_STATUS_PAGES", "https://own.test/");
    await new StatusPagesClient({ credentials }).getPage("pg_1");
    await new StatusPagesClient({ endpoint: "https://given.test", credentials }).getPage("pg_1");
    vi.unstubAllGlobals();
    expect(asked).toEqual([
      "https://status-pages-api.vigrise.com/v1/pages/pg_1",
      "https://own.test/v1/pages/pg_1",
      "https://given.test/v1/pages/pg_1",
    ]);
  });
});
