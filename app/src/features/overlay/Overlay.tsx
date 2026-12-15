// The always-on-top meeting overlay: status, question, streamed answer, typed prompt and hold-to-talk.
import { send } from "../../services/engine";
import { pickPaths } from "../../services/native";
import { t } from "../../shared/i18n";
import type { AppSettings } from "../../shared/config";
import type { ErrorAction } from "../../shared/errors";
import type { Attachments } from "../../state/useAttachments";
import type { EngineSession } from "../../state/useEngineSession";
import type { Meeting } from "../../state/useMeeting";
import type { Sessions } from "../../state/useSessions";
import { MeetingNotice } from "./MeetingNotice";
import { RecordButton } from "./RecordButton";
import { SessionDrawer } from "./SessionDrawer";
import { TranscriptDrawer } from "./TranscriptDrawer";
import { ActionBar } from "./ActionBar";
import { AttachmentChips } from "./AttachmentChips";
import { Composer } from "./Composer";
import { NoticeCard, PermissionBanner } from "./NoticeCard";
import { QaCards } from "./QaCards";
import { TopBar } from "./TopBar";
import "./overlay.css";

type Props = {
  settings: AppSettings; session: EngineSession; attachments: Attachments; permissionsMissing: boolean; meeting: Meeting; sessions: Sessions;
  onOpenSettings: () => void; onAction: (a: ErrorAction) => void; onTone: (tone: string) => void;
};

export default function Overlay({ settings, session, attachments, permissionsMissing, meeting, sessions, onOpenSettings, onAction, onTone }: Props) {
  const lang = settings.ui_language;
  const busy = session.status.state === "processing";
  const u = session.usage;
  const meter = u
    ? `${t(lang, "tokens", { n: (u.input_tokens + u.cache_read_tokens + u.output_tokens).toLocaleString() })}`
      + (u.cost_usd != null ? " · $" + u.cost_usd.toFixed(3)
         : settings.provider === "claude_code" ? " · " + t(lang, "subscription") : "")
    : "";

  const submit = async (text: string) => {
    if (!text.trim() && !attachments.files.length && !session.shot) return;
    await send("ask", { text, attachments: attachments.files });
    attachments.clear();
  };

  return (
    <div className="shell">
      <TopBar settings={settings} status={session.status} sessions={sessions} onOpenSettings={onOpenSettings} onTone={onTone} />
      {permissionsMissing && <PermissionBanner lang={lang} onFix={() => onAction("permissions")} />}
      <QaCards lang={lang} asked={session.asked} answer={session.answer} busy={busy} />
      <SessionDrawer lang={lang} sessions={sessions} />
      {settings.live_transcript && meeting.state === "recording" && <TranscriptDrawer lang={lang} lines={meeting.lines} />}
      {meeting.result && <MeetingNotice lang={lang} result={meeting.result} onDismiss={meeting.dismiss} />}
      {session.notice?.code && (
        <NoticeCard lang={lang} notice={session.notice} onAction={onAction} onDismiss={session.dismissNotice} />
      )}
      <AttachmentChips lang={lang} shot={session.shot} files={attachments.files}
                       onClearShot={session.clearShot} onRemove={attachments.remove} />
      <Composer lang={lang} busy={busy} hasAttachments={attachments.files.length > 0 || !!session.shot}
                onSubmit={submit} onPick={async () => attachments.add(await pickPaths(false))} onPasteImage={attachments.paste} />
      <ActionBar lang={lang} state={session.status.state} holdKey={settings.hold_key} shotKey={settings.shot_key}
                 onCapture={session.takeShot}
                 record={<RecordButton lang={lang} meeting={meeting}
                                       disabled={session.status.state !== "ready" && meeting.state === "idle"} />} />
      <footer className="statusbar">
        {meeting.state === "recording" && meeting.elapsed < 10 ? <span className="warn">{t(lang, "consentHint")}</span>
          : session.notice && !session.notice.code ? <span className="warn">{session.notice.message}</span> : <span>{meter}</span>}
        <span>{t(lang, "clearHint")}</span>
      </footer>
    </div>
  );
}
