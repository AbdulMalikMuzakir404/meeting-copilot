// AI models offered per provider. To add a provider: add it here and in engine/ai/registry.py.
import type { Provider } from "./settings";

type Model = { id: string; name: string; note: { en: string; id: string } };

const CLAUDE_MODELS: Model[] = [
  { id: "claude-opus-5-5", name: "Claude Opus 5.5", note: { en: "Most capable", id: "Paling pintar" } },
  { id: "claude-sonnet-5-5", name: "Claude Sonnet 5.5", note: { en: "Balanced", id: "Seimbang" } },
  { id: "claude-haiku-5-5", name: "Claude Haiku 5.5", note: { en: "Fastest", id: "Paling cepat" } },
];

export const MODELS: Record<Provider, Model[]> = {
  claude_code: CLAUDE_MODELS,
  anthropic: CLAUDE_MODELS,
  openai: [{ id: "gpt-6.1-sol", name: "GPT-6.1 Sol", note: { en: "OpenAI default", id: "Default OpenAI" } }],
};

export const modelName = (id: string) =>
  Object.values(MODELS).flat().find((m) => m.id === id)?.name.replace(/^Claude /, "") ?? id;

export const EFFORTS = ["low", "medium", "high", "max"] as const;

export const providerLabel = (p: Provider) => ({ claude_code: "Claude Code", anthropic: "Anthropic", openai: "OpenAI" })[p];
