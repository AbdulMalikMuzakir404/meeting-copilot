// Composition root: loads settings, owns the engine session and attachments, and shows Overlay or Settings.
// No business logic here: the engine lives in services/ + state/, screens live in features/.
import { useCallback, useEffect, useRef, useState } from "react";
import { onFileDrop } from "../services/native";
import { loadSettings, saveSettings } from "../services/settingsStore";
import { DEFAULTS, type AppSettings } from "../shared/config";
import { useAttachments } from "../state/useAttachments";
import { useEngineSession } from "../state/useEngineSession";
import Overlay from "../features/overlay/Overlay";
import SettingsPanel from "../features/settings/SettingsPanel";
import "./styles/tokens.css";
import "./styles/base.css";

export default function App() {
  const [settings, setSettings] = useState<AppSettings>(DEFAULTS);
  const [view, setView] = useState<"overlay" | "settings">("overlay");
  const [dropped, setDropped] = useState<string[]>([]);  // dropped while Settings is open → knowledge
  const session = useEngineSession();
  const attachments = useAttachments();
  const viewRef = useRef(view);
  viewRef.current = view;
  const started = useRef(false);
  const { apply, clearAnswer, clearShot } = session;

  useEffect(() => {
    if (!started.current) {
      started.current = true;
      loadSettings().then((s) => { setSettings(s); apply(s); });
    }
    const unDrop = onFileDrop((paths) => (viewRef.current === "settings" ? setDropped(paths) : attachments.add(paths)));
    return () => { unDrop.then((f) => f()); };
  }, [apply, attachments.add]);

  const clearAll = useCallback(() => { clearAnswer(); clearShot(); attachments.clear(); }, [clearAnswer, clearShot, attachments.clear]);
  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => { if (ev.key === "Escape" && view === "overlay") clearAll(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view, clearAll]);

  const onSave = async (s: AppSettings, relearn = false) => {
    setSettings(s);
    await saveSettings(s);
    await apply(s, relearn);
  };

  return view === "settings" ? (
    <SettingsPanel initial={settings} claude={session.claude} knowledgeTokens={session.knowledgeTokens} dropped={dropped}
                   onDroppedUsed={() => setDropped([])} onClose={() => setView("overlay")} onSave={onSave} />
  ) : (
    <Overlay settings={settings} session={session} attachments={attachments} onOpenSettings={() => setView("settings")} />
  );
}

