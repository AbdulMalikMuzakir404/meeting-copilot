// The always-on-top meeting overlay: status, question, streamed answer, typed prompt and hold-to-talk.
import { send } from "../../services/engine";
import { pickPaths } from "../../services/native";
import { t } from "../../shared/i18n";
import type { AppSettings } from "../../shared/config";
import type { Attachments } from "../../state/useAttachments";
import type { EngineSession } from "../../state/useEngineSession";
import { ActionBar } from "./ActionBar";
import { AttachmentChips } from "./AttachmentChips";
import { Composer } from "./Composer";
import { QaCards } from "./QaCards";
import { TopBar } from "./TopBar";
import "./overlay.css";

type Props = { settings: AppSettings; session: EngineSession; attachments: Attachments; onOpenSettings: () => void };

export default function Overlay({ settings, session, attachments, onOpenSettings }: Props) {
  const lang = settings.ui_language;
  const busy = session.status.state === "processing";
  const u = session.usage;
  const meter = u
    ? `${t(lang, "tokens", { n: (u.input_tokens + u.cache_read_tokens + u.output_tokens).toLocaleString() })}`
      + ` · ${u.cost_usd == null ? t(lang, "subscription") : "$" + u.cost_usd.toFixed(3)}`
    : "";

  const submit = async (text: string) => {
    if (!text.trim() && !attachments.files.length && !session.shot) return;
    await send("ask", { text, attachments: attachments.files });
    attachments.clear();
  };

  return (
    <div className="shell">
      <TopBar settings={settings} status={session.status} onOpenSettings={onOpenSettings} />
      <QaCards lang={lang} asked={session.asked} answer={session.answer} busy={busy} />
      <AttachmentChips lang={lang} shot={session.shot} files={attachments.files}
                       onClearShot={session.clearShot} onRemove={attachments.remove} />
      <Composer lang={lang} busy={busy} hasAttachments={attachments.files.length > 0 || !!session.shot}
                onSubmit={submit} onPick={async () => attachments.add(await pickPaths(false))} onPasteImage={attachments.paste} />
      <ActionBar lang={lang} state={session.status.state} holdKey={settings.hold_key} shotKey={settings.shot_key}
                 onCapture={session.takeShot} />
      <footer className="statusbar">
        <span className={session.warning ? "warn" : ""}>{session.warning || meter}</span>
        <span>{t(lang, "clearHint")}</span>
      </footer>
    </div>
  );
}
