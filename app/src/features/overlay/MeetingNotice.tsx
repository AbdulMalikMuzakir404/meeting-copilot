import { CheckCircle2, FileText, FolderOpen, TriangleAlert, X } from "lucide-react";
import { openMeeting, type MeetingEvent } from "../../services/native";
import { t, type Lang } from "../../shared/i18n";

/** After Stop: where the meeting was saved, plus the speaking-coach numbers. */
export function MeetingNotice({ lang, result, onDismiss }: { lang: Lang; result: MeetingEvent; onDismiss: () => void }) {
  if (result.state === "error") return (
    <div className="notice" role="alert">
      <TriangleAlert size={16} className="notice-icon" />
      <div className="notice-text">
        <div className="notice-title">{t(lang, "meetingError")}</div>
        <div className="notice-hint">{t(lang, "meetingErrorHint")}</div>
      </div>
      {result.path && <button className="btn sm" onClick={() => openMeeting(result.path!)}><FolderOpen size={13} /> {t(lang, "openFolder")}</button>}
      <button className="icon-btn" aria-label={t(lang, "actRetry")} onClick={onDismiss}><X size={14} /></button>
    </div>
  );
  const st = result.stats && "my_share" in result.stats ? result.stats : null;
  return (
    <div className="notice saved" role="status">
      <CheckCircle2 size={16} className="notice-icon ok" />
      <div className="notice-text">
        <div className="notice-title">{t(lang, result.recovered ? "meetingRecovered" : "meetingSaved", { title: result.title ?? "" })}</div>
        {st && (
          <div className="notice-hint">
            {t(lang, "coachLine", { share: Math.round(st.my_share * 100), wpm: st.words_per_minute ?? "–", longest: st.longest_turn_seconds })}
          </div>
        )}
      </div>
      {result.summary && <button className="btn sm" onClick={() => openMeeting(result.summary!)}><FileText size={13} /> {t(lang, "openSummary")}</button>}
      {result.path && <button className="btn ghost sm" onClick={() => openMeeting(result.path!)}><FolderOpen size={13} /> {t(lang, "openFolder")}</button>}
      <button className="icon-btn" aria-label={t(lang, "actRetry")} onClick={onDismiss}><X size={14} /></button>
    </div>
  );
}
