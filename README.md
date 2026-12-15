<p align="center"><img src="packaging/icon/icon.png" width="112" alt=""></p>

# Meeting Copilot

A desktop assistant for live meetings and presentations. Give it your documents once — slides, reports, notes, an
Obsidian folder — and while someone asks you a question, **hold one key**: it listens to the meeting, understands the
question and shows you a short answer from *your* material.

- **Hold-to-ask** on the meeting audio (Zoom, Meet, Teams…) — no bot joins your call
- **Learns your knowledge once** (docx, pdf, pptx, md, txt, Obsidian) and remembers it
- **Type a question** and attach images, videos or files; **capture the screen** for visual questions
- **Any language**: pick the meeting language and the answer language (e.g. English questions, Indonesian answers)
- **Your AI, your key**: Anthropic (Claude) or OpenAI; your keys stay in the OS keychain
- Speech-to-text runs **on your computer** (Whisper)
- Optional **private overlay** that hides the window from screen sharing
- **Record a meeting** (Start/Stop): your voice and the others, live transcript, then an AI summary, follow-up
  draft, speaking-coach stats and the audio, saved in its own folder; ask later about past meetings
- **Skills**: natural spoken answers out of the box; add your own Agent Skills (`SKILL.md`)
- **Sessions**: each meeting keeps its own conversation; read back or continue earlier sessions from the top bar
- **Answer modes**: Normal, Formal, Informal, Technical, Simple, Pitch, Interview: switch from the overlay's top bar

> **Status: v0.1 beta** — macOS on Apple Silicon. Windows is in progress. Feedback very welcome.

## Install (macOS, Apple Silicon)

1. Download the `.dmg` from the [latest release](https://github.com/AbdulMalikMuzakir404/meeting-copilot/releases).
2. Open it and drag **Meeting Copilot** to **Applications**.
3. Open the app. The beta is not yet signed by Apple, so macOS blocks it the first time:
   go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway**.
4. A short setup guides you through the rest: paste an [Anthropic](https://console.anthropic.com) or
   [OpenAI](https://platform.openai.com) API key and test it, allow **Screen & System Audio Recording** (to hear the
   meeting) and **Input Monitoring** (for the hold key), add your documents and try a first question.

**Permissions keep turning off?** Each beta update is a new build to macOS, so it may ask again. If System Settings
lists an entry called **app** (from v0.1.0), select it, click **−**, then allow **Meeting Copilot**.

Something not working? **Settings → General → Copy diagnostics** and paste it into an
[issue](https://github.com/AbdulMalikMuzakir404/meeting-copilot/issues). It leaves out your questions, answers and keys
and hides file paths; have a quick look before posting.

Requirements: macOS 13+, Apple Silicon (M1 or newer), ~2 GB free disk for the speech model (downloaded on first use).
The very first launch takes ~40 seconds while macOS prepares the speech model; after that it starts in seconds.

### Verify your download

Each release ships a `SHA256SUMS` file (committed at the tag and attached to the release). To confirm your copy is
the exact, unmodified build the author published:

```sh
./scripts/verify_release.sh ~/Downloads/Meeting-Copilot_X_macOS-AppleSilicon.dmg
```

It checks the hashes and that the code signature is intact. Download only from the official
[releases page](https://github.com/AbdulMalikMuzakir404/meeting-copilot/releases). See [SECURITY.md](SECURITY.md)
for what this does and does not protect against.

## Privacy

Nothing is sent to us — there is no server. Audio is transcribed on your computer. The text of a question, your study
notes, and any screenshot or file you attach are sent to the AI provider you chose (Anthropic or OpenAI) to get the
answer. Settings stay on your computer; API keys stay in your OS keychain.

Please follow the rules of your meeting or event, and ask participants before recording anyone.

## Development

```bash
uv sync && ./scripts/build_native.sh
cd app && bun install && bun run tauri dev
```
Tests: `./scripts/test_all.sh` (details in [CONTRIBUTING.md](CONTRIBUTING.md)).
How the code is organised, the rules between modules and how to extend it: [ARCHITECTURE.md](ARCHITECTURE.md).

```
engine/        Python engine (knowledge, ai, speech, attachments, capture, session, server)
app/           Tauri app: src-tauri/ (Rust shell) and src/ (React UI)
native/macos/  syscap.swift: system audio + global hold keys
packaging/     PyInstaller spec, app icon
tests/         unit/ (incl. architecture rules) and e2e/
scripts/       build and test runners
```

### Build an installer

```bash
./scripts/build_engine.sh                          # frozen engine → dist/engine (no Python needed by users)
cd app && VITE_PUBLIC_BUILD=1 bun run tauri build    # → src-tauri/target/release/bundle/dmg/
./scripts/release_manifest.sh "src-tauri/target/release/bundle/dmg/"*.dmg  # → SHA256SUMS (commit + attach to the release)
```
`VITE_PUBLIC_BUILD=1` hides the Claude-subscription provider, which is meant for personal builds only. The engine
and the app are signed with the macOS hardened runtime, so editing any shipped binary breaks the signature and
macOS refuses to launch it. `SHA256SUMS` lets users verify a download (see [SECURITY.md](SECURITY.md)).

Rebuilding often on your own Mac? Run `./scripts/sign_identity.sh` once and build with
`APPLE_SIGNING_IDENTITY="Meeting Copilot Local"`, so macOS keeps the permissions between builds.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © 2026 Abdul Malik Muzakir
