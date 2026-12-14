// Meeting recording: Start/Stop, the live transcript, and the result once it is saved.
import { useCallback, useEffect, useRef, useState } from "react";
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
  const recordingPath = useRef<string | null>(null);
  const finishing = useRef(0);  // meetings being summarized right now (one can start while another finishes)

  useEffect(() => {
    const unlisten = onEngineEvent((e) => {
      if (e.event === "transcript")  // "me" lines arrive a few seconds late (echo check): keep time order
        setLines((l) => [...l, { speaker: e.speaker, start: e.start, text: e.text }].sort((a, b) => a.start - b.start).slice(-300));
      if (e.event === "engine_restarted") send("meeting_status").catch(() => {});  // a restarted engine records nothing
      if (e.event === "meetings") setMeetings(e.meetings);
      if (e.event !== "meeting") return;
      if (e.state === "idle") { finishing.current = 0; setState("idle"); return; }
      if (e.state === "recording") {
        setState("recording");
        setStartedAt(e.started ? Date.parse(e.started) : Date.now());  // also right after a window reload
        if (e.path !== recordingPath.current) setLines([]);  // same path = a resync of the running recording
        recordingPath.current = e.path ?? null;
        setResult(null);
      }
      if (e.state === "finalizing") {
        if (e.path) finishing.current += 1;
        else finishing.current = e.count ?? Math.max(finishing.current, 1);  // status after a reload: the engine's count
        setState((s) => (s === "recording" && !e.path ? s : "finalizing"));
      }
      if (e.state === "saved" || e.state === "error") {
        // a recovered or earlier meeting finishing never ends the recording that is running now
        if (!e.recovered) {
          finishing.current = Math.max(0, finishing.current - 1);
          setState((s) => (s === "recording" || finishing.current > 0 ? s : "idle"));
        }
        setResult(e);
      }
    });
    send("meeting_status").catch(() => {});  // e.g. the window was reloaded during a recording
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
