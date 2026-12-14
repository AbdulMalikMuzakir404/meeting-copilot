import { Settings as Gear, ShieldCheck } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { modelName, providerLabel, type AppSettings } from "../../shared/config";
import type { Status } from "../../state/useEngineSession";

function statusLine(lang: Lang, s: Status) {
  switch (s.state) {
    case "ready": return t(lang, "ready");
    case "recording": return t(lang, "listening");
    case "processing": return t(lang, s.text.startsWith("Transcrib") ? "transcribing" : "answering");
    case "learning": return t(lang, "studying");
    case "idle": return t(lang, "addKnowledge");
    case "error": return s.text || t(lang, "problem");
    default: return t(lang, "preparing");
  }
}

export function TopBar({ settings, status, onOpenSettings }: { settings: AppSettings; status: Status; onOpenSettings: () => void }) {
  const lang = settings.ui_language;
  return (
    <header className="topbar" data-tauri-drag-region>
      <div className={`status-pill ${status.state}`} data-tauri-drag-region>
        <span className="dot" />
        <span className="status-text">{statusLine(lang, status)}</span>
      </div>
      <div className="topbar-right">
        {settings.private_overlay && <span className="tag accent"><ShieldCheck size={12} /> {t(lang, "private")}</span>}
        <span className="tag">
          {providerLabel(settings.provider)} · {modelName(settings.model)} · {t(lang, `effort_${settings.effort}` as never) || settings.effort}
        </span>
        <button className="icon-btn" onClick={onOpenSettings} aria-label={t(lang, "settings")} title={t(lang, "settings")}>
          <Gear size={16} />
        </button>
      </div>
    </header>
  );
}
