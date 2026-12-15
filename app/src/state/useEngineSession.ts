// Everything the UI shows about the running engine: status, the current question and streamed answer,
// usage, Claude login state, knowledge size, warnings and the pending screenshot.
import { useCallback, useEffect, useRef, useState } from "react";
import { onEngineEvent, send, type AiTest, type Attachment, type ClaudeStatus, type EngineState, type ErrorCode,
         type SessionUsage, type SkillInfo } from "../services/engine";
import { captureScreen, setPrivate } from "../services/native";
import { engineSettings, type AppSettings } from "../shared/config";

/** `code` is set while in the error state when the engine said what kind of error it was. */
export type Status = { state: EngineState; text: string; code?: ErrorCode };
export type Asked = { text: string; attachments: Attachment[] };
/** A warning or error from the engine; `code` (when known) maps to a plain-language explanation. */
export type Notice = { message: string; code?: ErrorCode };

// Problems that need the user, most important first. A warning never replaces a more important one.
const STICKY: ErrorCode[] = ["keychain", "permission", "capture", "microphone", "knowledge_too_large", "knowledge_file",
  "no_knowledge"];
const rank = (c?: ErrorCode) => (c && STICKY.includes(c) ? STICKY.indexOf(c) : STICKY.length);

export function useEngineSession() {
  const [status, setStatus] = useState<Status>({ state: "loading", text: "" });
  const [asked, setAsked] = useState<Asked | null>(null);
  const [answer, setAnswer] = useState("");
  const [shot, setShot] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [aiTest, setAiTest] = useState<AiTest | "testing" | null>(null);
  const [aiTestedFor, setAiTestedFor] = useState("");  // provider the last test was for
  const [usage, setUsage] = useState<SessionUsage | null>(null);
  const [claude, setClaude] = useState<ClaudeStatus | null>(null);
  const [knowledgeTokens, setKnowledgeTokens] = useState<number | null>(null);
  const [skills, setSkills] = useState<{ folder: string; list: SkillInfo[] }>({ folder: "", list: [] });
  const turn = useRef(0);
  const errorCode = useRef<ErrorCode | undefined>(undefined);
  const lastSettings = useRef<AppSettings | null>(null);
  const learnedOnce = useRef(false);  // the engine was asked to study/listen once: keep it that way on restarts
  const diagWaiter = useRef<((log: string) => void) | null>(null);

  /** Push settings + keys to the engine, then (re)learn the knowledge. */
  /** learn=false skips studying (first-run setup before the Try step: no speech model download or capture yet). */
  const apply = useCallback(async (s: AppSettings, relearn = false,
                                  learn = s.onboarded || s.knowledge.length > 0 || learnedOnce.current) => {
    lastSettings.current = s;
    setPrivate(s.private_overlay).catch(() => {});
    // notices that still apply are sent again by this configure (keychain) or learn (knowledge, permissions)
    setNotice((n) => (n?.code && (learn ? STICKY : ["keychain"]).includes(n.code) ? null : n));
    try {
      await send("configure", { settings: engineSettings(s) });  // the Rust shell adds the API keys
    } catch {
      setStatus({ state: "error", text: "The engine could not start. Settings → General → Copy diagnostics." });
      return;
    }
    await send("claude_status");
    if (!learn) return;
    learnedOnce.current = true;
    await send("learn", { relearn });  // also with no knowledge: the engine then forgets old documents
  }, []);

  const takeShot = useCallback(async () => {
    try {
      const path = await captureScreen();
      setShot(path);
      await send("attach_image", { path });
    } catch (e) {
      setNotice({ message: String(e), code: "capture" });
    }
  }, []);

  /** Round-trip to the configured AI (after `apply`), result arrives as the `ai_test` event. */
  const testAi = useCallback(async (provider: string) => {
    setAiTestedFor(provider);
    setAiTest("testing");
    await send("test_ai");
  }, []);

  /** The tail of the engine log (empty if the engine does not answer within 3 s). */
  const engineLog = useCallback(() => new Promise<string>((ok) => {
    diagWaiter.current = ok;
    send("diagnostics").catch(() => ok(""));
    setTimeout(() => ok(""), 3000);
  }), []);

  const clearShot = useCallback(() => { setShot(null); send("clear_image"); }, []);
  const clearAnswer = useCallback(() => {
    turn.current = -1;  // late chunks of the cleared answer are ignored
    setAsked(null);
    setAnswer("");
    send("cancel").catch(() => {});
  }, []);

  useEffect(() => {
    const unlisten = onEngineEvent((e) => {
      switch (e.event) {
        case "status":
          if (e.state !== "error") errorCode.current = undefined;
          setStatus({ state: e.state, text: e.text, code: errorCode.current });
          // Ready clears passing problems, not the ones that still need the user (no documents, permissions).
          if (e.state === "ready") setNotice((n) => (n?.code && STICKY.includes(n.code) ? n : null));
          break;
        case "question":
          turn.current = e.turn;
          setAsked({ text: e.text, attachments: e.attachments ?? [] });
          setAnswer("");  // the screenshot chip is cleared by the engine's image_attached event
          break;
        case "answer_delta": if (e.turn === turn.current) setAnswer((a) => a + e.text); break;
        case "answer_done": if (e.turn === turn.current) { setAnswer(e.text); setUsage(e.session); } break;
        case "image_attached": if (!e.attached) setShot(null); break;
        case "screenshot_request": takeShot(); break;
        case "claude_status": setClaude(e); break;
        case "knowledge": setKnowledgeTokens(e.tokens); break;
        case "error": errorCode.current = e.code; setNotice({ message: e.message, code: e.code }); break;
        case "warning":
          setNotice((n) => (n && rank(n.code) < rank(e.code) ? n : { message: e.message, code: e.code }));
          break;
        case "ai_test": setAiTest(e); break;
        case "skills": setSkills({ folder: e.folder, list: e.skills }); break;
        case "diagnostics": diagWaiter.current?.(e.log); diagWaiter.current = null; break;
        case "engine_restarted": if (lastSettings.current) apply(lastSettings.current); break;
      }
    });
    return () => { unlisten.then((f) => f()); };
  }, [takeShot, apply]);

  const dismissNotice = useCallback(() => setNotice(null), []);
  return { status, asked, answer, shot, notice, usage, claude, knowledgeTokens, skills, aiTest, aiTestedFor, apply, takeShot, clearShot,
           clearAnswer, testAi, engineLog, dismissNotice };
}

export type EngineSession = ReturnType<typeof useEngineSession>;
