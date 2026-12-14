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
