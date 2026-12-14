// UI end-to-end tests: the real React app in Chromium, with Tauri IPC replaced by a recorder.
// Every invoke() the UI makes is captured, engine events are injected. Run: bun run test:ui
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PORT = 1431;
const SHOTS = path.join(APP, "e2e", "screenshots");
mkdirSync(SHOTS, { recursive: true });

const SETTINGS = {
  provider: "claude_code", model: "claude-opus-5-5", effort: "low", meeting_language: "auto", answer_language: "same",
  stt_backend: "local", context_mode: "full", claude_path: "", hold_key: 61, shot_key: 54, ui_language: "en",
  private_overlay: false, knowledge: ["/tmp/kn/Laporan.docx"],
};

// Runs in the page before the app: fake Tauri internals that record calls and expose event handlers.
const STUB = (settings) => {
  let n = 1;
  const cbs = {};
  window.__calls = [];
  window.__handlers = {};
  window.__pick = { files: ["/tmp/a/slide.png", "/tmp/a/demo.mov"], folders: ["/tmp/notes-vault"] };
  window.__TAURI_EVENT_PLUGIN_INTERNALS__ = { unregisterListener() {} };
  window.__TAURI_INTERNALS__ = {
    metadata: { currentWindow: { label: "main" }, currentWebview: { label: "main", windowLabel: "main" } },
    transformCallback(cb) { const id = n++; cbs[id] = cb; return id; },
    unregisterCallback(id) { delete cbs[id]; },
    convertFileSrc(p) { return "data:image/gif;base64,R0lGODlhAQABAAAAACw="; },
    async invoke(cmd, args) {
      window.__calls.push({ cmd, args: JSON.parse(JSON.stringify(args ?? {})) });
      if (cmd === "plugin:store|load") return 1;
      if (cmd === "plugin:store|get") return [settings, true];
      if (cmd === "plugin:event|listen") { window.__handlers[args.event] = cbs[args.handler]; return n++; }
      if (cmd === "pick_paths") return args.directory ? window.__pick.folders : window.__pick.files;
      if (cmd === "capture_screen") return "/tmp/shot.png";
      if (cmd === "secret_get") return null;
      return null;
    },
  };
};

const results = [];
let beforeEach = async () => {};
async function test(name, fn) {
  try { await beforeEach(); await fn(); results.push([name, true]); console.log(`  ✓ ${name}`); }
  catch (e) { results.push([name, false]); console.log(`  ✗ ${name}\n      ${String(e.message).split("\n")[0]}`); }
}
function expect(cond, msg) { if (!cond) throw new Error(msg); }

// Own dev server on another port; --bypass-lock lets it run next to a `tauri dev` session.
const vite = spawn("bunx", ["vite", "--port", String(PORT), "--strictPort", "--bypass-lock"], { cwd: APP, stdio: "pipe" });
process.on("exit", () => vite.kill());
let viteLog = "";
await new Promise((ok, fail) => {
  const t = setTimeout(() => fail(new Error("vite did not start:\n" + viteLog)), 30000);
  const onData = (d) => { viteLog += d; if (viteLog.includes("Local")) { clearTimeout(t); ok(); } };
  vite.stdout.on("data", onData);
  vite.stderr.on("data", onData);
});

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 600, height: 632 }, deviceScaleFactor: 2 });
const consoleErrors = [];
page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
page.on("pageerror", (e) => consoleErrors.push(String(e)));
await page.addInitScript(STUB, SETTINGS);
await page.goto(`http://localhost:${PORT}/`);
await page.waitForFunction(() => window.__handlers?.engine);

const emit = (e) => page.evaluate((e) => window.__handlers.engine({ event: "engine", id: 1, payload: JSON.stringify(e) }), e);
const drop = (paths) => page.evaluate((paths) => window.__handlers["tauri://drag-drop"]({ event: "tauri://drag-drop", id: 2, payload: { paths, position: { x: 1, y: 1 } } }), paths);
const sent = async (cmd) => (await page.evaluate(() => window.__calls))
  .filter((c) => c.cmd === "engine_send").map((c) => JSON.parse(c.args.line)).filter((m) => !cmd || m.cmd === cmd);
const calls = async (cmd) => (await page.evaluate(() => window.__calls)).filter((c) => c.cmd === cmd);
const reset = () => page.evaluate(() => { window.__calls = []; });
const shot = (name) => page.screenshot({ path: path.join(SHOTS, `${name}.png`) });

console.log("Overlay");
beforeEach = async () => { await emit({ event: "status", state: "ready", text: "Ready" }); await page.waitForTimeout(50); };
await test("startup configures the engine, checks Claude, starts learning", async () => {
  await page.waitForTimeout(300);
  const cmds = (await sent()).map((m) => m.cmd);
  expect(cmds.includes("configure") && cmds.includes("claude_status") && cmds.includes("learn"), `got ${cmds}`);
  const conf = (await sent("configure"))[0];
  expect(conf.settings.provider === "claude_code" && !("ui_language" in conf.settings), "engine gets engine-only settings");
});
await test("ready state shows the hold button", async () => {
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.getByText("Hold Right ⌥ Option to ask").waitFor();
  expect(await page.locator(".hold-btn").isEnabled(), "hold button enabled when ready");
  await shot("overlay-ready");
});
await test("recording state turns the button red", async () => {
  await emit({ event: "status", state: "recording", text: "" });
  await page.locator(".hold-btn", { hasText: "Release to send" }).waitFor();
  expect(await page.locator(".hold-btn.recording").count() === 1, "recording class");
  await shot("overlay-recording");
  await emit({ event: "status", state: "ready", text: "Ready" });
});
await test("hold button press/release sends press and release", async () => {
  await reset();
  const b = page.locator(".hold-btn");
  const box = await b.boundingBox();
  await page.mouse.move(box.x + 20, box.y + 20);
  await page.mouse.down();
  await emit({ event: "status", state: "recording", text: "" });
  await page.mouse.up();
  const cmds = (await sent()).map((m) => m.cmd);
  expect(cmds.includes("press") && cmds.includes("release"), `got ${cmds}`);
  await emit({ event: "status", state: "ready", text: "Ready" });
});
await test("streamed answer renders lead line and bullets", async () => {
  await emit({ event: "question", text: "Kenapa WeakMap?", turn: 7, attachments: [{ name: "slide.png", kind: "image" }] });
  await emit({ event: "status", state: "processing", text: "Answering…" });
  await emit({ event: "answer_delta", turn: 7, text: "Saya memakai WeakMap.\n- Key-nya objek Session." });
  await emit({ event: "answer_delta", turn: 7, text: "\n- Entri dibersihkan GC." });
  await page.locator(".progress").waitFor({ timeout: 3000 });
  await emit({ event: "answer_done", turn: 7, text: "Saya memakai WeakMap.\n- Key-nya objek Session.\n- Entri dibersihkan GC.",
               session: { input_tokens: 10, output_tokens: 5, cache_read_tokens: 100, cost_usd: null } });
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".answer-scroll .bullet").nth(1).waitFor({ timeout: 3000 });
  await page.getByText("115 tokens · subscription").waitFor({ timeout: 3000 });
  expect((await page.locator(".answer-scroll .lead").textContent()) === "Saya memakai WeakMap.", "lead line");
  expect((await page.locator(".answer-scroll .bullet").count()) === 2, "two bullets");
  expect(await page.getByText("115 tokens · subscription").count() === 1, "usage meter");
  await shot("overlay-answer");
});
await test("answer deltas from an older turn are ignored", async () => {
  await emit({ event: "answer_delta", turn: 6, text: "STALE" });
  expect(!(await page.locator(".answer-scroll").textContent()).includes("STALE"), "stale delta shown");
});
await test("typed prompt + Enter sends ask", async () => {
  await reset();
  await page.locator(".composer textarea").fill("Ringkas jawaban tadi");
  await page.keyboard.press("Enter");
  const ask = (await sent("ask"))[0];
  expect(ask && ask.text === "Ringkas jawaban tadi" && ask.attachments.length === 0, JSON.stringify(ask));
  expect((await page.locator(".composer textarea").inputValue()) === "", "composer cleared");
});
await test("Shift+Enter makes a new line instead of sending", async () => {
  await reset();
  await page.locator(".composer textarea").fill("line one");
  await page.keyboard.press("Shift+Enter");
  expect((await sent("ask")).length === 0, "must not send");
  await page.locator(".composer textarea").fill("");
});
await test("paperclip opens the standalone picker and attaches files", async () => {
  await reset();
  await page.getByRole("button", { name: "Attach files" }).click();
  const pc = await calls("pick_paths");
  expect(pc.length === 1 && pc[0].args.directory === false, JSON.stringify(pc));
  await page.locator(".chip", { hasText: "slide.png" }).waitFor();
  await page.locator(".chip", { hasText: "demo.mov" }).waitFor();
  await shot("overlay-attachments");
});
await test("drag & drop adds a chip; remove works; send includes attachments", async () => {
  await drop(["/tmp/a/notes.pdf"]);
  await page.locator(".chip", { hasText: "notes.pdf" }).waitFor();
  await page.locator(".chip", { hasText: "demo.mov" }).getByRole("button", { name: "remove" }).click();
  expect((await page.locator(".chip", { hasText: "demo.mov" }).count()) === 0, "chip removed");
  await reset();
  await page.locator(".composer textarea").fill("Jelaskan file ini");
  await page.getByRole("button", { name: "Send" }).click();
  const ask = (await sent("ask"))[0];
  expect(JSON.stringify(ask.attachments) === JSON.stringify(["/tmp/a/slide.png", "/tmp/a/notes.pdf"]), JSON.stringify(ask));
  expect((await page.locator(".chip").count()) === 0, "chips cleared after send");
});
await test("Capture attaches a screenshot; engine screenshot_request does too", async () => {
  await reset();
  await page.getByRole("button", { name: /Capture/ }).click();
  expect((await sent("attach_image"))[0]?.path === "/tmp/shot.png", "attach_image sent");
  await page.locator(".chip", { hasText: "Screenshot" }).waitFor();
  await reset();
  await emit({ event: "screenshot_request" });
  await page.waitForTimeout(100);
  expect((await calls("capture_screen")).length === 1, "hotkey screenshot");
});
await test("Esc clears question, answer and chips", async () => {
  await page.locator(".stage").click();
  await page.keyboard.press("Escape");
  expect((await page.locator(".question-text").count()) === 0 && (await page.locator(".chip").count()) === 0, "not cleared");
  expect((await sent("clear_image")).length >= 1, "clear_image sent");
});

console.log("Settings");
beforeEach = async () => {};
await test("opens Settings and every section", async () => {
  await page.getByRole("button", { name: "Settings" }).click();
  for (const s of ["General", "AI model", "Languages", "Knowledge", "Shortcuts", "Speech"]) {
    await page.locator(".nav", { hasText: s }).click();
    await page.locator(".content h2", { hasText: s }).waitFor();
    await shot(`settings-${s.toLowerCase().replace(" ", "-")}`);
  }
});
await test("dropdowns match text input height", async () => {
  await page.locator(".nav", { hasText: "AI model" }).click();
  await page.locator(".option-card", { hasText: "Anthropic API key" }).click();
  const sel = await page.locator(".select-trigger").first().boundingBox();
  const inp = await page.locator(".api-key .input").boundingBox();
  expect(Math.abs(sel.height - inp.height) < 0.5, `select ${sel.height} vs input ${inp.height}`);
  await page.locator(".option-card", { hasText: "Claude subscription" }).click();
});
await test("dropdown: keyboard search selects a language", async () => {
  await page.locator(".nav", { hasText: "Languages" }).click();
  await page.locator(".select-trigger").nth(1).click();
  await page.keyboard.type("indo");
  await shot("settings-language-search");
  await page.keyboard.press("Enter");
  expect((await page.locator(".select-trigger").nth(1).textContent()).includes("Bahasa Indonesia"), "answer language not set");
});
await test("unsaved bar → Save persists and re-applies settings", async () => {
  await page.getByText("Unsaved changes").waitFor();
  await reset();
  await page.getByRole("button", { name: "Save" }).click();
  await page.waitForTimeout(200);
  const set = await calls("plugin:store|set");
  expect(set.length === 1 && set[0].args.value.answer_language === "id", JSON.stringify(set));
  const conf = (await sent("configure"))[0];
  expect(conf?.settings.answer_language === "id", "configure with new setting");
  expect((await sent("learn")).length === 1, "learn after save");
  expect((await page.getByText("Unsaved changes").count()) === 0, "bar gone after save");
});
await test("Discard restores the saved values", async () => {
  await page.locator(".nav", { hasText: "General" }).click();
  await page.locator(".switch").click();
  await page.getByText("Unsaved changes").waitFor();
  await page.getByRole("button", { name: "Discard" }).click();
  expect((await page.locator(".switch.on").count()) === 0, "switch reset");
});
await test("Knowledge: Add folder uses the standalone picker and lists the folder", async () => {
  await page.locator(".nav", { hasText: "Knowledge" }).click();
  await reset();
  await page.getByRole("button", { name: "Add folder" }).click();
  const pc = await calls("pick_paths");
  expect(pc.length === 1 && pc[0].args.directory === true, JSON.stringify(pc));
  await page.locator(".file-list li", { hasText: "notes-vault" }).waitFor();
  await shot("settings-knowledge-added");
  await page.getByRole("button", { name: "Discard" }).click();
});
await test("Shortcuts: Record key captures Left Option", async () => {
  await page.locator(".nav", { hasText: "Shortcuts" }).click();
  await page.getByRole("button", { name: "Record key" }).first().click();
  await page.keyboard.press("AltLeft");
  expect((await page.locator(".select-trigger").first().textContent()).includes("Left ⌥ Option"), "key not captured");
  await page.getByRole("button", { name: "Discard" }).click();
});
await test("App language switch translates the UI", async () => {
  await page.locator(".nav", { hasText: "General" }).click();
  await page.getByRole("radio", { name: "Bahasa Indonesia" }).click();
  await page.locator(".content h2", { hasText: "Umum" }).waitFor();
  await page.locator(".nav", { hasText: "Model AI" }).waitFor();
  await shot("settings-general-id");
  await page.getByRole("button", { name: "Batalkan" }).click();
  await page.locator(".content h2", { hasText: "General" }).waitFor();
});
await test("Close returns to the overlay", async () => {
  await page.getByRole("button", { name: "Close" }).click();
  await page.locator(".composer").waitFor();
});
await test("no console errors", async () => {
  expect(consoleErrors.length === 0, consoleErrors.join(" | "));
});

await browser.close();
vite.kill();
const failed = results.filter(([, ok]) => !ok).length;
console.log(`\nUI E2E: ${results.length - failed} passed, ${failed} failed  (screenshots: app/e2e/screenshots)`);
process.exit(failed ? 1 : 0);
