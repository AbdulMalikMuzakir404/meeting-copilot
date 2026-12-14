// Everything the UI shows about the running engine: status, the current question and streamed answer,
// usage, Claude login state, knowledge size, warnings and the pending screenshot.
import { useCallback, useEffect, useRef, useState } from "react";
import { onEngineEvent, send, type Attachment, type ClaudeStatus, type EngineState, type SessionUsage } from "../services/engine";
import { captureScreen, secretGet, setPrivate } from "../services/native";
import { engineSettings, type AppSettings } from "../shared/config";

export type Status = { state: EngineState; text: string };
export type Asked = { text: string; attachments: Attachment[] };

export function useEngineSession() {
  const [status, setStatus] = useState<Status>({ state: "loading", text: "" });
  const [asked, setAsked] = useState<Asked | null>(null);
  const [answer, setAnswer] = useState("");
  const [shot, setShot] = useState<string | null>(null);
  const [warning, setWarning] = useState("");
  const [usage, setUsage] = useState<SessionUsage | null>(null);
  const [claude, setClaude] = useState<ClaudeStatus | null>(null);
  const [knowledgeTokens, setKnowledgeTokens] = useState<number | null>(null);
  const turn = useRef(0);

  /** Push settings + keys to the engine, then (re)learn the knowledge. */
  const apply = useCallback(async (s: AppSettings, relearn = false) => {
    setPrivate(s.private_overlay).catch(() => {});
    const keys = { anthropic: (await secretGet("anthropic").catch(() => null)) ?? "",
                   openai: (await secretGet("openai").catch(() => null)) ?? "" };
    await send("configure", { settings: engineSettings(s), keys });
    await send("claude_status");
    if (s.knowledge.length) await send("learn", { relearn });
    else setStatus({ state: "idle", text: "" });
  }, []);

  const takeShot = useCallback(async () => {
    try {
      const path = await captureScreen();
      setShot(path);
      await send("attach_image", { path });
    } catch (e) {
      setWarning(String(e));
    }
  }, []);

  const clearShot = useCallback(() => { setShot(null); send("clear_image"); }, []);
  const clearAnswer = useCallback(() => { setAsked(null); setAnswer(""); }, []);

  useEffect(() => {
    const unlisten = onEngineEvent((e) => {
      switch (e.event) {
        case "status": setStatus({ state: e.state, text: e.text }); if (e.state === "ready") setWarning(""); break;
        case "question":
          turn.current = e.turn;
          setAsked({ text: e.text, attachments: e.attachments ?? [] });
          setAnswer("");
          setShot(null);
          break;
        case "answer_delta": if (e.turn === turn.current) setAnswer((a) => a + e.text); break;
        case "answer_done": if (e.turn === turn.current) { setAnswer(e.text); setUsage(e.session); } break;
        case "image_attached": if (!e.attached) setShot(null); break;
        case "screenshot_request": takeShot(); break;
        case "claude_status": setClaude(e); break;
        case "knowledge": setKnowledgeTokens(e.tokens); break;
        case "warning": case "error": setWarning(e.message); break;
      }
    });
    return () => { unlisten.then((f) => f()); };
  }, [takeShot]);

  return { status, asked, answer, shot, warning, usage, claude, knowledgeTokens, apply, takeShot, clearShot, clearAnswer };
}

export type EngineSession = ReturnType<typeof useEngineSession>;
