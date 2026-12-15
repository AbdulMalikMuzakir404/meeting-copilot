// UI end-to-end tests: the real React app in Chromium, with Tauri IPC replaced by a recorder.
// Every invoke() the UI makes is captured, engine events are injected. Run: bun run test:ui
import { mkdirSync } from "node:fs";
import path from "node:path";
import { chromium } from "playwright";
import { APP, STUB, startVite } from "./harness.mjs";

const PORT = 1431;
const SHOTS = path.join(APP, "e2e", "screenshots");
mkdirSync(SHOTS, { recursive: true });

const SETTINGS = {
  provider: "claude_code", model: "claude-opus-5-5", effort: "low", meeting_language: "auto", answer_language: "same",
  stt_backend: "local", context_mode: "full", claude_path: "", hold_key: 61, shot_key: 54, ui_language: "en",
  private_overlay: false, knowledge: ["/tmp/kn/Laporan.docx"],
};

const results = [];
let beforeEach = async () => {};
async function test(name, fn) {
  try { await beforeEach(); await fn(); results.push([name, true]); console.log(`  ✓ ${name}`); }
  catch (e) { results.push([name, false]); console.log(`  ✗ ${name}\n      ${String(e.message).split("\n")[0]}`); }
}
function expect(cond, msg) { if (!cond) throw new Error(msg); }

const vite = await startVite(PORT);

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
  await page.locator(".hold-btn.recording").waitFor();  // release only once the UI shows recording (slow CI runners)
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
  await emit({ event: "knowledge", files: 1, tokens: 1234 });
  await page.getByRole("button", { name: "Study again" }).waitFor();  // once studied, the button says "again"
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

console.log("Problems & support");
const focusWindow = () => page.evaluate(() => window.dispatchEvent(new Event("focus")));
await test("billing error: plain-language notice + status, button opens AI settings", async () => {
  await emit({ event: "error", message: "Error code: 400 - Your credit balance is too low", code: "billing", cmd: "ask" });
  await emit({ event: "status", state: "error", text: "Error code: 400 - Your credit balance is too low" });
  await page.locator(".notice", { hasText: "Your AI account has no credit left" }).waitFor();
  expect((await page.locator(".status-text").textContent()) === "Your AI account has no credit left", "status pill is plain");
  expect(!(await page.locator(".statusbar").textContent()).includes("Error code"), "raw API text hidden");
  await shot("overlay-error-billing");
  await page.getByRole("button", { name: "Open AI settings" }).click();
  await page.locator(".content h2", { hasText: "AI model" }).waitFor();
  await page.getByRole("button", { name: "Close" }).click();
  expect(await page.locator(".notice").count() === 0, "notice cleared after acting on it");
  expect(!(await page.locator(".status-text").textContent()).includes("Error code"), "pill stays plain after dismissing");
});
await test("auth error notice can be dismissed", async () => {
  await emit({ event: "error", message: "401 invalid x-api-key", code: "auth", cmd: "ask" });
  await page.locator(".notice", { hasText: "The API key was not accepted" }).waitFor();
  await page.locator(".notice .icon-btn").click();
  expect(await page.locator(".notice").count() === 0, "dismissed");
});
await test("missing permission: banner → permissions page → grant / open settings → back", async () => {
  await page.evaluate(() => { window.__perms = { screen: false, input: false, microphone: true, needed: true }; });
  await focusWindow();
  await page.locator(".notice.banner").waitFor();
  await shot("overlay-permission-banner");
  await page.getByRole("button", { name: "Fix", exact: true }).click();
  await page.locator("h1", { hasText: "Allow access" }).waitFor();
  expect(await page.locator(".ob-dots").count() === 0, "single page, no wizard dots");
  await shot("permissions-missing");
  await reset();
  await page.locator('[data-perm="screen"]').getByRole("button", { name: "Open System Settings" }).click();
  await page.locator('[data-perm="input"]').getByRole("button", { name: "Allow" }).click();
  await page.waitForTimeout(100);
  expect((await calls("open_privacy_settings"))[0]?.args.kind === "screen", "opens the Screen Recording pane");
  expect((await calls("request_permission"))[0]?.args.kind === "input", "asks for Input Monitoring");
  await page.evaluate(() => { window.__perms = { screen: true, input: true, microphone: true, needed: true }; });
  await page.getByRole("button", { name: "Check again" }).click();
  await page.locator(".badge.ok", { hasText: "Allowed" }).nth(2).waitFor();
  await page.getByRole("button", { name: "Restart app" }).click();
  expect((await calls("restart_app")).length === 1, "restart command");
  await page.getByRole("button", { name: "Finish" }).click();
  await page.locator(".composer").waitFor();
  expect(await page.locator(".notice.banner").count() === 0, "banner gone");
});
await test("engine restart re-applies settings and knowledge", async () => {
  await reset();
  await emit({ event: "engine_restarted" });
  await page.waitForTimeout(300);
  const cmds = (await sent()).map((m) => m.cmd);
  expect(cmds.includes("configure") && cmds.includes("learn"), `got ${cmds}`);
});
await test("Copy diagnostics: version, platform, logs — no document paths", async () => {
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Copy diagnostics" }).click();
  await page.waitForTimeout(100);
  await emit({ event: "diagnostics", log: "2026-12-14 INFO engine start" });
  await page.getByRole("button", { name: "Copied" }).waitFor();
  const clip = await page.evaluate(() => window.__clip);
  expect(clip.includes("Meeting Copilot 0.1.0 · macos aarch64") && clip.includes("engine start") && clip.includes("engine started"), clip);
  expect(clip.includes("Knowledge: 1 item") && !clip.includes("/tmp/kn"), "counts knowledge, no paths");
  expect(!clip.includes("jane") && !clip.includes("ABCDEFGHIJKL"), "user names in paths and keys are hidden");
  await shot("settings-general-support");
  await page.getByRole("button", { name: "Open logs folder" }).click();
  expect((await calls("open_logs_folder")).length === 1, "open logs");
  await page.getByRole("button", { name: "Close" }).click();
});

console.log("First run");
const fresh = await browser.newPage({ viewport: { width: 600, height: 632 }, deviceScaleFactor: 2 });
fresh.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
fresh.on("pageerror", (e) => consoleErrors.push(String(e)));
await fresh.addInitScript(STUB, {});
await fresh.goto(`http://localhost:${PORT}/`);
await fresh.waitForFunction(() => window.__handlers?.engine);
const emitF = (e) => fresh.evaluate((e) => window.__handlers.engine({ event: "engine", id: 1, payload: JSON.stringify(e) }), e);
const sentF = async (cmd) => (await fresh.evaluate(() => window.__calls))
  .filter((c) => c.cmd === "engine_send").map((c) => JSON.parse(c.args.line)).filter((m) => !cmd || m.cmd === cmd);
beforeEach = async () => {};
await test("a fresh install opens the setup wizard", async () => {
  await fresh.locator("h1", { hasText: "Welcome to Meeting Copilot" }).waitFor();
  expect(await fresh.locator(".composer").count() === 0, "overlay hidden until setup is done");
  await fresh.screenshot({ path: path.join(SHOTS, "onboarding-1-welcome.png") });
  await fresh.getByRole("button", { name: "Get started" }).click();
});
await test("AI step: Next waits for a passing test; a failure is explained", async () => {
  await fresh.locator("h1", { hasText: "Connect an AI" }).waitFor();
  const next = fresh.getByRole("button", { name: "Next" });
  expect(await next.isDisabled(), "Next disabled before testing");
  await fresh.getByRole("button", { name: "Test connection" }).click();
  await fresh.waitForTimeout(150);
  expect((await sentF("test_ai")).length === 1 && (await sentF("configure")).length >= 2, "saves, configures, tests");
  expect((await sentF("learn")).length === 0, "no speech model / capture before the permissions step");
  await emitF({ event: "ai_test", ok: false, code: "auth", message: "401" });
  await fresh.locator(".ob-fail", { hasText: "The API key was not accepted" }).waitFor();
  expect(await next.isDisabled(), "still disabled after a failure");
  await fresh.getByRole("button", { name: "Test connection" }).click();
  await emitF({ event: "ai_test", ok: true, reply: "OK" });
  await fresh.locator(".badge.ok", { hasText: "Connected" }).waitFor();
  expect(await next.isEnabled(), "enabled after a pass");
  await fresh.screenshot({ path: path.join(SHOTS, "onboarding-2-ai.png") });
  await next.click();
});
await test("permissions step shows both permissions", async () => {
  await fresh.locator("h1", { hasText: "Allow access" }).waitFor();
  expect(await fresh.locator(".ob-perm").count() === 3, "microphone, screen, input");
  expect(await fresh.locator(".ob-perm .badge.ok").count() === 3, "granted badges");
  await fresh.screenshot({ path: path.join(SHOTS, "onboarding-3-permissions.png") });
  await fresh.getByRole("button", { name: "Next" }).click();
});
await test("knowledge step: Add files lists them; Next starts studying", async () => {
  await fresh.locator("h1", { hasText: "Add your knowledge" }).waitFor();
  await fresh.getByRole("button", { name: "Add files" }).click();
  await fresh.locator(".file-name", { hasText: "slide.png" }).waitFor();
  await fresh.evaluate(() => window.__handlers["tauri://drag-drop"]({ event: "tauri://drag-drop", id: 2,
    payload: { paths: ["/tmp/b/notes.md"], position: { x: 1, y: 1 } } }));
  await fresh.locator(".file-name", { hasText: "notes.md" }).waitFor();
  expect(await fresh.getByRole("button", { name: "Start studying" }).count() === 1, "not studied yet → Start studying");
  await fresh.screenshot({ path: path.join(SHOTS, "onboarding-4-knowledge.png") });
  const before = (await sentF("configure")).length;
  await fresh.getByRole("button", { name: "Next" }).dblclick();
  await fresh.waitForTimeout(200);
  expect((await sentF("configure")).length === before + 1, "double-click saves once");
  await fresh.locator("h1", { hasText: "Try it" }).waitFor();  // and moves exactly one step
  expect((await sentF("learn")).length >= 1, "entering Try studies and loads speech");
  await fresh.waitForTimeout(150);
  const conf = (await sentF("configure")).at(-1);
  expect(conf.settings.knowledge.length === 3 && (await sentF("learn")).length >= 1, "configured with knowledge + learn");
});
await test("try step answers; Finish saves onboarded and opens the overlay", async () => {
  await fresh.locator("h1", { hasText: "Try it" }).waitFor();
  await emitF({ event: "status", state: "loading", text: "Loading speech model…" });
  await fresh.locator(".ob-try .input").fill("What is this project?");
  await fresh.locator(".ob-status", { hasText: "Getting ready" }).waitFor();
  expect(await fresh.getByRole("button", { name: "Send" }).isDisabled(), "Send waits until the engine is ready");
  await emitF({ event: "error", message: "No knowledge files.", code: "no_knowledge", cmd: "learn" });
  await emitF({ event: "status", state: "error", text: "No knowledge files." });
  await fresh.locator(".notice", { hasText: "No knowledge yet" }).waitFor();
  await fresh.getByRole("button", { name: "Add knowledge" }).click();
  await fresh.locator("h1", { hasText: "Add your knowledge" }).waitFor();
  await fresh.getByRole("button", { name: "Next" }).click();
  await fresh.locator("h1", { hasText: "Try it" }).waitFor();
  await emitF({ event: "status", state: "ready", text: "Ready" });
  await fresh.locator(".ob-try .input").fill("What is this project?");
  await fresh.keyboard.press("Enter");
  await fresh.waitForTimeout(100);
  expect((await sentF("ask"))[0]?.text === "What is this project?", "ask sent");
  await emitF({ event: "question", text: "What is this project?", turn: 1, attachments: [] });
  await emitF({ event: "answer_done", text: "A meeting assistant.\n- answers from your documents", turn: 1,
                session: { input_tokens: 1, output_tokens: 1, cache_read_tokens: 0, cache_write_tokens: 0, cost_usd: null } });
  await fresh.locator(".ob-answer .lead", { hasText: "A meeting assistant." }).waitFor();
  await fresh.screenshot({ path: path.join(SHOTS, "onboarding-5-try.png") });
  await fresh.getByRole("button", { name: "Finish" }).click();
  await fresh.locator(".composer").waitFor();
  const saved = (await fresh.evaluate(() => window.__calls)).filter((c) => c.cmd === "plugin:store|set").at(-1);
  expect(saved?.args.value.onboarded === true, "onboarded saved");
});
await test("resuming the setup at Try (after a relaunch) studies and listens", async () => {
  const resumed = await browser.newPage({ viewport: { width: 600, height: 632 } });
  await resumed.addInitScript(STUB, {});
  await resumed.addInitScript(() => localStorage.setItem("onboarding-step", "try"));
  await resumed.goto(`http://localhost:${PORT}/`);
  await resumed.locator("h1", { hasText: "Try it" }).waitFor();
  await resumed.waitForTimeout(300);
  const cmds = (await resumed.evaluate(() => window.__calls)).filter((c) => c.cmd === "engine_send")
    .map((c) => JSON.parse(c.args.line).cmd);
  await resumed.close();
  expect(cmds.includes("learn"), `got ${cmds}`);
});
await test("Run setup again reopens the wizard", async () => {
  await fresh.getByRole("button", { name: "Settings" }).click();
  await fresh.getByRole("button", { name: "Run setup again" }).click();
  await fresh.locator("h1", { hasText: "Welcome to Meeting Copilot" }).waitFor();
});

console.log("Robustness & security");
beforeEach = async () => { await emit({ event: "status", state: "ready", text: "Ready" }); await page.waitForTimeout(50); };
await test("Study button is locked while studying (no repeated studies)", async () => {
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator(".nav", { hasText: "Knowledge" }).click();
  await emit({ event: "status", state: "learning", text: "Studying 1 files…" });
  const btn = page.locator(".kn-footer .btn");
  await page.locator(".kn-footer .btn", { hasText: "Studying…" }).waitFor();
  expect(await btn.isDisabled(), "disabled while studying");
  await reset();
  await btn.click({ force: true }).catch(() => {});
  await btn.dblclick({ force: true }).catch(() => {});
  await page.waitForTimeout(150);
  expect((await sent("learn")).length === 0, "clicks while studying send nothing");
  await shot("settings-knowledge-studying");
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".kn-footer .btn", { hasText: "Study again" }).waitFor();
  expect(await btn.isEnabled(), "enabled again when done");
  await page.getByRole("button", { name: "Close" }).click();
});
await test("API keys never pass through the UI", async () => {
  await reset();
  await emit({ event: "engine_restarted" });
  await page.waitForTimeout(200);
  const conf = (await sent("configure"))[0];
  expect(conf && !("keys" in conf), "configure is sent without keys (the Rust shell adds them)");
  expect((await page.evaluate(() => window.__calls)).every((c) => c.cmd !== "secret_get"), "no secret_get calls");
});
await test("removing all knowledge tells the engine to forget it", async () => {
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator(".nav", { hasText: "Knowledge" }).click();
  await reset();
  await page.locator(".file-list .icon-btn").first().click();
  await page.getByRole("button", { name: "Save" }).click();
  await page.waitForTimeout(200);
  const cmds = (await sent()).map((m) => m.cmd);
  expect(cmds.includes("configure") && cmds.includes("learn"), `got ${cmds}`);
  expect((await sent("configure")).at(-1).settings.knowledge.length === 0, "empty knowledge sent");
  await page.getByRole("button", { name: "Close" }).click();
});
await test("'no knowledge' notice stays after Ready and leads to Knowledge", async () => {
  await emit({ event: "warning", code: "no_knowledge", message: "No knowledge yet" });
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".notice", { hasText: "No knowledge yet" }).waitFor();
  await page.getByRole("button", { name: "Add knowledge" }).click();
  await page.locator(".content h2", { hasText: "Knowledge" }).waitFor();
  await page.getByRole("button", { name: "Close" }).click();
});
await test("attachments that were not sent are labelled", async () => {
  await emit({ event: "question", text: "Look", turn: 50, attachments: [
    { name: "a.png", kind: "image" }, { name: "backup.zip", kind: "unsupported", problem: "unsupported" },
    { name: "huge.mov", kind: "video", problem: "too_large" }] });
  await page.locator(".mini-chip.skipped", { hasText: "not supported, not sent" }).waitFor();
  expect(await page.locator(".mini-chip.skipped").count() === 2, "two skipped chips");
  expect(await page.locator(".mini-chip:not(.skipped)", { hasText: "a.png" }).count() === 1, "sent file is normal");
  await shot("overlay-skipped-attachments");
});
await test("very long file names and answers stay inside the window", async () => {
  await emit({ event: "question", text: "Q", turn: 51, attachments: [{ name: "x".repeat(300) + ".pdf", kind: "file" }] });
  await emit({ event: "answer_done", turn: 51, text: "word ".repeat(600),
               session: { input_tokens: 1, output_tokens: 1, cache_read_tokens: 0, cache_write_tokens: 0, cost_usd: null } });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(!overflow, "no horizontal overflow");
});

await test("answer mode switches from the overlay without re-studying", async () => {
  const trigger = page.locator(".tone-select .select-trigger");
  expect((await trigger.textContent()).includes("Normal"), "default mode shown");
  await emit({ event: "warning", code: "no_knowledge", message: "No knowledge yet" });
  await page.waitForTimeout(100);
  const noticesBefore = await page.locator(".notice").count();
  await reset();
  await trigger.click();
  await page.keyboard.press("Escape");
  expect((await page.locator(".tone-select .select-pop").count()) === 0, "Esc closes the list");
  expect((await sent("cancel")).length === 0, "closing the list with Esc does not clear or cancel the answer");
  await trigger.click();
  await shot("overlay-answer-mode");
  await page.getByRole("option", { name: /Pitch/ }).click();
  await page.waitForTimeout(200);
  const conf = (await sent("configure")).at(-1);
  expect(conf?.settings.tone === "pitch", "configure with the new mode");
  expect((await page.locator(".notice").count()) === noticesBefore, "a mode switch keeps warnings that still apply");
  expect((await sent("learn")).length === 0, "no re-study for a mode change");
  expect((await calls("plugin:store|set")).at(-1)?.args.value.tone === "pitch", "mode saved");
  expect((await trigger.textContent()).includes("Pitch"), "label updated");
});
await test("Settings → AI lists the answer modes", async () => {
  await page.locator(".icon-btn[aria-label='Settings']").click();
  await page.locator(".nav", { hasText: "AI" }).click();
  const mode = page.getByRole("button", { name: "Answer mode" });
  expect((await mode.textContent()).includes("Pitch"), "Settings shows the overlay's choice");
  await mode.click();
  expect((await page.getByRole("option").count()) === 7, "seven modes");
  await page.getByRole("option", { name: /Formal/ }).click();
  await reset();
  await page.getByRole("button", { name: "Save" }).click();
  await page.waitForTimeout(200);
  expect((await sent("configure")).at(-1)?.settings.tone === "formal", "saved from Settings");
  await page.getByRole("button", { name: /Back|Close|Done/ }).first().click();
  await page.locator(".tone-select").waitFor();
});
const SESS = [
  { id: "20261215T140200-000001", started: new Date().toISOString(), title: "Kenapa pakai WeakMap untuk menyimpan session Naver di worker yang berjalan lama?", count: 2, meeting: false, active: true },
  { id: "20261215T092100-000001", started: "2026-12-15T09:21:00", title: "Sprint demo: apa dampak project ini buat perusahaan dan tim scraping kita", count: 3, meeting: true, active: false },
  { id: "20261214T194000-000001", started: "2026-12-14T19:40:00", title: "Interview", count: 1, meeting: false, active: false },
];
await test("session chip: lists sessions, starts a new one, Esc keeps the answer", async () => {
  await emit({ event: "sessions", sessions: SESS, active: SESS[0].id });
  await page.waitForTimeout(100);
  const trigger = page.locator(".session-select .select-trigger");
  expect(/Session \d\d\.\d\d/.test(await trigger.textContent()), "chip shows the active session's time");
  await reset();
  await trigger.click();
  await page.keyboard.press("Escape");
  expect((await sent("cancel")).length === 0, "Esc on the list does not cancel the answer");
  await trigger.click();
  expect((await page.getByRole("option").count()) === 4, "new + three sessions");
  await shot("overlay-sessions");
  const box = await page.locator(".session-select .select-pop").boundingBox();
  expect(box && box.x >= 0 && box.x + box.width <= 600, "list stays inside the window");
  await page.getByRole("option", { name: /New session/ }).click();
  await page.waitForTimeout(100);
  expect((await sent("session_new")).length === 1, "session_new sent");
});
await test("session drawer: read an old session, continue it, delete with a second click", async () => {
  await reset();
  await page.locator(".session-select .select-trigger").click();
  await page.getByRole("option", { name: /Sprint demo/ }).click();
  await page.waitForTimeout(100);
  expect((await sent("session_get")).at(-1)?.id === SESS[1].id, "asks the engine for that session");
  const long = "**Karena WeakMap melepas session yang sudah tidak dipakai.** " + "x".repeat(400);
  await emit({ event: "session", session: { id: SESS[1].id, started: SESS[1].started, title: SESS[1].title, meeting: true,
    qa: [{ q: "Kenapa pakai WeakMap?", a: long, at: "" }, { q: "Dampaknya?", a: "Lebih hemat memori.\n- poin", at: "" }] } });
  await page.locator(".session-drawer").waitFor();
  expect((await page.locator(".session-qa").count()) === 2, "both answers shown");
  const d = await page.locator(".session-drawer").boundingBox();
  expect(d.x >= 0 && d.x + d.width <= 600, "long answers stay inside the window");
  await shot("overlay-session-drawer");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.waitForTimeout(100);
  expect((await sent("session_resume")).at(-1)?.id === SESS[1].id, "continue sends session_resume");
  await page.getByRole("button", { name: "Delete" }).click();
  expect((await sent("session_delete")).length === 0, "first click only asks");
  await page.getByRole("button", { name: "Delete?" }).click();
  await page.waitForTimeout(100);
  expect((await sent("session_delete")).at(-1)?.id === SESS[1].id, "second click deletes");
  await emit({ event: "sessions", sessions: [SESS[0], SESS[2]], active: SESS[0].id });
  await page.waitForTimeout(100);
  expect((await page.locator(".session-drawer").count()) === 0, "a deleted session's drawer closes");
});
await test("session drawer: the active session has no Continue, and closes with ✕", async () => {
  await page.locator(".session-select .select-trigger").click();
  await page.getByRole("option", { name: /^Session/ }).click();
  await emit({ event: "session", session: { id: SESS[0].id, started: SESS[0].started, title: "", meeting: false, qa: [] } });
  await page.locator(".session-drawer").waitFor();
  expect((await page.getByRole("button", { name: "Continue" }).count()) === 0, "no Continue on the active session");
  expect((await page.locator(".session-drawer .muted").count()) === 1, "empty session explained");
  await page.locator(".session-drawer .icon-btn[aria-label='Close']").click();
  expect((await page.locator(".session-drawer").count()) === 0, "✕ closes the drawer");
  await emit({ event: "session", session: { id: SESS[0].id, started: SESS[0].started, title: "", meeting: false, qa: [] } });
  await page.waitForTimeout(100);
  expect((await page.locator(".session-drawer").count()) === 0, "a late reply does not reopen a closed drawer");
  await page.locator(".session-select .select-trigger").click();
  await page.getByRole("option", { name: /Interview/ }).click();
  await emit({ event: "session", session: { id: SESS[2].id, started: SESS[2].started, title: "Interview", meeting: false, qa: [{ q: "a", a: "b", at: "" }] } });
  await page.locator(".session-drawer").waitFor();
  await page.keyboard.press("Escape");
  expect((await page.locator(".session-drawer").count()) === 0, "Esc closes the drawer too");
});
await test("a quick click on the hold button always sends release", async () => {
  await reset();
  const box = await page.locator(".hold-btn").boundingBox();
  await page.mouse.move(box.x + 20, box.y + 20);
  await page.mouse.down();
  await page.mouse.up();  // faster than the engine's "recording" reply
  await page.waitForTimeout(100);
  const cmds = (await sent()).map((m) => m.cmd);
  expect(cmds.includes("press") && cmds.includes("release"), `got ${cmds}`);
});
await test("hold button still works after a failed question", async () => {
  await emit({ event: "error", message: "boom", cmd: "answer" });
  await emit({ event: "status", state: "error", text: "boom" });
  expect(await page.locator(".hold-btn").isEnabled(), "enabled in the error state");
});
await test("a screenshot taken while the previous question runs is kept", async () => {
  await page.getByRole("button", { name: "Capture" }).click();
  await page.locator(".chip", { hasText: "Screenshot" }).waitFor();
  await emit({ event: "question", text: "earlier question", turn: 60, attachments: [] });
  await page.waitForTimeout(100);
  expect(await page.locator(".chip", { hasText: "Screenshot" }).count() === 1, "chip stays (engine still holds it)");
  await emit({ event: "image_attached", attached: false });
  await page.waitForTimeout(100);
  expect(await page.locator(".chip", { hasText: "Screenshot" }).count() === 0, "cleared when the engine uses it");
});
await test("Esc cancels the answer and ignores its late chunks", async () => {
  await emit({ event: "question", text: "long one", turn: 61, attachments: [] });
  await emit({ event: "answer_delta", text: "Part one ", turn: 61 });
  await reset();
  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
  expect((await sent()).some((m) => m.cmd === "cancel"), "cancel sent");
  await emit({ event: "answer_delta", text: "late chunk", turn: 61 });
  await page.waitForTimeout(100);
  expect(!(await page.locator(".answer-scroll").textContent()).includes("late chunk"), "late chunk ignored");
});
await test("skipped knowledge files stay visible after Ready", async () => {
  await emit({ event: "warning", code: "knowledge_file", message: "Skipped broken.docx" });
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".notice", { hasText: "Some documents could not be used" }).waitFor();
  await page.locator(".notice .icon-btn").click();
});
await test("an engine that cannot start is reported, not silent", async () => {
  await page.evaluate(() => { window.__engineDown = true; });
  await emit({ event: "engine_restarted" });
  await page.locator(".status-text", { hasText: "could not start" }).waitFor();
  await page.evaluate(() => { window.__engineDown = false; });
  await emit({ event: "status", state: "ready", text: "Ready" });
});

await test("a notice that no longer applies is cleared when settings are applied again", async () => {
  await emit({ event: "warning", code: "no_knowledge", message: "No knowledge yet" });
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".notice", { hasText: "No knowledge yet" }).waitFor();
  await emit({ event: "engine_restarted" });  // re-applies settings (same path as Save)
  await page.waitForTimeout(200);
  expect(await page.locator(".notice", { hasText: "No knowledge yet" }).count() === 0, "cleared");
});
await test("keychain problems are explained", async () => {
  await emit({ event: "warning", code: "keychain", message: "anthropic: locked" });
  await page.locator(".notice", { hasText: "Your API key could not be read" }).waitFor();
  await page.locator(".notice .icon-btn").click();
});

await test("a less important warning does not hide the keychain problem", async () => {
  await emit({ event: "warning", code: "keychain", message: "locked" });
  await emit({ event: "warning", code: "no_knowledge", message: "No knowledge yet" });
  await emit({ event: "status", state: "ready", text: "Ready" });
  await page.locator(".notice", { hasText: "Your API key could not be read" }).waitFor();
  await page.locator(".notice .icon-btn").click();
});

await test("the keychain warning from a configure survives that same apply", async () => {
  await page.evaluate(() => {  // the engine answers configure with a keychain warning while the UI is still applying
    const inv = window.__originalInvoke = window.__TAURI_INTERNALS__.invoke;
    window.__TAURI_INTERNALS__.invoke = async (cmd, args) => {
      const r = await inv(cmd, args);
      if (cmd === "engine_send" && JSON.parse(args.line).cmd === "configure")
        window.__handlers.engine({ event: "engine", id: 1, payload: JSON.stringify({ event: "warning", code: "keychain", message: "locked" }) });
      return r;
    };
  });
  await emit({ event: "engine_restarted" });
  await page.waitForTimeout(300);
  expect(await page.locator(".notice", { hasText: "Your API key could not be read" }).count() === 1, "still shown");
  await page.locator(".notice .icon-btn").click();
  await page.evaluate(() => { window.__TAURI_INTERNALS__.invoke = window.__originalInvoke; });  // later tests: no keychain error
});

await test("Skills: built-in and own skills listed, switchable; folder opens", async () => {
  await emit({ event: "skills", folder: "/Users/x/Documents/Meeting Copilot/skills", skills: [
    { name: "spoken-answer", description: "How every answer must sound", builtin: true, use: "answer", enabled: true },
    { name: "meeting-summary", description: "Writing the summary", builtin: true, use: "meeting", enabled: true },
    { name: "investor-pitch", description: "Investor questions", builtin: false, use: "user", enabled: true }] });
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator(".nav", { hasText: "Skills" }).click();
  await page.locator(".skill-list li", { hasText: "investor-pitch" }).waitFor();
  expect(await page.locator(".skill-list li").count() === 3, "three skills");
  await shot("settings-skills");
  await page.locator(".skill-list li", { hasText: "investor-pitch" }).getByRole("switch").click();
  await reset();
  await page.getByRole("button", { name: "Save" }).click();
  await page.waitForTimeout(150);
  expect((await sent("configure")).at(-1).settings.disabled_skills.includes("investor-pitch"), "switched off");
  await page.getByRole("button", { name: "Open skills folder" }).click();
  expect((await calls("open_skills_folder")).length === 1, "opens the folder");
  await page.getByRole("button", { name: "Close" }).click();
});
await test("AI model: Fable listed, advisor setting explains API-key need", async () => {
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await page.locator(".nav", { hasText: "AI model" }).click();
  await page.getByText("Works with an Anthropic API key only").waitFor();
  await page.locator(".select-trigger").first().click();
  await page.getByRole("option", { name: /Claude Fable 5.2/ }).waitFor();
  await page.keyboard.press("Escape");
  await shot("settings-ai-advisor");
  await page.getByRole("button", { name: "Close" }).click();
});

console.log("Meetings");
await test("Record → timer, consent reminder, live transcript; Stop → saving → saved notice", async () => {
  await emit({ event: "status", state: "ready", text: "Ready" });
  await reset();
  await page.getByRole("button", { name: "Record" }).click();
  expect((await sent("meeting_start")).length === 1, "meeting_start sent");
  await emit({ event: "meeting", state: "recording", path: "/m/2026-12-15 10.00 – Meeting", started: new Date().toISOString() });
  await page.locator(".record-btn.on .rec-dot").waitFor();
  await page.locator(".statusbar", { hasText: "let the participants know" }).waitFor();
  await page.locator(".transcript", { hasText: "Listening" }).waitFor();
  await emit({ event: "transcript", speaker: "others", start: 3.2, text: "Kapan rilis versi barunya?" });
  await emit({ event: "transcript", speaker: "me", start: 6.0, text: "Rencananya hari Jumat." });
  await page.locator(".tline.me", { hasText: "Rencananya hari Jumat." }).waitFor();
  expect((await page.locator(".tline.others .tmeta").textContent()).includes("00:03 · Others"), "time + speaker");
  await shot("overlay-recording-meeting");
  await reset();
  await page.locator(".record-btn.on").click();
  expect((await sent("meeting_stop")).length === 1, "meeting_stop sent");
  await emit({ event: "meeting", state: "finalizing", path: "/m/x" });
  await page.locator(".record-btn", { hasText: "Saving" }).waitFor();
  await emit({ event: "meeting", state: "saved", path: "/m/2026-12-15 10.00 – Jadwal rilis", title: "Jadwal rilis",
    summary: "/m/2026-12-15 10.00 – Jadwal rilis/summary.md",
    stats: { my_share: 0.35, my_minutes: 4, others_minutes: 7.4, words_per_minute: 142, fillers: {}, longest_turn_seconds: 48 } });
  await page.locator(".notice.saved", { hasText: "Saved: Jadwal rilis" }).waitFor();
  expect((await page.locator(".notice.saved").textContent()).includes("You talked 35% · 142 words/min"), "coach line");
  await shot("overlay-meeting-saved");
  await reset();
  await page.getByRole("button", { name: "Open summary" }).click();
  expect((await calls("open_meeting"))[0]?.args.path.endsWith("summary.md"), "opens the summary");
  await page.locator(".notice.saved .icon-btn").click();
  expect(await page.locator(".transcript").count() === 0 && await page.locator(".record-btn", { hasText: "Record" }).count() === 1, "idle again");
});
await test("Settings → Meetings: switches, folder, history", async () => {
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await reset();
  await page.locator(".nav", { hasText: "Meetings" }).click();
  await page.waitForTimeout(100);
  expect((await sent("meetings_list")).length === 1, "asks for the history");
  await emit({ event: "meetings", meetings: [{ title: "Jadwal rilis", started: "2026-12-15T10:00:00", duration: 1830,
    path: "/m/a", summary: "/m/a/summary.md", status: "saved" }] });
  await page.locator(".skill-list li", { hasText: "Jadwal rilis" }).waitFor();
  expect((await page.locator(".skill-list li").textContent()).includes("2026-12-15 10:00 · 30:30"), "date + duration");
  await shot("settings-meetings");
  await page.getByRole("switch", { name: "Live transcript" }).click();
  await page.getByRole("switch", { name: "Speaking coach" }).click();
  await page.getByRole("button", { name: "Choose folder" }).click();
  await reset();
  await page.getByRole("button", { name: "Save" }).click();
  await page.waitForTimeout(150);
  const conf = (await sent("configure")).at(-1).settings;
  expect(conf.live_transcript === false && conf.speaking_coach === false && conf.meetings_folder === "/tmp/notes-vault", JSON.stringify(conf));
  await page.getByRole("button", { name: "Close" }).click();
});
await test("with Live transcript off, recording shows no transcript", async () => {
  await emit({ event: "meeting", state: "recording", path: "/m/b", started: "2026-12-15T11:00:00" });
  await page.locator(".record-btn.on").waitFor();
  await emit({ event: "transcript", speaker: "others", start: 1, text: "hello" });
  await page.waitForTimeout(100);
  expect(await page.locator(".transcript").count() === 0, "hidden");
  await emit({ event: "meeting", state: "saved", path: "/m/b", title: "B", summary: "/m/b/summary.md", stats: {} });
  await page.locator(".notice.saved .icon-btn").click();
});
await test("a microphone problem is explained", async () => {
  await emit({ event: "warning", code: "microphone", message: "The microphone is silent" });
  await page.locator(".notice", { hasText: "Your microphone is not being recorded" }).waitFor();
  await page.locator(".notice .icon-btn").click();
});

await test("after an engine restart mid-meeting the UI is not stuck recording", async () => {
  await emit({ event: "meeting", state: "recording", path: "/m/c", started: new Date().toISOString() });
  await page.locator(".record-btn.on").waitFor();
  await reset();
  await emit({ event: "engine_restarted" });
  await page.waitForTimeout(150);
  expect((await sent("meeting_status")).length === 1, "asks the engine");
  await emit({ event: "meeting", state: "idle" });
  await page.locator(".record-btn", { hasText: "Record" }).waitFor();
});
await test("a recovered meeting's error does not end the current recording", async () => {
  await emit({ event: "meeting", state: "recording", path: "/m/d", started: new Date().toISOString() });
  await page.locator(".record-btn.on").waitFor();
  await emit({ event: "meeting", state: "error", path: "/m/old", recovered: true, message: "offline" });
  await page.locator(".notice", { hasText: "could not be summarized" }).waitFor();
  expect(await page.locator(".record-btn.on").count() === 1, "still recording");
  await page.locator(".notice .icon-btn").click();
  await emit({ event: "meeting", state: "idle" });
});
await test("live transcript stays in time order when my line arrives late", async () => {
  await page.evaluate(() => { window.__lt = true; });
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await page.locator(".nav", { hasText: "Meetings" }).click();
  await page.getByRole("switch", { name: "Live transcript" }).click();
  await page.getByRole("button", { name: "Save" }).click();
  await page.getByRole("button", { name: "Close" }).click();
  await emit({ event: "meeting", state: "recording", path: "/m/e", started: new Date().toISOString() });
  await emit({ event: "transcript", speaker: "others", start: 10, text: "second" });
  await emit({ event: "transcript", speaker: "me", start: 4, text: "first" });
  await page.locator(".tline", { hasText: "second" }).waitFor();
  const order = await page.locator(".tline").allTextContents();
  expect(order[0].includes("first") && order[1].includes("second"), order.join(" | "));
  await emit({ event: "meeting", state: "idle" });
});

await test("an earlier meeting finishing does not end the current recording; finalizing resyncs", async () => {
  await emit({ event: "meeting", state: "recording", path: "/m/f", started: new Date().toISOString() });
  await page.locator(".record-btn.on").waitFor();
  await emit({ event: "meeting", state: "saved", path: "/m/older", title: "Older", summary: "/m/older/summary.md", stats: {} });
  await page.locator(".notice.saved", { hasText: "Older" }).waitFor();
  expect(await page.locator(".record-btn.on").count() === 1, "still recording");
  await page.locator(".notice.saved .icon-btn").click();
  await emit({ event: "meeting", state: "idle" });
  await emit({ event: "meeting", state: "finalizing" });       // status after a window reload
  await page.locator(".record-btn", { hasText: "Saving" }).waitFor();
  await emit({ event: "meeting", state: "idle" });              // e.g. the engine restarted meanwhile
  await page.locator(".record-btn", { hasText: "Record" }).waitFor();
});

await test("two meetings finishing: the first saved one does not end 'Saving…' early", async () => {
  await emit({ event: "meeting", state: "finalizing", path: "/m/g1" });
  await emit({ event: "meeting", state: "finalizing", path: "/m/g2" });
  await emit({ event: "meeting", state: "saved", path: "/m/g1", title: "G1", summary: "/m/g1/summary.md", stats: {} });
  await page.locator(".notice.saved", { hasText: "G1" }).waitFor();
  expect(await page.locator(".record-btn", { hasText: "Saving" }).count() === 1, "still saving the second");
  await emit({ event: "meeting", state: "saved", path: "/m/g2", title: "G2", summary: "/m/g2/summary.md", stats: {} });
  await page.locator(".record-btn", { hasText: "Record" }).waitFor();
  await page.locator(".notice.saved .icon-btn").click();
});

await test("no console errors", async () => {
  expect(consoleErrors.length === 0, consoleErrors.join(" | "));
});

await browser.close();
vite.kill();
const failed = results.filter(([, ok]) => !ok).length;
console.log(`\nUI E2E: ${results.length - failed} passed, ${failed} failed  (screenshots: app/e2e/screenshots)`);
process.exit(failed ? 1 : 0);
