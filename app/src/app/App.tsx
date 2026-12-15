// Composition root: loads settings, owns the engine session and attachments, and shows Overlay, Settings or Onboarding.
// No business logic here: the engine lives in services/ + state/, screens live in features/.
import { useCallback, useEffect, useRef, useState } from "react";
import { onFileDrop } from "../services/native";
import { loadSettings, saveSettings } from "../services/settingsStore";
import { DEFAULTS, type AppSettings } from "../shared/config";
import type { ErrorAction } from "../shared/errors";
import { buildDiagnostics } from "../state/diagnostics";
import { useAttachments } from "../state/useAttachments";
import { useEngineSession } from "../state/useEngineSession";
import { useMeeting } from "../state/useMeeting";
import { usePermissions } from "../state/usePermissions";
import { useSessions } from "../state/useSessions";
import Onboarding, { type StepId } from "../features/onboarding/Onboarding";
import Overlay from "../features/overlay/Overlay";
import SettingsPanel, { type Section } from "../features/settings/SettingsPanel";
import "./styles/tokens.css";
import "./styles/base.css";

type View = { name: "loading" } | { name: "overlay" } | { name: "settings"; section?: Section }
  | { name: "onboarding"; only?: StepId };

export default function App() {
  const [settings, setSettings] = useState<AppSettings>(DEFAULTS);
  const [view, setView] = useState<View>({ name: "loading" });
  const [dropped, setDropped] = useState<string[]>([]);  // dropped while Settings is open → knowledge
  const session = useEngineSession();
  const attachments = useAttachments();
  const permissions = usePermissions();
  const meeting = useMeeting();
  const sessions = useSessions();
  const viewRef = useRef(view);
  viewRef.current = view;
  const started = useRef(false);
  const { apply, clearAnswer, clearShot, engineLog, dismissNotice } = session;

  useEffect(() => {
    if (!started.current) {
      started.current = true;
      loadSettings().then((s) => {
        setSettings(s);
        setView(s.onboarded ? { name: "overlay" } : { name: "onboarding" });
        apply(s);
      });
    }
    const unDrop = onFileDrop((paths) => {
      const v = viewRef.current.name;
      if (v === "settings" || v === "onboarding") setDropped(paths);
      else if (v === "overlay") attachments.add(paths);
    });
    return () => { unDrop.then((f) => f()); };
  }, [apply, attachments.add]);

  const clearAll = useCallback(() => { clearAnswer(); clearShot(); attachments.clear(); sessions.close(); },
                               [clearAnswer, clearShot, attachments.clear, sessions.close]);
  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {  // defaultPrevented: the Esc closed a dropdown (the answer mode list)
      if (ev.key === "Escape" && view.name === "overlay" && !ev.defaultPrevented) clearAll();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view, clearAll]);

  const onSave = async (s: AppSettings, relearn = false, learn?: boolean) => {
    setSettings(s);
    await saveSettings(s);
    await apply(s, relearn, learn);
  };
  const copyDiagnostics = async () => { await navigator.clipboard.writeText(await buildDiagnostics(settings, engineLog)); };
  const onAction = (a: ErrorAction) => {
    if (a === "ai-settings") setView({ name: "settings", section: "ai" });
    else if (a === "knowledge") setView({ name: "settings", section: "knowledge" });
    else if (a === "permissions") setView({ name: "onboarding", only: "permissions" });
    else if (a === "diagnostics") copyDiagnostics().catch(() => {});
    if (a !== "diagnostics") dismissNotice();
  };

  switch (view.name) {
    case "loading": return null;
    case "onboarding":
      return <Onboarding initial={settings} session={session} permissions={permissions} only={view.only}
                         dropped={dropped} onDroppedUsed={() => setDropped([])} onCopyDiagnostics={copyDiagnostics}
                         onSave={onSave} onDone={() => setView({ name: "overlay" })} />;
    case "settings":
      return <SettingsPanel initial={settings} claude={session.claude} knowledgeTokens={session.knowledgeTokens}
                            learning={session.status.state === "learning"} skills={session.skills} meeting={meeting} dropped={dropped} onDroppedUsed={() => setDropped([])} onClose={() => setView({ name: "overlay" })}
                            onSave={onSave} startSection={view.section} onCopyDiagnostics={copyDiagnostics}
                            onRunSetup={() => setView({ name: "onboarding" })} />;
    default:
      return <Overlay settings={settings} session={session} attachments={attachments} permissionsMissing={permissions.missing}
                      meeting={meeting} sessions={sessions} onOpenSettings={() => setView({ name: "settings" })} onAction={onAction}
                      onTone={(tone) => onSave({ ...settings, tone }, false, false)} />;
  }
}
