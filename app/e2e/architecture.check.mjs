// Frontend layer rules (see ARCHITECTURE.md):
//  - only services/* may call Tauri invoke / plugins directly;
//  - shared/* never imports from features/, state/ or services/;
//  - features/* never import from app/.
import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "src");
const files = (d) => readdirSync(d).flatMap((f) => (statSync(path.join(d, f)).isDirectory() ? files(path.join(d, f)) : [path.join(d, f)]))
  .filter((f) => /\.(ts|tsx)$/.test(f));
const problems = [];
for (const f of files(SRC)) {
  const rel = path.relative(SRC, f);
  const layer = rel.split(path.sep)[0];
  const src = readFileSync(f, "utf8");
  const imports = [...src.matchAll(/from\s+"([^"]+)"/g)].map((m) => m[1]);
  const tauriDirect = imports.filter((i) => i === "@tauri-apps/api/core" && /\binvoke\b/.test(src) || i.startsWith("@tauri-apps/plugin-store"));
  if (layer !== "services" && tauriDirect.length) problems.push(`${rel}: calls Tauri directly (${tauriDirect})`);
  const target = (i) => (i.startsWith(".") ? path.relative(SRC, path.resolve(path.dirname(f), i)).split(path.sep)[0] : null);
  for (const i of imports) {
    const t = target(i);
    if (layer === "shared" && ["features", "state", "services", "app"].includes(t)) problems.push(`${rel}: shared imports ${t}`);
    if (layer === "features" && t === "app") problems.push(`${rel}: feature imports app/`);
    if (layer === "services" && ["features", "state", "app"].includes(t)) problems.push(`${rel}: service imports ${t}`);
  }
}
if (problems.length) { console.log("Frontend architecture violations:\n  " + problems.join("\n  ")); process.exit(1); }
console.log("Frontend architecture: OK");
