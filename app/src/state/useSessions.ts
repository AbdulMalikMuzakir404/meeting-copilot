// Conversation sessions (one per meeting): the list for the top-bar chip and the one opened in the drawer.
import { useCallback, useEffect, useRef, useState } from "react";
import { onEngineEvent, send, type SessionDetail, type SessionInfo } from "../services/engine";

export function useSessions() {
  const [list, setList] = useState<SessionInfo[]>([]);
  const [activeId, setActiveId] = useState("");
  const [viewing, setViewing] = useState<SessionDetail | null>(null);
  const viewingRef = useRef(viewing);
  viewingRef.current = viewing;
  const wanted = useRef<string | null>(null);  // the session the user opened: late replies for others are ignored

  useEffect(() => {
    const unlisten = onEngineEvent((e) => {
      if (e.event === "engine_restarted") send("sessions_list").catch(() => {});
      if (e.event === "session" && e.session.id === wanted.current) setViewing(e.session);
      if (e.event !== "sessions") return;
      setList(e.sessions);
      setActiveId(e.active);
      // the open session changed (a new answer, or it was deleted): refresh or close it
      const v = viewingRef.current;
      const now = v && e.sessions.find((s) => s.id === v.id);
      if (v && !now) { wanted.current = null; setViewing(null); }
      else if (v && now && now.count !== v.qa.length) send("session_get", { id: v.id }).catch(() => {});
    });
    send("sessions_list").catch(() => {});
    return () => { unlisten.then((f) => f()); };
  }, []);

  const view = useCallback((id: string) => { wanted.current = id; return send("session_get", { id }); }, []);
  const close = useCallback(() => { wanted.current = null; setViewing(null); }, []);
  const newSession = useCallback(() => { close(); return send("session_new"); }, [close]);
  const resume = useCallback((id: string) => send("session_resume", { id }), []);
  const remove = useCallback((id: string) => send("session_delete", { id }), []);
  return { list, activeId, viewing, view, close, newSession, resume, remove };
}

export type Sessions = ReturnType<typeof useSessions>;

/** "14.02" today, "15 Dec 09.21" on other days. */
export function sessionTime(iso: string, lang: string) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const time = d.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit", hour12: false }).replace(":", ".");
  return d.toDateString() === new Date().toDateString() ? time
    : `${d.toLocaleDateString(lang, { day: "numeric", month: "short" })} ${time}`;
}
