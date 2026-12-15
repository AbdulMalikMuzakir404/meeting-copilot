// "Copy diagnostics": everything a bug report needs, nothing private (no questions, documents, paths or keys).
import { appInfo, permissionsStatus } from "../services/native";
import type { AppSettings } from "../shared/config";

/** Hide user names in paths and API keys (the engine log is already scrubbed; app.log is not). */
export const scrub = (text: string) => text
  .replace(/(\/Users|\/home|[A-Za-z]:\\Users)[/\\][^/\\\s'"]+/g, "~")
  .replace(/\b(sk-[A-Za-z0-9]{0,8})[A-Za-z0-9_-]{8,}/g, "$1…");

export async function buildDiagnostics(s: AppSettings, engineLog: () => Promise<string>) {
  const [info, perms, log] = await Promise.all([
    appInfo().catch(() => null), permissionsStatus().catch(() => null), engineLog()]);
  return scrub([
    `Meeting Copilot ${info?.version ?? "?"} · ${info?.os ?? "?"} ${info?.arch ?? ""}`,
    `AI: ${s.provider} · ${s.model} · effort ${s.effort} · mode ${s.tone}`,
    `Speech: ${s.stt_backend} · languages ${s.meeting_language} → ${s.answer_language}`,
    `Knowledge: ${s.knowledge.length} item(s) · answer from ${s.context_mode}`,
    perms ? `Permissions: screen ${perms.screen ? "yes" : "NO"} · input ${perms.input ? "yes" : "NO"}` : "Permissions: ?",
    "", "--- engine.log ---", log || "(empty)", "", "--- app.log ---", info?.app_log || "(empty)",
  ].join("\n"));
}
