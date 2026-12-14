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
| `knowledge/` | collect files (`files.py`), convert to compact Markdown (`extract.py`), study once + cache (`study.py`) | config, events |
| `ai/` | `Provider` interface (`base.py`), prompts, `registry.py`, providers: `claude_code` (subscription), `anthropic`, `openai` | config, events |
| `speech/` | hold-to-talk `Recorder`, `STT` facade, backends (mlx / faster-whisper / OpenAI), `read_wav` | config, events |
| `attachments/` | typed-prompt files: images, videos (frames + transcript), documents | config, events |
| `capture/` | platform audio + global hotkeys (`base.Capture`; `mac.py`) | config, events |
| `session/` | one meeting: `Conversation`, `UsageMeter`, `Assistant` (answering), `LiveInput` (hold-to-talk, screenshot) | leaves |
| `engine.py` | `Engine` facade: wires settings → provider/STT → knowledge → session | everything above |
| `server/` | transport only: `protocol.py` (JSON lines), `worker.py` (job queue), `commands.py` (registry) | `engine`, `events` |

**Rules** (enforced by `tests/unit/test_architecture.py`):
- the leaves (`knowledge`, `ai`, `speech`, `attachments`, `capture`) never import each other; cross-module needs are
  injected as callables (e.g. `attachments.prepare(paths, transcribe, extract)`);
- nothing imports `server`; `server` only talks to the `Engine` facade.

## app/src-tauri/src (Rust)

| Module | Job |
|---|---|
| `lib.rs` | builder wiring only (plugins, state, setup, command list, exit) |
| `engine.rs` | spawn the engine, `engine_send`, forward events, E2E log hook, shutdown |
| `window.rs` | floating level (incl. full-screen Spaces on macOS), placement on the cursor's display, `set_private` |
| `screen.rs` | `capture_screen` (without the overlay in it) |
| `dialog.rs` | `pick_paths` (standalone panel; drops the overlay below it while open) |
| `secrets.rs` | `secret_get` / `secret_set` (OS keychain) |
| `files.rs` | cache paths, `save_temp`, `sanitize_ext` |

## app/src (React + TypeScript)

| Folder | Job |
|---|---|
| `app/` | composition root (`App.tsx`) + global styles (`styles/tokens.css`, `base.css`) |
| `services/` | the only code that calls Tauri: `engine.ts` (typed commands/events), `native.ts`, `settingsStore.ts` |
| `state/` | hooks: `useEngineSession` (status, question, answer stream, usage, Claude status), `useAttachments` |
| `shared/config/` | settings type + defaults, models, keys, languages, file helpers |
| `shared/i18n/` | `t()`, `en.ts` (source of keys), `id.ts` |
| `shared/ui/` | app-agnostic controls: `Select`, `Switch`, `Segmented`, `Field`, `OptionCard` + `ui.css` |
| `features/overlay/` | the meeting overlay: `TopBar`, `QaCards`, `AttachmentChips`, `Composer`, `ActionBar` |
| `features/settings/` | `SettingsPanel` + `sections/*` (one per page) + `widgets/*` |

**Rules** (enforced by `app/e2e/architecture.check.mjs`): only `services/` calls Tauri; `shared/` imports nothing from
`features/`, `state/`, `services/`; `services/` imports nothing from `features/`/`state/`; features never import `app/`.

## Protocol (app ↔ engine)

Commands (stdin, one JSON object per line, field `cmd`):

| cmd | fields | effect |
|---|---|---|
| `configure` | `settings`, `keys` | apply settings, build provider + speech-to-text |
| `learn` | `relearn?`, `capture?` | study knowledge (cached), load speech model, start capture → `status: ready` |
| `ask` | `text`, `attachments?: paths[]` | typed prompt (+ pending screenshot) |
| `ask_wav` | `path`, `image_path?` | spoken question from a WAV file (tests) |
| `press` / `release` | — | hold-to-talk from the UI button (hotkeys do the same inside the engine) |
| `attach_image` / `clear_image` | `path` | screenshot for the next question |
| `cancel` | — | stop the running answer |
| `claude_status` / `claude_login` | — | Claude Code (subscription) state / login |
| `shutdown` | — | stop |

Events (stdout, field `event`): `status{state,text}` · `configured` · `learned` · `knowledge{files,tokens}` ·
`claude_status{installed,logged_in,subscription}` · `question{text,turn,attachments}` · `answer_delta{text,turn}` ·
`answer_done{text,turn,usage,session}` · `image_attached{attached}` · `screenshot_request` · `warning` · `error{message,cmd}`.
States: `starting, loading, learning, ready, recording, processing, error`. Types: `app/src/services/engine.ts`.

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
UI E2E (Playwright) + frontend layer rules, the full-app smoke test (Tauri + audio + hotkey + Claude), Rust tests.

## Packaging

- `packaging/engine.spec` + `scripts/build_engine.sh`: PyInstaller onedir build of the engine → `dist/engine/`
  (torch is excluded: mlx-whisper never imports it). Symlinks are flattened at build time because Tauri copies
  resources without them; MLX's `mlx.metallib` is moved next to the root `libmlx.dylib` that gets loaded.
- `app/src-tauri/tauri.conf.json` bundles `dist/engine/` as the `engine/` resource; `engine.rs` runs it in release
  builds and `uv run python -m engine` in development.
- `packaging/icon/make_icon.py` draws the app icon; `bunx tauri icon` generates every size.
- `VITE_PUBLIC_BUILD=1` hides the Claude-subscription provider (Anthropic does not allow third-party apps to offer
  claude.ai login without approval).
