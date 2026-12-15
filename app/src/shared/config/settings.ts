// The app settings shape and defaults. Engine-relevant fields mirror engine/config.py Settings.
export type Provider = "claude_code" | "anthropic" | "openai";
export type AppSettings = {
  provider: Provider;
  model: string;
  effort: string;
  tone: string;
  meeting_language: string;
  answer_language: string;
  stt_backend: "local" | "openai";
  context_mode: "full" | "notes";
  knowledge: string[];
  claude_path: string;
  disabled_skills: string[];
  advisor: "off" | "study" | "all";
  meetings_folder: string;
  save_audio: boolean;
  live_transcript: boolean;
  meeting_memory: boolean;
  follow_up: boolean;
  speaking_coach: boolean;
  hold_key: number;
  shot_key: number;
  ui_language: "en" | "id";
  private_overlay: boolean;
  onboarded: boolean;
};

/** Public builds (VITE_PUBLIC_BUILD=1) hide the Claude-subscription provider: Anthropic's terms do not allow
 *  third-party apps to offer claude.ai login without approval. Personal builds keep it. */
export const PUBLIC_BUILD = import.meta.env.VITE_PUBLIC_BUILD === "1";

export const DEFAULTS: AppSettings = {
  provider: PUBLIC_BUILD ? "anthropic" : "claude_code",
  model: "claude-opus-5-5",
  effort: "low",
  tone: "normal",
  meeting_language: "auto",
  answer_language: "same",
  stt_backend: "local",
  context_mode: "full",
  knowledge: [],
  claude_path: "",
  disabled_skills: [],
  advisor: "study",
  meetings_folder: "",  // empty = the engine's default (~/Documents/Meeting Copilot)
  save_audio: true,
  live_transcript: true,
  meeting_memory: true,
  follow_up: true,
  speaking_coach: true,
  hold_key: 61,
  shot_key: 54,
  ui_language: "en",
  private_overlay: false,
  onboarded: false,
};

/** What the engine needs (UI-only fields stay in the app). */
export function engineSettings(s: AppSettings) {
  const { ui_language: _ui, private_overlay: _p, onboarded: _o, ...rest } = s;
  return rest;
}
