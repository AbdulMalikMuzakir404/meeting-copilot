import { useState } from "react";
import { Check, ClipboardCopy, FolderOpen, RotateCcw } from "lucide-react";
import { openLogsFolder } from "../../../services/native";
import { t } from "../../../shared/i18n";
import { Field, Segmented, Switch } from "../../../shared/ui";
import type { SectionProps } from "./types";

type Props = SectionProps & { onCopyDiagnostics: () => Promise<void>; onRunSetup: () => void };

export function GeneralSection({ lang, s, set, onCopyDiagnostics, onRunSetup }: Props) {
  const [copied, setCopied] = useState(false);
  const copy = async () => { await onCopyDiagnostics(); setCopied(true); setTimeout(() => setCopied(false), 2000); };
  return (
    <>
      <Field title={t(lang, "appLanguage")} desc={t(lang, "appLanguageDesc")}>
        <Segmented value={s.ui_language} onChange={(v) => set("ui_language", v)}
                   options={[{ value: "en", label: "English" }, { value: "id", label: "Bahasa Indonesia" }]} />
      </Field>
      <Field title={t(lang, "privateOverlay")} desc={t(lang, "privateOverlayDesc")}
             aside={<Switch checked={s.private_overlay} onChange={(v) => set("private_overlay", v)} label={t(lang, "privateOverlay")} />}>
        <div className="note">{t(lang, "privateOverlayNote")}</div>
      </Field>
      <Field title={t(lang, "support")} desc={t(lang, "supportDesc")}>
        <div className="row">
          <button className="btn sm" onClick={copy}>
            {copied ? <><Check size={13} /> {t(lang, "copied")}</> : <><ClipboardCopy size={13} /> {t(lang, "copyDiagnostics")}</>}
          </button>
          <button className="btn ghost sm" onClick={() => openLogsFolder()}><FolderOpen size={13} /> {t(lang, "openLogs")}</button>
          <button className="btn ghost sm" onClick={onRunSetup}><RotateCcw size={13} /> {t(lang, "runSetup")}</button>
        </div>
      </Field>
    </>
  );
}
