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
fi
du -sh "$ROOT/dist/engine"
