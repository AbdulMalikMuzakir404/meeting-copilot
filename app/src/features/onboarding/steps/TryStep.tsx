import { useState } from "react";
import { send } from "../../../services/engine";
import { t, type Lang } from "../../../shared/i18n";
import { keyLabel, type AppSettings } from "../../../shared/config";
import type { EngineSession } from "../../../state/useEngineSession";
import { AnswerText } from "../../overlay/AnswerText";

export function TryStep({ lang, s, session }: { lang: Lang; s: AppSettings; session: EngineSession }) {
  const [text, setText] = useState("");
  const busy = session.status.state === "processing" || session.status.state === "learning";
  const ask = () => { if (text.trim()) send("ask", { text, attachments: [] }); };
  return (
    <>
      <p className="ob-lead">{t(lang, "obTryBody")}</p>
      <div className="ob-try">
        <input className="input" value={text} placeholder={t(lang, "composer")} onChange={(e) => setText(e.target.value)}
               onKeyDown={(e) => e.key === "Enter" && ask()} />
        <button className="btn primary" disabled={!text.trim() || busy} onClick={ask}>{t(lang, "send")}</button>
      </div>
      {(session.answer || busy) && (
        <div className="ob-answer answer-scroll">{session.answer ? <AnswerText text={session.answer} /> : <span className="muted">…</span>}</div>
      )}
      <div className="note">{t(lang, "obTryTip", { key: keyLabel(s.hold_key) })}</div>
    </>
  );
}
