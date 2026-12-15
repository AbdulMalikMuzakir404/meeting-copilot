#!/bin/bash
# Verify a Meeting Copilot download is the exact build the author published, and is unmodified.
#   Usage: scripts/verify_release.sh <path-to.dmg | path-to.app> [path-to-SHA256SUMS]
#
# The ONLY trust anchor is SHA256SUMS obtained independently of the download — from the git repo at the
# release tag, or the release page over HTTPS. The code signature is NOT a backstop: this build is ad-hoc
# signed (no paid Apple Developer ID), so anyone could modify the app and re-sign it ad-hoc, and
# `codesign --verify` would still pass. So: no trusted SHA256SUMS → this script reports UNVERIFIED and fails.
# See SECURITY.md.
set -euo pipefail

TARGET="${1:?usage: verify_release.sh <path-to.dmg | path-to.app> [SHA256SUMS]}"
[ -e "$TARGET" ] || { echo "not found: $TARGET" >&2; exit 2; }

DMG="" APP="" MOUNT="" rc=0
cleanup() { [ -n "$MOUNT" ] && hdiutil detach "$MOUNT" -quiet 2>/dev/null || true; }
trap cleanup EXIT INT TERM

# Locate SHA256SUMS. Prefer the one the user passed; otherwise look next to the target and in the cwd, but warn
# — an attacker who controls the download location controls a SHA256SUMS sitting next to it.
SUMS="${2:-}"
AUTO=0
if [ -z "$SUMS" ]; then
  for c in "$(dirname "$TARGET")/SHA256SUMS" "$(pwd)/SHA256SUMS"; do [ -f "$c" ] && { SUMS="$c"; AUTO=1; break; }; done
fi

sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
# Exact-match lookup: lines are "<64 hex>  <label>"; the label may contain spaces, so compare it exactly.
want_hash() { awk -v l="$1" 'length($0) > 66 && substr($0,1,64) ~ /^[0-9a-f]{64}$/ && substr($0,67)==l { print substr($0,1,64); exit }' "$SUMS"; }
check() {  # check <label> <file>
  local want got
  if [ ! -f "$2" ]; then echo "  ✗ $1: file missing from the bundle"; rc=1; return; fi
  want="$(want_hash "$1")"
  if [ -z "$want" ]; then echo "  ✗ $1: not listed in SHA256SUMS"; rc=1; return; fi
  got="$(sha "$2")"
  if [ "$want" = "$got" ]; then echo "  ✓ $1"; else echo "  ✗ $1  (expected $want, got $got)"; rc=1; fi
}

echo "Integrity (SHA-256):"
if [ -z "$SUMS" ] || [ ! -f "$SUMS" ]; then
  echo "  ✗ no SHA256SUMS provided — cannot verify this download."
  echo "    Get it from the release tag in the repo or the GitHub release page, then:"
  echo "      verify_release.sh \"$TARGET\" /path/to/SHA256SUMS"
  rc=2
else
  [ "$AUTO" = 1 ] && echo "  note: using $SUMS found next to the file — make sure it came from the author, not the download."
  echo "  using $SUMS"
  # Hash the DMG file itself BEFORE mounting it.
  case "$TARGET" in
    *.dmg) DMG="$TARGET"; check "$(basename "$DMG")" "$DMG" ;;
  esac
  # Reach the .app (mount the DMG read-only, or use the .app directly).
  case "$TARGET" in
    *.dmg)
      MOUNT="$(mktemp -d)"
      hdiutil attach "$DMG" -nobrowse -readonly -mountpoint "$MOUNT" -quiet
      APP="$(find "$MOUNT" -maxdepth 1 -type d -name '*.app' -print -quit)" ;;
    *.app) APP="$TARGET" ;;
    *) echo "  ✗ give a .dmg or a .app" >&2; exit 2 ;;
  esac
  if [ -z "$APP" ] || [ ! -d "$APP" ]; then
    echo "  ✗ no .app found inside $TARGET"; rc=1
  else
    check "app/Contents/MacOS/Meeting Copilot" "$APP/Contents/MacOS/Meeting Copilot"
    check "app/Contents/Resources/engine/meeting-copilot-engine" "$APP/Contents/Resources/engine/meeting-copilot-engine"
    check "app/Contents/Resources/engine/syscap" "$APP/Contents/Resources/engine/syscap"
  fi
fi

if [ -n "$APP" ] && [ -d "$APP" ]; then
  echo "Code signature (a secondary signal — NOT proof of authenticity on its own; see the note above):"
  if codesign --verify --deep --strict "$APP" 2>/dev/null; then
    echo "  • signature is internally intact (the bundle was not edited after it was signed)"
  else
    echo "  ✗ signature INVALID — this copy was modified after signing, or is corrupt"
    rc=1
  fi
  echo "Gatekeeper (informational — this build is intentionally unnotarized, so 'rejected' is expected):"
  spctl -a -vv -t install "$APP" 2>&1 | sed 's/^/  /' || true
fi

echo
case "$rc" in
  0) echo "RESULT: OK — matches the published SHA256SUMS and is unmodified." ;;
  2) echo "RESULT: UNVERIFIED — could not check against a trusted SHA256SUMS. Do not trust this copy yet." ;;
  *) echo "RESULT: FAILED — this copy does not match what the author published. Do not run it. See SECURITY.md." ;;
esac
exit "$rc"
