// Meeting recording: Start/Stop, the live transcript, and the result once it is saved.
import { useCallback, useEffect, useState } from "react";
import { onEngineEvent, send, type MeetingEvent, type MeetingInfo } from "../services/engine";

export type Line = { speaker: "me" | "others"; start: number; text: string };
export type MeetingState = "idle" | "recording" | "finalizing";

export function useMeeting() {
  const [state, setState] = useState<MeetingState>("idle");
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [result, setResult] = useState<MeetingEvent | null>(null);  // saved or error
  const [meetings, setMeetings] = useState<MeetingInfo[]>([]);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const unlisten = onEngineEvent((e) => {
      if (e.event === "transcript") setLines((l) => [...l, { speaker: e.speaker, start: e.start, text: e.text }].slice(-300));
      if (e.event === "meetings") setMeetings(e.meetings);
      if (e.event !== "meeting") return;
      if (e.state === "recording") { setState("recording"); setStartedAt(Date.now()); setLines([]); setResult(null); }
      if (e.state === "finalizing") setState("finalizing");
      if (e.state === "saved" || e.state === "error") {
        if (!e.recovered || e.state === "error") setState("idle");
        setResult(e);
      }
    });
    return () => { unlisten.then((f) => f()); };
  }, []);

  useEffect(() => {  // the timer
    if (state !== "recording") return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [state]);

  const start = useCallback(() => send("meeting_start"), []);
  const stop = useCallback(() => send("meeting_stop"), []);
  const refresh = useCallback(() => send("meetings_list"), []);
  const dismiss = useCallback(() => setResult(null), []);
  const elapsed = state === "recording" && startedAt ? Math.max(0, Math.floor((now - startedAt) / 1000)) : 0;
  return { state, elapsed, lines, result, meetings, start, stop, refresh, dismiss };
}

export type Meeting = ReturnType<typeof useMeeting>;

export const clockText = (s: number) =>
  (s >= 3600 ? `${Math.floor(s / 3600)}:` : "") + `${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
