import type { Open } from "../../common/open.js";

export type ComponentStatus = Open<
  "operational" | "degraded" | "partial_outage" | "major_outage" | "maintenance" | "no_data"
>;
export type StatusSource = Open<"person" | "maintenance" | "monitor" | "provider" | "default">;
export type Impact = Open<"none" | "minor" | "major" | "critical">;
export type IncidentState = Open<"investigating" | "identified" | "monitoring" | "resolved">;
export type IncidentFilter = "open" | "resolved";
export type UpdateAuthor = Open<"person" | "monitor">;
export type MaintenanceState = Open<"scheduled" | "in_progress" | "completed" | "cancelled">;
export type PageState = Open<"draft" | "published" | "suspended">;
export type Visibility = Open<"public" | "private">;
export type Language = Open<"en" | "vi">;
export type Channel = Open<"email" | "webhook" | "slack" | "teams">;
export type SubscriberState = Open<"pending" | "confirmed" | "unsubscribed">;
export type DomainState = Open<"pending" | "active" | "failing" | "stopped">;
export type DomainProblem = Open<
  "no_record" | "wrong_target" | "proxied" | "lookup_failed" | "certificate" | "provider"
>;
export type MetricSource = Open<"monitor" | "custom">;
export type MonitorMethod = Open<"GET" | "HEAD">;
export type PausedReason = Open<"limit">;
export type CheckError = Open<
  "dns" | "connect" | "tls" | "timeout" | "status" | "body" | "refused_address" | "redirects"
>;
