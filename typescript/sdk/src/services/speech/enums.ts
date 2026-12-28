import type { Open } from "../../common/open.js";

export type { Open };

export type AudioFormat = Open<"wav" | "pcm" | "mp3" | "opus">;
export type GenerationSource = Open<"sync" | "stream" | "job">;
export type GenerationStatus = Open<"complete" | "incomplete">;
export type JobStatus = Open<"queued" | "running" | "succeeded" | "failed" | "cancelled">;
export type VoiceType = Open<"system" | "cloned">;
export type Relationship = "self" | "authorized";
