import { Mic, ScanLine } from "lucide-react";
import { send } from "../../services/engine";
import { t, type Lang } from "../../shared/i18n";
import { keyLabel } from "../../shared/config";
import type { EngineState } from "../../services/engine";

type Props = { lang: Lang; state: EngineState; holdKey: number; shotKey: number; onCapture: () => void };

/** Hold-to-talk button (same as holding the hotkey) and the screen capture button. */
export function ActionBar({ lang, state, holdKey, shotKey, onCapture }: Props) {
  const ready = state === "ready";
  const recording = state === "recording";
  return (
    <div className="actions">
      <button
        className={`hold-btn ${recording ? "recording" : ""}`}
        disabled={!ready && !recording}
        onPointerDown={() => ready && send("press")}
        onPointerUp={() => recording && send("release")}
        onPointerLeave={() => recording && send("release")}
      >
        <Mic size={18} />
        <span>{recording ? t(lang, "releaseToSend") : t(lang, "holdToAsk", { key: keyLabel(holdKey) })}</span>
      </button>
      <button className="capture-btn" onClick={onCapture} disabled={!ready} title={t(lang, "captureTip", { key: keyLabel(shotKey) })}>
        <ScanLine size={17} />
        <span>{t(lang, "capture")}</span>
      </button>
    </div>
  );
}
