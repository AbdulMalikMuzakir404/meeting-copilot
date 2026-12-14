// First-run setup: welcome → connect AI → permissions (macOS) → knowledge → try it.
// Also reused for a single step (e.g. "Fix permissions" from the overlay) via `only`.
import { useEffect, useState } from "react";
import { t, type Key } from "../../shared/i18n";
import type { AppSettings } from "../../shared/config";
import type { EngineSession } from "../../state/useEngineSession";
import type { usePermissions } from "../../state/usePermissions";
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
  onSave: (s: AppSettings, relearn?: boolean) => Promise<void>; onDone: (s: AppSettings) => void;
};

export default function Onboarding({ initial, session, permissions, only, onSave, onDone }: Props) {
  const [s, setS] = useState(initial);
  const steps: StepId[] = only ? [only]
    : ["welcome", "ai", ...(permissions.perms?.needed === false ? [] : ["permissions" as const]), "knowledge", "try"];
  const [i, setI] = useState(() => {
    if (only) return 0;
    try { return Math.max(0, steps.indexOf(localStorage.getItem(STEP_KEY) as StepId)); } catch { return 0; }
  });
  const step = steps[Math.min(i, steps.length - 1)];
  const lang = s.ui_language;
  const set = <K extends keyof AppSettings>(k: K, v: AppSettings[K]) => setS((x) => ({ ...x, [k]: v }));
  const sectionProps = { lang, s, set, update: setS };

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
  const next = async () => {
    if (step === "knowledge" || step === "ai") await onSave(s);  // configure the engine / start studying
    if (i >= steps.length - 1) return finish();
    setI(i + 1);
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
      </main>
      <footer className="ob-foot">
        {i > 0 ? <button className="btn ghost" onClick={() => setI(i - 1)}>{t(lang, "obBack")}</button> : <span />}
        <div className="row">
          {(step === "ai" || step === "permissions" || step === "knowledge") && !only && (
            <button className="btn ghost" onClick={() => setI(i + 1)}>{t(lang, "obSkip")}</button>
          )}
          <button className="btn primary" disabled={step === "ai" && !aiReady(s, session)} onClick={next}>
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
