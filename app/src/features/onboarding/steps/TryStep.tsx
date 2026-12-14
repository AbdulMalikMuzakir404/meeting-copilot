import { useState } from "react";
import { send } from "../../../services/engine";
import { t, type Lang } from "../../../shared/i18n";
import { keyLabel, type AppSettings } from "../../../shared/config";
import type { EngineSession } from "../../../state/useEngineSession";
import { AnswerText } from "../../overlay/AnswerText";
import { statusLine } from "../../overlay/TopBar";

export function TryStep({ lang, s, session }: { lang: Lang; s: AppSettings; session: EngineSession }) {
  const [text, setText] = useState("");
  const state = session.status.state;
  const ready = state === "ready";
  const ask = () => { if (text.trim() && ready) send("ask", { text, attachments: [] }); };
  return (
    <>
      <p className="ob-lead">{t(lang, "obTryBody")}</p>
      <div className="ob-try">
        <input className="input" value={text} placeholder={t(lang, "composer")} onChange={(e) => setText(e.target.value)}
               onKeyDown={(e) => e.key === "Enter" && ask()} />
        <button className="btn primary" disabled={!text.trim() || !ready} onClick={ask}>{t(lang, "send")}</button>
      </div>
      {!ready && state !== "error" && (  // e.g. the speech model downloading on first use, or knowledge being studied
        <div className={`status-pill ${state} ob-status`}><span className="dot" /><span>{statusLine(lang, session.status)}</span></div>
      )}
      {(session.answer || state === "processing") && (
        <div className="ob-answer answer-scroll">{session.answer ? <AnswerText text={session.answer} /> : <span className="muted">…</span>}</div>
      )}
      <div className="note">{t(lang, "obTryTip", { key: keyLabel(s.hold_key) })}</div>
    </>
  );
}
