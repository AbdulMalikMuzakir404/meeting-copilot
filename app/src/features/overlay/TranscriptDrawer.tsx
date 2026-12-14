import { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { clockText, type Line } from "../../state/useMeeting";

/** The live transcript while recording: "Me" / "Others" lines, newest at the bottom. */
export function TranscriptDrawer({ lang, lines }: { lang: Lang; lines: Line[] }) {
  const [open, setOpen] = useState(true);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [lines, open]);
  return (
    <section className={`transcript ${open ? "open" : ""}`}>
      <button className="transcript-head" onClick={() => setOpen(!open)}>
        <span className="eyebrow">{t(lang, "liveTranscript")}</span>
        {open ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
      </button>
      {open && (
        <div className="transcript-body">
          {lines.length === 0 && <div className="muted">{t(lang, "transcriptWaiting")}</div>}
          {lines.map((l, i) => (
            <p key={i} className={`tline ${l.speaker}`}>
              <span className="tmeta">{clockText(Math.floor(l.start))} · {t(lang, l.speaker === "me" ? "speakerMe" : "speakerOthers")}</span>
              {l.text}
            </p>
          ))}
          <div ref={end} />
        </div>
      )}
    </section>
  );
}
