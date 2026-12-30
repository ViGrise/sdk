/** Paths, queries and answers of the JSON APIs. */

export type Query = Record<string, string | number | undefined>;

/** A path with the query parameters that have a value. */
export function target(path: string, query: Query | undefined): string {
  const pairs = Object.entries(query ?? {})
    .filter(([, value]) => value !== undefined)
    .map(([name, value]) => `${name}=${encodeURIComponent(String(value))}`);
  return pairs.length ? `${path}?${pairs.join("&")}` : path;
}

export const segment = (value: string) => encodeURIComponent(value);

/** Whether a path has a segment that a URL drops or folds, so that the request would reach another route. */
export function changesRoute(path: string): boolean {
  return path
    .split("/")
    .slice(1)
    .some((part) => part === "" || part === "." || part === "..");
}

/** Drops the keys that were left out; `null` stays and clears the field. */
export function defined(fields: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(fields).filter(([, value]) => value !== undefined));
}

const REDACT = Symbol.for("nodejs.util.inspect.custom");

/** Keeps the one-time secret of an answer out of what Node's `console.log` and `util.inspect` show. */
export function hideSecret<T extends { secret?: string }>(answer: T): T {
  if (answer.secret === undefined) return answer;
  return Object.defineProperty(answer, REDACT, { value: () => ({ ...answer, secret: "<redacted>" }) });
}
