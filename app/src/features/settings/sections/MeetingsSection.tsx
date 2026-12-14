import { useEffect } from "react";
import { FileText, FolderOpen } from "lucide-react";
import { openMeeting, pickPaths } from "../../../services/native";
import { t } from "../../../shared/i18n";
import { Field, Switch } from "../../../shared/ui";
import { clockText, type Meeting } from "../../../state/useMeeting";
import type { SectionProps } from "./types";

type Props = SectionProps & { meeting: Meeting };

/** Where meetings are saved, which extras run, and the history. */
export function MeetingsSection({ lang, s, set, meeting }: Props) {
  const { refresh } = meeting;
  useEffect(() => { refresh(); }, [refresh]);
  const choose = async () => { const [dir] = await pickPaths(true); if (dir) set("meetings_folder", dir); };
  const toggles: { key: "save_audio" | "live_transcript" | "meeting_memory" | "follow_up" | "speaking_coach"; title: string; desc: string }[] = [
    { key: "save_audio", title: t(lang, "optAudio"), desc: t(lang, "optAudioDesc") },
    { key: "live_transcript", title: t(lang, "optLive"), desc: t(lang, "optLiveDesc") },
    { key: "meeting_memory", title: t(lang, "optMemory"), desc: t(lang, "optMemoryDesc") },
    { key: "follow_up", title: t(lang, "optFollowUp"), desc: t(lang, "optFollowUpDesc") },
    { key: "speaking_coach", title: t(lang, "optCoach"), desc: t(lang, "optCoachDesc") },
  ];
  return (
    <>
      <div className="field-desc block">{t(lang, "meetingsDesc")}</div>
      <Field title={t(lang, "meetingsFolder")} desc={s.meetings_folder || "~/Documents/Meeting Copilot"}>
        <div className="row"><button className="btn sm" onClick={choose}><FolderOpen size={13} /> {t(lang, "chooseFolder")}</button></div>
      </Field>
      {toggles.map(({ key, title, desc }) => (
        <Field key={key} title={title} desc={desc} aside={<Switch checked={s[key]} onChange={(v) => set(key, v)} label={title} />} />
      ))}
      <Field title={t(lang, "meetingHistory")}>
        {meeting.meetings.length === 0 ? <div className="muted">{t(lang, "noMeetings")}</div> : (
          <ul className="skill-list">
            {meeting.meetings.map((m) => (
              <li key={m.path}>
                <div className="skill-text">
                  <div className="file-name">{m.title}</div>
                  <div className="field-desc">{(m.started ?? "").replace("T", " ").slice(0, 16)}{m.duration ? ` · ${clockText(m.duration)}` : ""}</div>
                </div>
                {m.summary && <button className="icon-btn" aria-label={t(lang, "openSummary")} title={t(lang, "openSummary")}
                                      onClick={() => openMeeting(m.summary!)}><FileText size={15} /></button>}
                <button className="icon-btn" aria-label={t(lang, "openFolder")} title={t(lang, "openFolder")}
                        onClick={() => openMeeting(m.path)}><FolderOpen size={15} /></button>
              </li>
            ))}
          </ul>
        )}
      </Field>
    </>
  );
}
