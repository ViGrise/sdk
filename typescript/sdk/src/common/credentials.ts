import type { Credentials } from "../auth/types.js";

/** Credentials from the environment, where there is one. */
export function environmentCredentials(): Credentials {
  const env = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env;
  if (env?.VIGRISE_ACCESS_KEY_ID && env.VIGRISE_SECRET_ACCESS_KEY) {
    return {
      accessKeyId: env.VIGRISE_ACCESS_KEY_ID,
      secretAccessKey: env.VIGRISE_SECRET_ACCESS_KEY,
      sessionToken: env.VIGRISE_SESSION_TOKEN,
    };
  }
  throw new Error("no credentials: pass `credentials`, or set VIGRISE_ACCESS_KEY_ID and VIGRISE_SECRET_ACCESS_KEY");
}
