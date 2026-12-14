# Contributing to Meeting Copilot

Thanks for helping! Bug reports, ideas and pull requests are all welcome.

## Set up (macOS, Apple Silicon)

You need [uv](https://docs.astral.sh/uv/), [bun](https://bun.sh), [Rust](https://rustup.rs) and Xcode command line tools.
[Claude Code](https://claude.com/claude-code) logged in is optional (lets you test with your Claude subscription);
otherwise use an Anthropic or OpenAI API key in Settings.

```bash
git clone https://github.com/AbdulMalikMuzakir404/meeting-copilot && cd meeting-copilot
uv sync                              # Python engine + dev tools
./scripts/build_native.sh            # macOS audio + hotkey helper
cd app && bun install && bun run tauri dev
```
Grant your terminal **Screen & System Audio Recording** and **Input Monitoring** (System Settings → Privacy & Security).

Windows support is in progress (see the roadmap issue); capture code lives in `engine/capture/`.

## Find your way around

Read [ARCHITECTURE.md](ARCHITECTURE.md): module map, the rules between modules, the app ↔ engine protocol and
step-by-step recipes (new AI provider, new platform, new command, new settings page, new UI language).

## Tests

| Command | What | Needs |
|---|---|---|
| `uv run pytest` | engine unit tests + architecture rules | nothing |
| `cd app && bunx tsc --noEmit -p . && node e2e/architecture.check.mjs && node e2e/ui.e2e.mjs` | UI E2E (Playwright, Tauri stubbed) + frontend layer rules | `bunx playwright install chromium` once |
| `cd app && VITE_PUBLIC_BUILD=1 bunx vite build && node e2e/public.e2e.mjs && node e2e/csp.check.mjs` | public build + production CSP | same |
| `cd app/src-tauri && cargo test` | Rust tests | nothing |
| `uv run pytest -m e2e` | engine end-to-end through a real AI | Claude Code logged in, macOS `say` |
| `MEETING_COPILOT_ENGINE_BIN=$PWD/dist/engine/meeting-copilot-engine uv run pytest -m e2e` | the same, against the frozen engine (after `./scripts/build_engine.sh`) | same |
| `./scripts/e2e_app.sh` | full app: Tauri + audio + hotkey + AI | a Mac with the permissions above |
| `./scripts/test_all.sh` | everything | all of the above |

CI (GitHub Actions, macOS Apple Silicon) runs the first three on every pull request. Please run the last ones locally when you touch the engine, capture
or the Rust shell.

## Pull requests

- One change per PR, with a short description of why.
- Keep the module rules (the architecture tests fail otherwise).
- New behaviour comes with a test; UI changes with a screenshot.
- Never commit API keys, `.env*` files or personal data.

## Code of conduct

Be kind and constructive. Harassment of any kind is not tolerated.
