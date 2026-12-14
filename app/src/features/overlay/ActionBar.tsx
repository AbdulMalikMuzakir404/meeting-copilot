import { useRef, type ReactNode } from "react";
import { Mic, ScanLine } from "lucide-react";
import { send } from "../../services/engine";
import { t, type Lang } from "../../shared/i18n";
import { keyLabel } from "../../shared/config";
import type { EngineState } from "../../services/engine";

type Props = { lang: Lang; state: EngineState; holdKey: number; shotKey: number; onCapture: () => void; record?: ReactNode };

/** Hold-to-talk button (same as holding the hotkey) and the screen capture button. */
export function ActionBar({ lang, state, holdKey, shotKey, onCapture, record }: Props) {
  const ready = state === "ready" || state === "error";  // after a failed question the engine still listens
  const recording = state === "recording";
  const held = useRef(false);  // a quick click must still send release, even before "recording" comes back
  const down = () => { if (ready) { held.current = true; send("press"); } };
  const up = () => { if (held.current) { held.current = false; send("release"); } };
  return (
    <div className="actions">
      <button
        className={`hold-btn ${recording ? "recording" : ""}`}
        disabled={!ready && !recording}
        onPointerDown={down}
        onPointerUp={up}
        onPointerLeave={up}
        onPointerCancel={up}
      >
        <Mic size={18} />
        <span>{recording ? t(lang, "releaseToSend") : t(lang, "holdToAsk", { key: keyLabel(holdKey) })}</span>
      </button>
      <button className="capture-btn" onClick={onCapture} disabled={!ready} title={t(lang, "captureTip", { key: keyLabel(shotKey) })}>
        <ScanLine size={17} />
        <span>{t(lang, "capture")}</span>
      </button>
      {record}
    </div>
  );
}
