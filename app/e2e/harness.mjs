// Shared E2E harness: a Vite dev server for the UI and a fake Tauri IPC that records every invoke().
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

// Runs in the page before the app: fake Tauri internals that record calls and expose event handlers.
export const STUB = (settings) => {
  let n = 1;
  const cbs = {};
  window.__calls = [];
  window.__handlers = {};
  window.__pick = { files: ["/tmp/a/slide.png", "/tmp/a/demo.mov"], folders: ["/tmp/notes-vault"] };
  window.__perms = { screen: true, input: true, microphone: true, needed: true };
  Object.defineProperty(navigator, "clipboard", { value: { writeText: async (text) => { window.__clip = text; } } });
  window.__TAURI_EVENT_PLUGIN_INTERNALS__ = { unregisterListener() {} };
  window.__TAURI_INTERNALS__ = {
    metadata: { currentWindow: { label: "main" }, currentWebview: { label: "main", windowLabel: "main" } },
    transformCallback(cb) { const id = n++; cbs[id] = cb; return id; },
    unregisterCallback(id) { delete cbs[id]; },
    convertFileSrc(p) { return "data:image/gif;base64,R0lGODlhAQABAAAAACw="; },
    async invoke(cmd, args) {
      window.__calls.push({ cmd, args: JSON.parse(JSON.stringify(args ?? {})) });
      if (cmd === "engine_send" && window.__engineDown) throw "engine not running";
      if (cmd === "plugin:store|load") return 1;
      if (cmd === "plugin:store|get") return [settings, true];
      if (cmd === "plugin:event|listen") {  // like Tauri: every listener of an event gets it
        const list = (window.__listeners ??= {})[args.event] ??= [];
        list.push(cbs[args.handler]);
        window.__handlers[args.event] = (e) => list.forEach((h) => h(e));
        return n++;
      }
      if (cmd === "pick_paths") return args.directory ? window.__pick.folders : window.__pick.files;
      if (cmd === "capture_screen") return "/tmp/shot.png";
      if (cmd === "secret_status") return false;
      if (cmd === "secret_get") throw new Error("the UI must never read API keys");
      if (cmd === "permissions_status") return window.__perms;
      if (cmd === "request_permission") return false;
      if (cmd === "app_info") return { version: "0.1.0", os: "macos", arch: "aarch64", app_log: "1700000000 engine started /Users/jane.doe/x key sk-ant-api03-ABCDEFGHIJKL" };
      return null;
    },
  };
};


/** Own dev server on its own port; --bypass-lock lets it run next to a `tauri dev` session. */
export async function startVite(port, env = {}) {
  const vite = spawn("bunx", ["vite", "--port", String(port), "--strictPort", "--bypass-lock"],
                     { cwd: APP, stdio: "pipe", env: { ...process.env, ...env } });
  process.on("exit", () => vite.kill());
  let log = "";
  await new Promise((ok, fail) => {
    const t = setTimeout(() => fail(new Error("vite did not start:\n" + log)), 30000);
    const onData = (d) => { log += d; if (log.includes("Local")) { clearTimeout(t); ok(); } };
    vite.stdout.on("data", onData);
    vite.stderr.on("data", onData);
  });
  return vite;
}
