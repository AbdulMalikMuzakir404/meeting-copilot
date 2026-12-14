import { LoaderCircle, Play, RefreshCw, X } from "lucide-react";
import { pickPaths } from "../../../services/native";
import { t } from "../../../shared/i18n";
import { baseName, dirName, fileKind } from "../../../shared/config";
import { Field, Segmented } from "../../../shared/ui";
import { KindIcon } from "../../overlay/KindIcon";
import type { SectionProps } from "./types";

type Props = SectionProps & { tokens: number | null; saving: boolean; learning: boolean; onStudyAgain: () => void };

export function KnowledgeSection({ lang, s, set, update, tokens, saving, learning, onStudyAgain }: Props) {
  const add = async (directory: boolean) => {
    const paths = await pickPaths(directory);
    update((x) => ({ ...x, knowledge: [...new Set([...x.knowledge, ...paths])] }));
  };
  return (
    <>
      <div className="field-desc block">{t(lang, "knowledgeDesc")}</div>
      <div className="dropzone">
        <span>{t(lang, "dropHere")}</span>
        <div className="row">
          <button className="btn sm" onClick={() => add(false)}>{t(lang, "addFiles")}</button>
          <button className="btn sm" onClick={() => add(true)}>{t(lang, "addFolder")}</button>
        </div>
      </div>
      {s.knowledge.length > 0 && (
        <ul className="file-list">
          {s.knowledge.map((k) => (
            <li key={k} title={k}>
              <span className="file-icon"><KindIcon kind={fileKind(k)} size={15} /></span>
              <div className="file-text">
                <div className="file-name">{baseName(k)}</div>
                <div className="file-path">{dirName(k)}</div>
              </div>
              <button className="icon-btn" aria-label={t(lang, "remove")}
                      onClick={() => set("knowledge", s.knowledge.filter((x) => x !== k))}><X size={14} /></button>
            </li>
          ))}
        </ul>
      )}
      <div className="kn-footer">
        <span className="muted">{tokens ? t(lang, "studied", { n: tokens.toLocaleString() }) : t(lang, "notStudied")}</span>
        {/* locked while studying, so repeated clicks cannot queue more studies */}
        <button className="btn ghost sm" disabled={!s.knowledge.length || saving || learning} onClick={onStudyAgain}>
          {learning ? <><LoaderCircle size={13} className="spin" /> {t(lang, "studyingNow")}</>
            : tokens ? <><RefreshCw size={13} /> {t(lang, "studyAgain")}</> : <><Play size={13} /> {t(lang, "startStudy")}</>}
        </button>
      </div>
      <Field title={t(lang, "answerFrom")} desc={t(lang, "answerFromDesc")}>
        <Segmented value={s.context_mode} onChange={(v) => set("context_mode", v)}
                   options={[{ value: "full", label: t(lang, "fullMaterial") }, { value: "notes", label: t(lang, "notesOnly") }]} />
      </Field>
    </>
  );
}
