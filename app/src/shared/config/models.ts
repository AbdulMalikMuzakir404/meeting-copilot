// AI models offered per provider. To add a provider: add it here and in engine/ai/registry.py.
import type { Provider } from "./settings";

type Model = { id: string; name: string; note: { en: string; id: string } };

const CLAUDE_MODELS: Model[] = [
  { id: "claude-fable-5-2", name: "Claude Fable 5.2", note: { en: "Most natural · slow (~12 s)", id: "Paling natural · lambat (~12 dtk)" } },
  { id: "claude-opus-5-5", name: "Claude Opus 5.5", note: { en: "Most capable", id: "Paling pintar" } },
  { id: "claude-sonnet-5-5", name: "Claude Sonnet 5.5", note: { en: "Balanced", id: "Seimbang" } },
  { id: "claude-haiku-5-5", name: "Claude Haiku 5.5", note: { en: "Fastest", id: "Paling cepat" } },
];

// Live answers are fastest on Sonnet; keep it first so a new provider choice defaults to it.
const LIVE_ORDER = (m: Model[]) => [m[2], m[1], m[3], m[0]];
export const MODELS: Record<Provider, Model[]> = {
  claude_code: LIVE_ORDER(CLAUDE_MODELS),
  anthropic: LIVE_ORDER(CLAUDE_MODELS),
  openai: [{ id: "gpt-6.1-sol", name: "GPT-6.1 Sol", note: { en: "OpenAI default", id: "Default OpenAI" } }],
};

export const modelName = (id: string) =>
  Object.values(MODELS).flat().find((m) => m.id === id)?.name.replace(/^Claude /, "") ?? id;

export const EFFORTS = ["low", "medium", "high", "max"] as const;
/** Answer modes: how answers sound (the engine's prompts.TONES); length stays with EFFORTS. */
export const TONES = ["normal", "formal", "informal", "technical", "simple", "pitch", "interview"] as const;

export const providerLabel = (p: Provider) => ({ claude_code: "Claude Code", anthropic: "Anthropic", openai: "OpenAI" })[p];
