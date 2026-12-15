// Typed client for the Python engine (JSON lines). Commands go through the Rust `engine_send`; events arrive as
// the Tauri event "engine". The event shapes mirror engine/events.py (see ARCHITECTURE.md).
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import type { ErrorCode } from "../shared/errors";

export type EngineState = "starting" | "loading" | "learning" | "ready" | "recording" | "processing" | "error" | "idle";
/** `problem` is set when the file was not sent (unsupported, missing, too_large, unreadable). */
export type Attachment = { name: string; kind: string; problem?: "unsupported" | "missing" | "too_large" | "unreadable" };
export type SessionUsage = { input_tokens: number; output_tokens: number; cache_read_tokens: number; cost_usd: number | null };
export type ClaudeStatus = { installed: boolean; logged_in: boolean; subscription: string | null; email: string | null };
export type { ErrorCode };
export type AiTest = { ok: boolean; code?: ErrorCode; message?: string; reply?: string };

export type EngineEvent =
  | { event: "status"; state: EngineState; text: string }
  | { event: "configured"; settings: Record<string, unknown> }
  | { event: "learned"; cache_dir: string }
  | { event: "knowledge"; files: string[]; tokens: number }
  | ({ event: "claude_status" } & ClaudeStatus)
  | { event: "question"; text: string; turn: number; has_image: boolean; attachments: Attachment[] }
  | { event: "answer_delta"; text: string; turn: number }
  | { event: "answer_done"; text: string; turn: number; session: SessionUsage }
  | { event: "image_attached"; attached: boolean }
  | { event: "screenshot_request" }
  | { event: "warning"; message: string; code?: ErrorCode; kind?: string }
  | { event: "error"; message: string; code?: ErrorCode; cmd: string | null }
  | ({ event: "ai_test" } & AiTest)
  | { event: "diagnostics"; log: string }
  | { event: "engine_restarted" }
  | { event: "skills"; folder: string; skills: SkillInfo[] }
  | ({ event: "meeting" } & MeetingEvent)
  | { event: "transcript"; speaker: "me" | "others"; start: number; text: string }
  | { event: "meetings"; meetings: MeetingInfo[] }
  | { event: "sessions"; sessions: SessionInfo[]; active: string }
  | { event: "session"; session: SessionDetail };
export type MeetingStats = { my_share: number; my_minutes: number; others_minutes: number; words_per_minute: number | null;
  fillers: Record<string, number>; longest_turn_seconds: number };
export type MeetingEvent = { state: "idle" | "recording" | "finalizing" | "saved" | "error"; path?: string; started?: string;
  title?: string; summary?: string; stats?: MeetingStats | Record<string, never>; recovered?: boolean; message?: string;
  count?: number };
export type MeetingInfo = { title: string; started: string | null; duration: number | null; path: string;
  summary: string | null; status: string };
export type SessionInfo = { id: string; started: string; title: string; count: number; meeting: boolean; active: boolean };
export type SessionDetail = { id: string; started: string; title: string; meeting: boolean; qa: { q: string; a: string; at: string }[] };
export type SkillInfo = { name: string; description: string; builtin: boolean; use: "answer" | "meeting" | "user"; enabled: boolean };

export function send(cmd: string, fields: Record<string, unknown> = {}) {
  return invoke("engine_send", { line: JSON.stringify({ cmd, ...fields }) });
}

export function onEngineEvent(handler: (e: EngineEvent) => void) {
  return listen<string>("engine", (msg) => {
    try {
      handler(JSON.parse(msg.payload));
    } catch {
      /* non-JSON line from the engine: ignore */
    }
  });
}
