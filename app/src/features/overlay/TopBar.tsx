import { Settings as Gear, ShieldCheck } from "lucide-react";
import { t, type Key, type Lang } from "../../shared/i18n";
import { modelName, providerLabel, TONES, type AppSettings } from "../../shared/config";
import { Select } from "../../shared/ui";
import { ERROR_INFO } from "../../shared/errors";
import type { Status } from "../../state/useEngineSession";
import { sessionTime, type Sessions } from "../../state/useSessions";

export function statusLine(lang: Lang, s: Status) {
  switch (s.state) {
    case "ready": return t(lang, "ready");
    case "recording": return t(lang, "listening");
    case "processing": return t(lang, s.text.startsWith("Transcrib") ? "transcribing" : "answering");
    case "learning": return t(lang, "studying");
    case "idle": return t(lang, "addKnowledge");
    case "error": return s.code ? t(lang, ERROR_INFO[s.code].title) : s.text || t(lang, "problem");
    default: return t(lang, "preparing");
  }
}

type Props = { settings: AppSettings; status: Status; sessions: Sessions; onOpenSettings: () => void; onTone: (tone: string) => void };

const NEW = "__new";

export function TopBar({ settings, status, sessions, onOpenSettings, onTone }: Props) {
  const lang = settings.ui_language;
  const count = (n: number) => (n === 1 ? t(lang, "sessionCountOne") : t(lang, "sessionCount", { n: String(n) }));
  // the active one is labelled by its time (that is what the chip shows); older ones by their first question
  const sessionOptions = [
    { value: NEW, label: `+ ${t(lang, "sessionNew")}` },
    ...sessions.list.map((x) => x.active
      ? { value: x.id, label: `${t(lang, "session")} ${sessionTime(x.started, lang)}`, hint: `${x.title || t(lang, "sessionNow")} · ${count(x.count)}` }
      : { value: x.id, label: x.title || sessionTime(x.started, lang), hint: `${sessionTime(x.started, lang)} · ${count(x.count)}` }),
  ];
  return (
    <header className="topbar" data-tauri-drag-region>
      <div className={`status-pill ${status.state}`} data-tauri-drag-region>
        <span className="dot" />
        <span className="status-text">{statusLine(lang, status)}</span>
      </div>
      <div className="topbar-right">
        {settings.private_overlay && <span className="tag accent"><ShieldCheck size={12} /> {t(lang, "private")}</span>}
        <div className="tone-select">
          <Select compact value={settings.tone} ariaLabel={t(lang, "tone")} onChange={onTone}
                  options={TONES.map((x) => ({ value: x, label: t(lang, `tone_${x}` as Key), hint: t(lang, `toneHint_${x}` as Key) }))} />
        </div>
        <div className="session-select">
          <Select compact value={sessions.activeId} ariaLabel={t(lang, "session")} options={sessionOptions}
                  searchPlaceholder={t(lang, "sessionSearch")}
                  onChange={(v) => (v === NEW ? sessions.newSession() : sessions.view(v))} />
        </div>
        <span className="tag model">
          {providerLabel(settings.provider)} · {modelName(settings.model)} · {t(lang, `effort_${settings.effort}` as never) || settings.effort}
        </span>
        <button className="icon-btn" onClick={onOpenSettings} aria-label={t(lang, "settings")} title={t(lang, "settings")}>
          <Gear size={16} />
        </button>
      </div>
    </header>
  );
}
