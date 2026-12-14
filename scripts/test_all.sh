#!/bin/bash
# Runs every test layer and prints a summary. Exit code 0 only when all pass.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$HOME/.cargo/bin:$PATH"
declare -a NAMES RESULTS
run() {  # run <name> <command...>
  echo; echo "▶ $1"
  if (cd "$ROOT" && "${@:2}"); then RESULTS+=("PASS"); else RESULTS+=("FAIL"); fi
  NAMES+=("$1")
}
run "A. engine unit + architecture"   uv run pytest -q
run "B. engine E2E (Claude, real)"    uv run pytest -m e2e -q
run "C. UI E2E + frontend rules"     bash -c "cd app && bunx tsc --noEmit -p . && node e2e/architecture.check.mjs && node e2e/ui.e2e.mjs && node e2e/public.e2e.mjs && VITE_PUBLIC_BUILD=1 bunx vite build >/dev/null && node e2e/csp.check.mjs"
run "D. full-app smoke (Tauri+audio)" ./scripts/e2e_app.sh
run "E. Rust tests"                   bash -c "cd app/src-tauri && cargo test --quiet 2>&1 | grep -E 'test result' ; cargo test --quiet >/dev/null 2>&1"
echo; echo "════════ SUMMARY ════════"
fail=0
for i in "${!NAMES[@]}"; do printf '  %-34s %s\n' "${NAMES[$i]}" "${RESULTS[$i]}"; [ "${RESULTS[$i]}" = PASS ] || fail=1; done
[ $fail = 0 ] && echo "ALL TESTS PASSED" || echo "SOME TESTS FAILED"
exit $fail
