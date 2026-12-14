import { Check, LoaderCircle } from "lucide-react";
import { t } from "../../../shared/i18n";
import { ERROR_INFO } from "../../../shared/errors";
import type { AppSettings } from "../../../shared/config";
import type { EngineSession } from "../../../state/useEngineSession";
import { AiSection } from "../../settings/sections/AiSection";
import type { SectionProps } from "../../settings/sections/types";

type Props = SectionProps & { session: EngineSession; onSave: (s: AppSettings) => Promise<void> };

export function ConnectAiStep({ session, onSave, ...props }: Props) {
  const { lang, s } = props;
  const r = session.aiTestedFor === s.provider ? session.aiTest : null;
  const test = async () => { await onSave(s); await session.testAi(s.provider); };
  return (
    <>
      <p className="ob-lead">{t(lang, "obAiBody")}</p>
      <AiSection {...props} claude={session.claude} />
      <div className="ob-test">
        <button className="btn" disabled={r === "testing"} onClick={test}>
          {r === "testing" ? <><LoaderCircle size={14} className="spin" /> {t(lang, "obTesting")}</> : t(lang, "obTest")}
        </button>
        {r && r !== "testing" && (r.ok
          ? <span className="badge ok"><Check size={12} /> {t(lang, "obTestOk")}</span>
          : <span className="ob-fail"><b>{t(lang, ERROR_INFO[r.code ?? "unknown"].title)}</b> · {t(lang, ERROR_INFO[r.code ?? "unknown"].hint)}</span>)}
      </div>
    </>
  );
}
