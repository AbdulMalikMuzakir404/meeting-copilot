# Meeting Copilot — Architecture

Three parts in one repository, talking over one small contract:

```
┌──────────── app/ (Tauri 2) ─────────────┐        JSON lines         ┌──────────── engine/ (Python) ────────────┐
│ React UI  ──invoke──▶ Rust shell ──stdin──────────────────────────▶ │ server → Engine facade → session → leaves │
│           ◀─"engine" event── Rust ◀─stdout─────────────────────────│                                           │
└──────────────────────────────────────────┘                           └───────────── native/macos (syscap) ──────┘
```

## engine/ (Python)

| Module | Job | May import |
|---|---|---|
| `config.py` | `Settings`, data dir (`MEETING_COPILOT_DATA`), `SAMPLE_RATE` | — |
| `events.py` | event + state names (the protocol vocabulary) | — |
| `errors.py` | `classify(exc)` → stable error code (`auth`, `billing`, `rate_limit`, `network`, `timeout`, …) | — |
| `logs.py` | `engine.log` in `<data dir>/logs` (rotating); never question/answer text, documents or keys | — |
| `knowledge/` | collect files (`files.py`), convert to compact Markdown (`extract.py`), study once + cache (`study.py`) | config, events |
| `ai/` | `Provider` interface (`base.py`), prompts, `registry.py`, providers: `claude_code` (subscription), `anthropic`, `openai` | config, events |
| `speech/` | hold-to-talk `Recorder`, `STT` facade, backends (mlx / faster-whisper / OpenAI), `read_wav` | config, events |
| `attachments/` | typed-prompt files: images, videos (frames + transcript), documents | config, events |
| `capture/` | platform audio + global hotkeys (`base.Capture`; `mac.py`) | config, events |
| `skills/` | Agent Skills (`SKILL.md`): built-in answering + meeting skills, the user's own skills folder, matching | — |
| `meeting/` | recording building blocks: `segment.py` (energy VAD), `echo.py` (acoustic + text echo filter), `store.py` (meeting folder, live transcript, audio, recovery), `coach.py` (speaking stats) | — |
| `session/` | one meeting: `Conversation`, `Sessions` (saved conversations), `UsageMeter`, `Assistant` (answering), `LiveInput` (hold-to-talk, screenshot) | leaves |
| `engine.py` | `Engine` facade: wires settings → provider/STT → knowledge → session | everything above |
| `server/` | transport only: `protocol.py` (JSON lines), `worker.py` (job queue), `commands.py` (registry) | `engine`, `events`, `errors`, `logs` |

**Rules** (enforced by `tests/unit/test_architecture.py`):
- the leaves (`knowledge`, `ai`, `speech`, `attachments`, `capture`) never import each other; cross-module needs are
  injected as callables (e.g. `attachments.prepare(paths, transcribe, extract)`);
- nothing imports `server`; `server` only talks to the `Engine` facade.

## app/src-tauri/src (Rust)

| Module | Job |
|---|---|
| `lib.rs` | builder wiring only (plugins, state, setup, command list, exit) |
| `engine.rs` | spawn the engine, `engine_send`, forward events, E2E log hook, shutdown, restart after a crash (max 3/min) |
| `window.rs` | floating level (incl. full-screen Spaces on macOS), placement on the cursor's display, `set_private` |
| `screen.rs` | `capture_screen` (without the overlay in it) |
| `dialog.rs` | `pick_paths` (standalone panel; drops the overlay below it while open) |
| `secrets.rs` | `secret_get` / `secret_set` (OS keychain) |
| `files.rs` | cache paths, `save_temp`, `sanitize_ext`, `allow_preview` (adds one user file to the asset scope) |
| `permissions.rs` | macOS Screen Recording / Input Monitoring: status, request, open the Privacy pane, `restart_app` |
| `logs.rs` | `app.log` next to `engine.log`, `app_info` (version, platform, log tail), `open_logs_folder` |

Security (the web view is treated as untrusted, in case of a future XSS):
- CSP in `tauri.conf.json`: only the app's own scripts/styles, `asset:` images and IPC; `app/e2e/csp.check.mjs`
  renders the production build under it. Capabilities: `core`, `store`, `opener` for https links.
- API keys: the UI can save a key (`secret_set`) and ask whether one exists (`secret_status`) but never read it;
  `engine_send` adds the keys to `configure` from the keychain (`with_keys`).
- Asset scope is the app cache only; `allow_preview` admits existing image/video files one by one. Pastes are capped
  at 25 MB.
- Engine input: non-object commands are rejected; paths from the UI must be regular files under a size cap
  (`checked_file`); broken attachments/knowledge files are skipped, not fatal (`tests/unit/test_security.py`, incl.
  a 500-line fuzz test).
- Claude Code runs with `--tools "" --safe-mode` and without API-key env vars, so text in documents or prompts
  cannot run commands (unit test + real E2E `test_11_prompt_injection…`).

## app/src (React + TypeScript)

| Folder | Job |
|---|---|
| `app/` | composition root (`App.tsx`) + global styles (`styles/tokens.css`, `base.css`) |
| `services/` | the only code that calls Tauri: `engine.ts` (typed commands/events), `native.ts`, `settingsStore.ts` |
| `state/` | hooks: `useEngineSession` (status, answer stream, usage, notices, AI test, restart), `useAttachments`, `usePermissions`; `diagnostics.ts` |
| `shared/config/` | settings type + defaults, models, keys, languages, file helpers |
| `shared/errors.ts` | engine error code → i18n title, hint and the action that fixes it |
| `shared/i18n/` | `t()`, `en.ts` (source of keys), `id.ts` |
| `shared/ui/` | app-agnostic controls: `Select`, `Switch`, `Segmented`, `Field`, `OptionCard` + `ui.css` |
| `features/overlay/` | the meeting overlay: `TopBar`, `QaCards`, `AttachmentChips`, `Composer`, `ActionBar`, `NoticeCard` + `PermissionBanner` |
| `features/onboarding/` | first-run wizard (`Onboarding` + `steps/*`): welcome, connect AI, permissions, knowledge, try it |
| `features/settings/` | `SettingsPanel` + `sections/*` (one per page) + `widgets/*` |

**Rules** (enforced by `app/e2e/architecture.check.mjs`): only `services/` calls Tauri; `shared/` imports nothing from
`features/`, `state/`, `services/`; `services/` imports nothing from `features/`/`state/`; features never import `app/`.

## Protocol (app ↔ engine)

Commands (stdin, one JSON object per line, field `cmd`):

| cmd | fields | effect |
|---|---|---|
| `configure` | `settings`, `keys` (added by the Rust shell) | apply settings, build provider + speech-to-text; runs in order with learn and answers |
| `learn` | `relearn?`, `capture?` | study knowledge (cached; none = general answers), load speech model, start capture → `status: ready`. Repeats while one is queued are merged |
| `ask` | `text`, `attachments?: paths[]` | typed prompt (+ pending screenshot) |
| `ask_wav` | `path`, `image_path?` | spoken question from a WAV file (tests) |
| `press` / `release` | — | hold-to-talk from the UI button (hotkeys do the same inside the engine) |
| `attach_image` / `clear_image` | `path` | screenshot for the next question |
| `cancel` | — | stop the running answer |
| `claude_status` / `claude_login` | — | Claude Code (subscription) state / login |
| `test_ai` | — | tiny round-trip to the configured AI → `ai_test{ok,code?,message?}` |
| `diagnostics` | — | tail of `engine.log` → `diagnostics{log}` |
| `shutdown` | — | stop |

Events (stdout, field `event`): `status{state,text}` · `configured` · `learned` · `knowledge{files,tokens}` ·
`claude_status{installed,logged_in,subscription}` · `question{text,turn,attachments}` · `answer_delta{text,turn}` ·
`answer_done{text,turn,usage,session}` · `image_attached{attached}` · `screenshot_request` · `warning{message,code?}` · `error{message,code,cmd}` · `ai_test` · `diagnostics`.
The Rust shell adds `engine_restarted` after it restarts a crashed engine (the UI then re-sends `configure` + `learn`).
States: `starting, loading, learning, ready, recording, processing, error`. Types: `app/src/services/engine.ts`.

## Answer quality: prompt, skills, advisor

- `ai/prompts.py` holds the answer brief (what comes in, truth rules, length per response style, language).
  The **skills** carry the delivery: `spoken-answer` (always) plus `explain-concept`, `defend-decision`,
  `tricky-or-unknown`, `numbers-and-results`. They go in the cached system prompt; the user's own skills are matched
  to each question by description and added to that question only (the cached prefix stays the same).
- **Answer modes** (setting `tone`, `prompts.TONES`): the register and framing (formal, informal, technical, simple,
  pitch, interview; default normal). The full rule is in the cached system prompt and a one-line reminder goes next
  to each question (`TONE_REMINDERS`). Length stays with the response style. The overlay switch only sends
  `configure` (no re-study).
- The **advisor** (`ai/providers/anthropic.py`, Anthropic API only) lets the answering model consult Claude Fable
  once before writing. Setting `advisor`: off / study (study notes + meeting summaries, default) / all.
- `tests/eval/answer_quality.py` grades real answers (16 questions, id + en) with a judge model:
  `uv run python -m tests.eval.answer_quality <label>`; `--rejudge` grades saved answers again. Results:
  `tests/eval/results/`. Baseline → current prompt: naturalness 2.00 → 3.88 (Sonnet), grounded 14 → 14/16,
  language 15 → 16/16; Fable 5.2: 3.94, 16/16, 16/16 but ~12 s to the first word.

## Meeting recording

`session/meeting.py` `MeetingRecorder`: system audio (others) comes from the running capture, the microphone (me)
from `syscap --mic` (started only while recording). Each stream is cut into utterances; one transcription thread
shares the speech model with hold-to-talk (`Assistant.stt_lock`). "Me" utterances wait until the others' stream has
caught up and are dropped when they are speaker echo (same loudness pattern as the system audio, or the same words).
On Stop the engine summarizes on its own thread (`meeting-summary` skill, advisor if on), drafts the follow-up,
computes coach stats, encodes `audio.m4a` (left me, right others) and renames the folder after the AI title.
`meta.json` stays `recording` until then, so a quit or crash is finished on the next launch. Saved summaries are
added to the system prompt as PAST MEETINGS when `meeting_memory` is on.
Commands: `meeting_start` / `meeting_stop` / `meetings_list`; events `meeting{state}`, `transcript`, `meetings`.

## Sessions

The follow-up memory (`Conversation`, last 4 Q&A) belongs to one session, so one meeting's questions never reach
the next. A new session starts at launch, when a recording starts, when the user picks "New session", and when a
question comes after 30 minutes without one. `session/sessions.py` saves each session with an answer as
`<data>/sessions/<id>.json` (newest 100 kept). Continuing a session puts its last 4 Q&A back. A switch cancels a
running answer first, and `Conversation.record` checks the turn under its lock, so an answer never lands in the
wrong session. Commands: `sessions_list` / `session_get{id}` / `session_new` / `session_resume{id}` /
`session_delete{id}`; events `sessions{sessions,active}`, `session{session}`. UI: a chip in the top bar lists
them, and a drawer in the overlay shows one.

## How to extend

- **New AI provider**: `engine/ai/providers/<name>.py` with `ask(...)` per `ai/base.Provider`; add a branch in
  `ai/registry.py`; add its models to `app/src/shared/config/models.ts` and an option card in `AiSection.tsx`.
- **New platform capture (Windows)**: `engine/capture/windows.py` implementing `capture/base.Capture`; select it in
  `capture/__init__.py`. Rust/React need no change.
- **New command**: a handler with `@command("name")` in `engine/server/commands.py` (+ an `Engine` method), document
  it above, add a typed sender in the UI.
- **New settings page**: `features/settings/sections/<Name>Section.tsx` taking `SectionProps`; add it to `SECTIONS`
  in `SettingsPanel.tsx` and its title key to `shared/i18n/en.ts` + `id.ts`.
- **New UI language**: `shared/i18n/<code>.ts` with every key of `en.ts`; register it in `shared/i18n/index.ts`.

## Tests

`./scripts/test_all.sh` runs everything: engine unit + architecture rules, engine E2E on the Claude subscription,
UI E2E (Playwright) + frontend layer rules + public-build and CSP checks, the full-app smoke test (Tauri + audio + hotkey + Claude), Rust tests.

## Packaging

- `packaging/engine.spec` + `scripts/build_engine.sh`: PyInstaller onedir build of the engine → `dist/engine/`
  (torch is excluded: mlx-whisper never imports it; numba/llvmlite/scipy are excluded too — mlx-whisper needs them
  only for word timestamps, and `packaging/engine_main.py` stubs them so its import still works). Symlinks are flattened at build time because Tauri copies
  resources without them; MLX's `mlx.metallib` is moved next to the root `libmlx.dylib` that gets loaded.
- `app/src-tauri/tauri.conf.json` bundles `dist/engine/` as the `engine/` resource; `engine.rs` runs it in release
  builds and `uv run python -m engine` in development.
- `packaging/icon/make_icon.py` draws the app icon; `bunx tauri icon` generates every size.
- `VITE_PUBLIC_BUILD=1` hides the Claude-subscription provider (Anthropic does not allow third-party apps to offer
  claude.ai login without approval).
- macOS identity: the executable is `Contents/MacOS/Meeting Copilot` (`mainBinaryName`) and the whole bundle is
  signed (`bundle.macOS.signingIdentity`, ad hoc by default) so privacy settings show "Meeting Copilot" with its icon.
  Ad-hoc grants only match that exact build. `scripts/sign_identity.sh` creates a local self-signed certificate;
  with `APPLE_SIGNING_IDENTITY="Meeting Copilot Local"` the app and helpers (`syscap`, engine) keep one identity, so
  permissions survive rebuilds on that Mac. `Info.plist` adds the screen-capture usage text.
