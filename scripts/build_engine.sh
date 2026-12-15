#!/bin/bash
# Builds the engine sidecar into dist/engine/ (frozen Python + native helpers). Used by the Tauri bundle.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/packaging"
uv run --project "$ROOT" pyinstaller engine.spec --noconfirm --clean --distpath "$ROOT/dist" --workpath "$ROOT/build/pyinstaller" \
  --log-level WARN
# Tauri copies bundle resources without symlinks. Make the build look exactly like that already (so what we test
# here is what ships), then keep MLX's Metal kernels next to the libmlx.dylib that actually gets loaded.
cp -RL "$ROOT/dist/engine" "$ROOT/dist/engine.flat" && rm -rf "$ROOT/dist/engine" && mv "$ROOT/dist/engine.flat" "$ROOT/dist/engine"
if [ "$(uname)" = "Darwin" ]; then
  mv "$ROOT/dist/engine/_internal/mlx/lib/mlx.metallib" "$ROOT/dist/engine/_internal/mlx.metallib"
  "$ROOT/scripts/build_native.sh" >/dev/null
  cp "$ROOT/native/macos/bin/syscap" "$ROOT/dist/engine/syscap"
  # Stable code identities for the helpers. APPLE_SIGNING_IDENTITY (e.g. the local "Meeting Copilot Local" certificate
  # from scripts/sign_identity.sh) keeps macOS permissions across rebuilds; without it they are signed ad hoc.
  ID="${APPLE_SIGNING_IDENTITY:--}"
  # Hardened runtime: editing a shipped binary breaks its signature and macOS then refuses to launch it.
  # - syscap captures the microphone (AVAudioEngine), which hardened runtime blocks without the audio-input
  #   entitlement — reuse the app's Entitlements.plist, which already grants exactly that.
  # - the engine is PyInstaller (unsigned bundled libs, CPython/Metal executable memory), so it needs the
  #   library-validation / executable-memory relaxations in EngineEntitlements.plist.
  # (stderr is left visible on purpose: with `set -e` a silent codesign failure would abort with no reason.)
  codesign -f -s "$ID" --options runtime --entitlements "$ROOT/app/src-tauri/Entitlements.plist" \
    -i id.my.abdulmalikmuzakir.meetingcopilot.syscap "$ROOT/dist/engine/syscap"
  codesign -f -s "$ID" --options runtime --entitlements "$ROOT/app/src-tauri/EngineEntitlements.plist" \
    -i id.my.abdulmalikmuzakir.meetingcopilot.engine "$ROOT/dist/engine/meeting-copilot-engine"
fi
du -sh "$ROOT/dist/engine"
