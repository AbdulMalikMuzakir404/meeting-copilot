import { useEffect, useState } from "react";
import { Mic, Play, Trash2, X } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { sessionTime, type Sessions } from "../../state/useSessions";
import { AnswerText } from "./AnswerText";

/** One session's questions and answers, read back inside the overlay; an older one can be continued. */
export function SessionDrawer({ lang, sessions }: { lang: Lang; sessions: Sessions }) {
  const s = sessions.viewing;
  const [confirm, setConfirm] = useState(false);
  useEffect(() => setConfirm(false), [s?.id]);
  if (!s) return null;
  const active = s.id === sessions.activeId;
  return (
    <section className="transcript open session-drawer" aria-label={t(lang, "session")}>
      <div className="transcript-head">
        <span className="eyebrow session-title">
          {s.meeting && <Mic size={11} />}{sessionTime(s.started, lang)} · {s.title || t(lang, "sessionNow")}
        </span>
        <button className="icon-btn" onClick={sessions.close} aria-label={t(lang, "close")} title={t(lang, "close")}><X size={14} /></button>
      </div>
      <div className="transcript-body session-body">
        {s.qa.length === 0 && <div className="muted">{t(lang, "sessionEmpty")}</div>}
        {s.qa.map((x, i) => (
          <div key={i} className="session-qa">
            <div className="session-q">{x.q}</div>
            <div className="session-a"><AnswerText text={x.a} /></div>
          </div>
        ))}
      </div>
      <div className="session-actions">
        {!active && <button className="btn sm" onClick={() => sessions.resume(s.id)}><Play size={12} /> {t(lang, "sessionContinue")}</button>}
        {s.qa.length > 0 && (
          <button className={`btn sm ghost ${confirm ? "danger" : ""}`}
                  onClick={() => (confirm ? sessions.remove(s.id) : setConfirm(true))}>
            <Trash2 size={12} /> {t(lang, confirm ? "sessionDeleteConfirm" : "sessionDelete")}
          </button>
        )}
      </div>
    </section>
  );
}
