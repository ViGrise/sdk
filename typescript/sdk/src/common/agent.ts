import { VERSION } from "./version.js";

const USER_AGENT = `vigrise-sdk-typescript/${VERSION}`;

/** Whether this runtime may name itself: a browser sends its own agent, and a script must not replace it. */
function mayName(): boolean {
  const runtime = globalThis as { process?: { versions?: { node?: string } }; window?: unknown };
  return runtime.process?.versions?.node !== undefined && runtime.window === undefined;
}

/** The headers of a request with the name of the SDK, unless the caller gave a name or the runtime is a browser. */
export function withUserAgent(init?: HeadersInit): Headers {
  const headers = new Headers(init);
  if (mayName() && !headers.has("user-agent")) headers.set("user-agent", USER_AGENT);
  return headers;
}
