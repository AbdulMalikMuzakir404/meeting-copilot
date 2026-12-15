# Security

Meeting Copilot is open source (MIT). The source being public is by design — it means you can read exactly
what the app does with your microphone, screen and meeting data. This document is about the **integrity of the
shipped app**: making sure the copy you run is the one the author built, and unmodified.

## What protects you

- **Keys and data stay local.** Your AI API key is stored in the macOS Keychain, never in the app bundle, never
  committed, never sent anywhere except your chosen AI provider. Transcripts, recordings and knowledge live
  only in your `Meeting Copilot` folder on your Mac.
- **Verifiable downloads.** Every release ships a `SHA256SUMS` file, published in **two** independent places:
  committed in the git repo at the release tag, and attached to the GitHub release. To run against it:

  ```sh
  # from a checkout of the repo at the matching tag, or with SHA256SUMS downloaded next to the DMG
  ./scripts/verify_release.sh ~/Downloads/Meeting-Copilot_X_macOS-AppleSilicon.dmg
  ```

  It checks the DMG and the binaries inside the `.app` against `SHA256SUMS`, and confirms the code signature is
  intact.
- **In-place edits are rejected.** The app and its engine are signed with the macOS **hardened runtime**. If
  someone edits a shipped binary, its signature breaks and macOS refuses to launch it. You can see this:

  ```sh
  cp -R "/Applications/Meeting Copilot.app" /tmp/mc-test.app
  printf 'x' | dd of="/tmp/mc-test.app/Contents/Resources/engine/meeting-copilot-engine" bs=1 seek=1024 conv=notrunc
  codesign --verify --deep --strict /tmp/mc-test.app   # now FAILS
  ```

## What does NOT protect you (be honest with yourself)

- **This app is not notarized.** Notarization and a Gatekeeper-trusted identity require a paid Apple Developer
  account, which this project does not have. So on first launch macOS shows the "unidentified developer"
  warning, and `spctl` reports the app as unnotarized. That is expected.
- **A re-signed fake cannot be stopped from here.** Because there is no trusted Developer ID, someone could
  take the app, modify it, re-sign it with *their own* ad-hoc identity, and publish it with *their own*
  checksum. No measure inside this repo can prevent that. Your defence is to **download only from the official
  GitHub releases page** and verify with `verify_release.sh`. If you got the app from anywhere else, treat it
  as untrusted.
- **Obfuscation is not a security control here.** The frontend is minified and the engine bytecode is stripped,
  but the full source is public, so none of this hides logic. It is not relied on for safety.

## Reporting a vulnerability

Please report security issues privately via the repository's **Security → Report a vulnerability** (GitHub
private advisories), or open a minimal issue asking for a contact if that is unavailable. Do not include real
API keys or personal meeting data in a report.
