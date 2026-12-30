import type { Open } from "../../common/open.js";

/** Only an operator of the service suspends a site; a suspended site can be read and not changed. */
export type SiteState = Open<"active" | "suspended">;
/** What a visitor sees of the captcha. */
export type CaptchaMode = Open<"managed" | "non-interactive" | "invisible">;
/** How much work a captcha asks. */
export type Strictness = Open<"relaxed" | "standard" | "strict">;
/** What a visitor of high risk gets; `refuse` acts in mode `non-interactive` alone. */
export type HighRiskAction = Open<"challenge" | "refuse">;
export type CaptchaType = Open<"background" | "checkbox" | "slider">;
