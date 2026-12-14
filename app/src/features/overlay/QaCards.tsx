import { t, type Lang } from "../../shared/i18n";
import type { Asked } from "../../state/useEngineSession";
import { AnswerText } from "./AnswerText";
import { KindIcon } from "./KindIcon";

export function QaCards({ lang, asked, answer, busy }: { lang: Lang; asked: Asked | null; answer: string; busy: boolean }) {
  return (
    <main className="stage">
      <section className="qa-question">
        <div className="eyebrow">{t(lang, "question")}</div>
        {asked ? (
          <>
            <div className="question-text">{asked.text}</div>
            {asked.attachments.length > 0 && (
              <div className="mini-chips">
                {asked.attachments.map((a, i) => <span key={i} className="mini-chip"><KindIcon kind={a.kind} />{a.name}</span>)}
              </div>
            )}
          </>
        ) : <div className="muted">{t(lang, "noQuestion")}</div>}
      </section>

      <section className="qa-answer">
        {busy && <div className="progress" />}
        <div className="eyebrow">{t(lang, "answer")}</div>
        <div className="answer-scroll">
          {answer ? <AnswerText text={answer} /> : <div className="muted">{t(lang, "emptyAnswer")}</div>}
        </div>
      </section>
    </main>
  );
}
