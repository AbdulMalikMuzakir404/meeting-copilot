#!/bin/bash
# Write SHA256SUMS for a release: the DMG and the signed binaries inside its .app, so a download can be
# verified against it (see scripts/verify_release.sh). Commit this file at the tag AND attach it to the
# GitHub release, so the two copies must agree.
#   Usage: scripts/release_manifest.sh <path-to.dmg> [path-to.app]
# Without the .app, the DMG is mounted read-only to read the binaries.
set -euo pipefail

DMG="${1:?usage: release_manifest.sh <path-to.dmg> [path-to.app]}"
[ -f "$DMG" ] || { echo "not a file: $DMG" >&2; exit 1; }
OUT="$(cd "$(dirname "$DMG")" && pwd)/SHA256SUMS"

APP="${2:-}"
MOUNT=""
cleanup() { [ -n "$MOUNT" ] && hdiutil detach "$MOUNT" -quiet 2>/dev/null || true; }
trap cleanup EXIT

if [ -z "$APP" ]; then
  MOUNT="$(mktemp -d)"
  hdiutil attach "$DMG" -nobrowse -readonly -mountpoint "$MOUNT" -quiet
  APP="$(find "$MOUNT" -maxdepth 1 -name '*.app' -print -quit)"
fi
[ -n "$APP" ] && [ -d "$APP" ] || { echo "no .app found (pass it as the 2nd argument)" >&2; exit 1; }

# Hash one file into "<hash>  <label>", aborting (set -e) if the file is missing rather than writing an empty
# hash that verify would then skip.
line() {  # line <file> <label>
  local h
  h="$(shasum -a 256 "$1" | cut -d' ' -f1)"
  [ ${#h} -eq 64 ] || { echo "could not hash: $1" >&2; exit 1; }
  printf '%s  %s\n' "$h" "$2"
}

TMP="$OUT.tmp.$$"
{
  line "$DMG" "$(basename "$DMG")"
  line "$APP/Contents/MacOS/Meeting Copilot" "app/Contents/MacOS/Meeting Copilot"
  line "$APP/Contents/Resources/engine/meeting-copilot-engine" "app/Contents/Resources/engine/meeting-copilot-engine"
  line "$APP/Contents/Resources/engine/syscap" "app/Contents/Resources/engine/syscap"
} > "$TMP"
mv "$TMP" "$OUT"

echo "wrote $OUT"
cat "$OUT"
