import { Circle, LoaderCircle, Square } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { clockText, type Meeting } from "../../state/useMeeting";

/** Start / Stop recording the whole meeting (both sides). */
export function RecordButton({ lang, meeting, disabled }: { lang: Lang; meeting: Meeting; disabled: boolean }) {
  if (meeting.state === "finalizing") return (
    <button className="record-btn" disabled><LoaderCircle size={15} className="spin" /> {t(lang, "meetingSaving")}</button>
  );
  if (meeting.state === "recording") return (
    <button className="record-btn on" onClick={meeting.stop} title={t(lang, "meetingStop")}>
      <span className="rec-dot" /> {clockText(meeting.elapsed)} <Square size={13} />
    </button>
  );
  return (
    <button className="record-btn" onClick={meeting.start} disabled={disabled} title={t(lang, "meetingStartTip")}>
      <Circle size={14} /> {t(lang, "meetingStart")}
    </button>
  );
}
