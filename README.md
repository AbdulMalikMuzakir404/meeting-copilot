# Meeting Copilot

A desktop assistant for live meetings and presentations (macOS now, Windows next). It studies your documents once,
then answers questions you hold a key for — or type — using Claude (your Claude subscription, or an API key) or OpenAI.

## Run (development, macOS)

```bash
./scripts/build_native.sh          # audio + hotkey helper
cd app && bun install && bun run tauri dev
```
Needs: Rust, bun, uv, Claude Code logged in (or an API key), and permissions for the terminal:
Screen & System Audio Recording, Input Monitoring.

## Test

```bash
./scripts/test_all.sh
```

## Layout

```
engine/        Python engine (knowledge, ai, speech, attachments, capture, session, server)
app/           Tauri app: src-tauri/ (Rust shell) and src/ (React UI)
native/macos/  syscap.swift: system audio + global hold keys
tests/         unit/ (incl. architecture rules) and e2e/
scripts/       build and test runners
```
See [ARCHITECTURE.md](ARCHITECTURE.md) for modules, rules, the app↔engine protocol and how to extend it.

## Build an installer (macOS)

```bash
./scripts/build_engine.sh                       # frozen engine → dist/engine (no Python needed on the user's Mac)
cd app && bun run tauri build                    # → src-tauri/target/release/bundle/dmg/*.dmg
VITE_PUBLIC_BUILD=1 bun run tauri build          # public build: hides the Claude-subscription provider
```
Notes: the build has no Apple Developer signature yet, so on first open users go to System Settings → Privacy &
Security → Open Anyway. First launch compiles Metal shaders (~40 s, once); later launches take a few seconds.
The speech model (~1.6 GB) downloads on first use.
