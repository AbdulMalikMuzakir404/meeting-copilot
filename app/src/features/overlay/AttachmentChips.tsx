import { convertFileSrc } from "@tauri-apps/api/core";
import { X } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { baseName, fileKind } from "../../shared/config";
import { KindIcon } from "./KindIcon";

type Props = { lang: Lang; shot: string | null; files: string[]; onClearShot: () => void; onRemove: (path: string) => void };

export function AttachmentChips({ lang, shot, files, onClearShot, onRemove }: Props) {
  if (!shot && !files.length) return null;
  return (
    <div className="chips">
      {shot && (
        <span className="chip">
          <img src={convertFileSrc(shot)} alt="" />{t(lang, "screenshot")}
          <button aria-label="remove" onClick={onClearShot}><X size={13} /></button>
        </span>
      )}
      {files.map((f) => (
        <span key={f} className="chip" title={f}>
          {fileKind(f) === "image" ? <img src={convertFileSrc(f)} alt="" /> : <KindIcon kind={fileKind(f)} />}
          <span className="chip-name">{baseName(f)}</span>
          <button aria-label="remove" onClick={() => onRemove(f)}><X size={13} /></button>
        </span>
      ))}
    </div>
  );
}
