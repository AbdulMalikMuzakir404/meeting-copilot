#!/bin/bash
# Full-app smoke test on macOS: real Tauri shell + engine + system-audio capture + global hold key + Claude.
# Holds right Option (synthetic key event) while `say` speaks a question, then expects an answer.
# Needs: Screen & System Audio Recording + Input Monitoring for the terminal, Claude Code logged in.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$(mktemp -t mc-e2e).jsonl"
INPUT="$LOG.input"; : > "$INPUT"
export PATH="$HOME/.cargo/bin:$PATH"
fail() { echo "  ✗ $1"; tail -5 "$LOG" 2>/dev/null | cut -c1-200; cleanup; exit 1; }
cleanup() {
  pkill -f "target/debug/meeting-copilot" 2>/dev/null; pkill -f "tauri dev" 2>/dev/null
  pkill -f "app/node_modules/.bin/vite" 2>/dev/null; sleep 4
}
wait_for() {  # wait_for <regex> <seconds>
  for _ in $(seq 1 "$2"); do grep -q -E "$1" "$LOG" 2>/dev/null && return 0; sleep 1; done; return 1
}

swiftc -O "$ROOT/native/macos/testing/presskey.swift" -o "$ROOT/native/macos/bin/presskey" 2>/dev/null || fail "build presskey"
"$ROOT/scripts/build_native.sh" >/dev/null || fail "build syscap"
cleanup
echo "  … starting app (log: $LOG)"
(cd "$ROOT/app" && MEETING_COPILOT_E2E_LOG="$LOG" MEETING_COPILOT_E2E_INPUT="$INPUT" MEETING_COPILOT_TEST_FOLDER=1 bun run tauri dev >"$LOG.tauri" 2>&1 &)
wait_for '"state": "ready"' 300 || fail "app/engine did not reach Ready"
echo "  ✓ app started, engine studied/loaded knowledge and is Ready"
pgrep -f "native/macos/bin/syscap" >/dev/null || fail "audio capture helper not running"
echo "  ✓ system-audio capture + hotkey helper running"

"$ROOT/native/macos/bin/presskey" 61 down; sleep 0.4
say "Why did you use a WeakMap for the Naver sessions?"
sleep 0.5; "$ROOT/native/macos/bin/presskey" 61 up
wait_for '"event": "question"' 60 || fail "no question transcribed after hold-to-talk"
echo "  ✓ hold-to-talk captured and transcribed: $(grep '"event": "question"' "$LOG" | tail -1 | python3 -c 'import json,sys; print(json.loads(sys.stdin.read())["text"])')"
wait_for '"event": "answer_done"' 120 || fail "no answer"
grep '"event": "answer_done"' "$LOG" | tail -1 | python3 -c 'import json,sys; e=json.loads(sys.stdin.read()); assert "weakmap" in e["text"].lower(), e["text"]' \
  || fail "answer does not use the knowledge"
echo "  ✓ answered from the knowledge through Claude"

# Crash recovery: kill the engine; the app must restart it, re-apply settings and answer again.
APPLOG="$HOME/Library/Application Support/Meeting Copilot/logs/app.log"
readies=$(grep -c '"state": "ready"' "$LOG"); answers=$(grep -c '"event": "answer_done"' "$LOG")
pkill -9 -f "python -m engine"
for _ in $(seq 1 120); do [ "$(grep -c '"state": "ready"' "$LOG")" -gt "$readies" ] && break; sleep 1; done
[ "$(grep -c '"state": "ready"' "$LOG")" -gt "$readies" ] || fail "engine was not restarted after a crash"
tail -5 "$APPLOG" | grep -q "engine exited unexpectedly" || fail "crash not written to app.log"
echo "  ✓ killed engine was restarted, re-configured and is Ready again (logged in app.log)"
"$ROOT/native/macos/bin/presskey" 61 down; sleep 0.4
say "What did the cookie ablation test find?"
sleep 0.5; "$ROOT/native/macos/bin/presskey" 61 up
for _ in $(seq 1 120); do [ "$(grep -c '"event": "answer_done"' "$LOG")" -gt "$answers" ] && break; sleep 1; done
[ "$(grep -c '"event": "answer_done"' "$LOG")" -gt "$answers" ] || fail "no answer after the restart"
echo "  ✓ answered again after the restart"

# Meeting recording: Record, the "others" speak through the speakers (the real microphone hears them too: echo),
# Stop, then the meeting folder must have a transcript and a summary.
MEET="$(mktemp -d -t mc-meet)"
echo "{\"cmd\":\"meeting_start\",\"folder\":\"$MEET\"}" >> "$INPUT"
wait_for '"state": "recording"' 30 || fail "meeting did not start"
say "We agreed to move the launch to Friday, and Sarah will update the pricing page."
sleep 3
echo '{"cmd":"meeting_stop"}' >> "$INPUT"
wait_for '"state": "saved"' 240 || fail "meeting was not saved"
SAVED="$(ls -d "$MEET"/*/ | head -1)"
grep -qi "friday" "$SAVED/transcript.md" || fail "meeting transcript misses the spoken words"
grep -qiE "friday|jumat" "$SAVED/summary.md" || fail "meeting summary misses the decision"
if grep -q "\*\*Me:\*\*.*[Ff]riday" "$SAVED/transcript.md"; then fail "speaker echo was kept as my words"; fi
echo "  ✓ recorded a meeting: transcript + summary saved, speaker echo filtered ($(basename "$SAVED"))"
rm -rf "$MEET"

cleanup
if pgrep -f "python -m engine" >/dev/null || pgrep -f "native/macos/bin/syscap" >/dev/null; then fail "orphan engine/capture processes after quit"; fi
echo "  ✓ quitting the app stops the engine and capture helper"
echo "APP E2E: passed"
