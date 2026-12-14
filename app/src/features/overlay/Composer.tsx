import { useState } from "react";
import { ArrowUp, Paperclip } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";

type Props = {
  lang: Lang; busy: boolean; hasAttachments: boolean;
  onSubmit: (text: string) => void; onPick: () => void; onPasteImage: (blob: Blob) => void;
};

/** Typed prompt: Enter sends, Shift+Enter is a new line, pasting an image attaches it. */
export function Composer({ lang, busy, hasAttachments, onSubmit, onPick, onPasteImage }: Props) {
  const [text, setText] = useState("");
  const submit = () => {
    if (busy) return;
    onSubmit(text);
    setText("");
  };
  return (
    <div className="composer">
      <textarea
        rows={1}
        value={text}
        placeholder={t(lang, "composer")}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
        onPaste={(e) => {
          const img = [...e.clipboardData.items].find((i) => i.type.startsWith("image/"));
          if (img) { e.preventDefault(); const f = img.getAsFile(); if (f) onPasteImage(f); }
        }}
      />
      <button className="icon-btn" onClick={onPick} aria-label={t(lang, "attach")} title={t(lang, "attach")}><Paperclip size={16} /></button>
      <button className="send-btn" onClick={submit} disabled={busy || (!text.trim() && !hasAttachments)}
              aria-label={t(lang, "send")} title={t(lang, "send")}><ArrowUp size={16} /></button>
    </div>
  );
}
