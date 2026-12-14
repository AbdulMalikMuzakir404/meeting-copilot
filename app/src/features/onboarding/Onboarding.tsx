// First-run setup: welcome → connect AI → permissions (macOS) → knowledge → try it.
// Also reused for a single step (e.g. "Fix permissions" from the overlay) via `only`.
import { useEffect, useRef, useState } from "react";
import { t, type Key } from "../../shared/i18n";
import type { AppSettings } from "../../shared/config";
import type { ErrorAction } from "../../shared/errors";
import type { EngineSession } from "../../state/useEngineSession";
import type { usePermissions } from "../../state/usePermissions";
import { NoticeCard } from "../overlay/NoticeCard";
import { ConnectAiStep } from "./steps/ConnectAiStep";
import { KnowledgeStep } from "./steps/KnowledgeStep";
import { PermissionsStep } from "./steps/PermissionsStep";
import { TryStep } from "./steps/TryStep";
import { WelcomeStep } from "./steps/WelcomeStep";
import "../settings/settings.css";
import "./onboarding.css";

export type StepId = "welcome" | "ai" | "permissions" | "knowledge" | "try";
const TITLES: Record<StepId, Key> = {
  welcome: "obWelcomeTitle", ai: "obAiTitle", permissions: "obPermTitle", knowledge: "obKnowledgeTitle", try: "obTryTitle",
};
const STEP_KEY = "onboarding-step";  // survives the restart that screen-recording permission needs

type Props = {
  initial: AppSettings; session: EngineSession; permissions: ReturnType<typeof usePermissions>; only?: StepId;
  dropped: string[]; onDroppedUsed: () => void; onCopyDiagnostics: () => Promise<void>;
  onSave: (s: AppSettings, relearn?: boolean, learn?: boolean) => Promise<void>; onDone: (s: AppSettings) => void;
};

export default function Onboarding({ initial, session, permissions, only, dropped, onDroppedUsed, onCopyDiagnostics,
                                     onSave, onDone }: Props) {
  const [s, setS] = useState(initial);
  const steps: StepId[] = only ? [only]
    : ["welcome", "ai", ...(permissions.perms?.needed === false ? [] : ["permissions" as const]), "knowledge", "try"];
  // The current step is kept by name: the list can change once permissions load (no permissions step on Windows).
  const [current, setCurrent] = useState<StepId>(() => {
    if (only) return only;
    if (initial.onboarded) return "welcome";  // resume only an unfinished first run (e.g. after the permission restart)
    try { return (localStorage.getItem(STEP_KEY) as StepId) || "welcome"; } catch { return "welcome"; }
  });
  const i = Math.max(0, steps.indexOf(current) >= 0 ? steps.indexOf(current) : steps.indexOf("knowledge"));
  const step = steps[i];
  const setI = (n: number) => setCurrent(steps[Math.max(0, Math.min(n, steps.length - 1))]);
  const lang = s.ui_language;
  const set = <K extends keyof AppSettings>(k: K, v: AppSettings[K]) => setS((x) => ({ ...x, [k]: v }));
  const sectionProps = { lang, s, set, update: setS };

  useEffect(() => {  // resumed at Try (e.g. after relaunching): the engine must study and listen
    if (step === "try" && !only) onSave(s, false, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on the first render
  }, []);

  useEffect(() => {  // files dropped on the Knowledge step become knowledge; elsewhere they are ignored
    if (!dropped.length) return;
    if (step === "knowledge") setS((x) => ({ ...x, knowledge: [...new Set([...x.knowledge, ...dropped])] }));
    onDroppedUsed();
  }, [dropped, onDroppedUsed, step]);

  /** A notice's fix button jumps to the step that fixes it. */
  const onAction = (a: ErrorAction) => {
    const target: StepId | null = a === "ai-settings" ? "ai" : a === "knowledge" ? "knowledge" : a === "permissions" ? "permissions" : null;
    if (a === "diagnostics") onCopyDiagnostics().catch(() => {});
    else if (target && steps.includes(target)) setI(steps.indexOf(target));
    session.dismissNotice();
  };

  useEffect(() => {
    if (only) return;
    try { localStorage.setItem(STEP_KEY, step); } catch { /* storage unavailable: start from the top next time */ }
  }, [only, step]);

  const finish = async () => {
    const done = only ? s : { ...s, onboarded: true };
    try { localStorage.removeItem(STEP_KEY); } catch { /* nothing to clean */ }
    await onSave(done);
    onDone(done);
  };
  const [busy, setBusy] = useState(false);
  const running = useRef(false);  // a ref, not state: a double-click arrives before React re-renders
  const next = async () => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      // AI step: configure only (fast connection test). Knowledge → Try: study and load speech, also with no
      // documents, so the Try step can answer; capture starts now, after the permissions step.
      if (step === "ai") await onSave(s);
      if (step === "knowledge") await onSave(s, false, true);
      if (i >= steps.length - 1) return await finish();
      setI(i + 1);
    } finally {
      running.current = false;
      setBusy(false);
    }
  };

  return (
    <div className="ob-shell">
      <div className="ob-head" data-tauri-drag-region>
        {steps.length > 1 && (
          <>
            <div className="ob-dots">{steps.map((id, n) => <span key={id} className={n <= i ? "on" : ""} />)}</div>
            <span className="muted ob-count">{t(lang, "obStep", { n: i + 1, total: steps.length })}</span>
          </>
        )}
      </div>
      <main className="ob-body">
        <h1>{t(lang, TITLES[step])}</h1>
        {step === "welcome" && <WelcomeStep lang={lang} />}
        {step === "ai" && <ConnectAiStep {...sectionProps} session={session} onSave={onSave} />}
        {step === "permissions" && <PermissionsStep lang={lang} permissions={permissions} />}
        {step === "knowledge" && <KnowledgeStep {...sectionProps} session={session} onSave={onSave} />}
        {step === "try" && <TryStep lang={lang} s={s} session={session} />}
        {(step === "knowledge" || step === "try") && session.notice?.code && (
          <NoticeCard lang={lang} notice={session.notice} onAction={onAction} onDismiss={session.dismissNotice} />
        )}
      </main>
      <footer className="ob-foot">
        {i > 0 ? <button className="btn ghost" onClick={() => setI(i - 1)}>{t(lang, "obBack")}</button> : <span />}
        <div className="row">
          {(step === "ai" || step === "permissions" || step === "knowledge") && !only && (
            <button className="btn ghost" onClick={async () => {
              if (step === "knowledge") await onSave(s, false, true);  // the Try step still needs a ready engine
              setI(i + 1);
            }}>{t(lang, "obSkip")}</button>
          )}
          <button className="btn primary" disabled={busy || (step === "ai" && !aiReady(s, session))}
                  onClick={(e) => e.detail <= 1 && next()}>  {/* the 2nd click of a double-click must not skip a step */}
            {t(lang, step === "welcome" ? "obStart" : i >= steps.length - 1 ? "obFinish" : "obNext")}
          </button>
        </div>
      </footer>
    </div>
  );
}

/** "Next" on the AI step needs a passing connection test for the provider currently selected. */
function aiReady(s: AppSettings, session: EngineSession) {
  const r = session.aiTest;
  return typeof r === "object" && r?.ok === true && session.aiTestedFor === s.provider;
}
