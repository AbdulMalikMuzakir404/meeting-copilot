// The production build under the app's real Content-Security-Policy: every screen must render with zero violations.
import { readFileSync } from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { chromium } from "playwright";
import { APP, STUB } from "./harness.mjs";

const CSP = JSON.parse(readFileSync(path.join(APP, "src-tauri", "tauri.conf.json"), "utf8")).app.security.csp;
const PORT = 1434;
const srv = spawn("bunx", ["vite", "preview", "--port", String(PORT), "--strictPort"], { cwd: APP, stdio: "pipe" });
await new Promise((ok) => srv.stdout.on("data", (d) => String(d).includes("Local") && ok()));

const browser = await chromium.launch();
const violations = [];
async function open(settings) {
  const page = await browser.newPage({ viewport: { width: 600, height: 632 } });
  await page.route("**/*", async (route) => {
    const res = await route.fetch();
    const headers = { ...res.headers() };
    if (route.request().resourceType() === "document") headers["content-security-policy"] = CSP;
    await route.fulfill({ response: res, headers });
  });
  await page.addInitScript(() => document.addEventListener("securitypolicyviolation",
    (e) => (window.__csp = [...(window.__csp ?? []), `${e.violatedDirective} ${e.blockedURI}`])));
  await page.addInitScript(STUB, settings);
  await page.goto(`http://localhost:${PORT}/`);
  await page.waitForFunction(() => window.__handlers?.engine);
  return page;
}
const collect = async (page) => violations.push(...((await page.evaluate(() => window.__csp)) ?? []));

const fresh = await open({});                                  // onboarding (logo image, all steps)
await fresh.locator("h1", { hasText: "Welcome" }).waitFor();
await fresh.waitForFunction(() => document.querySelector(".ob-logo")?.complete);
const logoOk = await fresh.evaluate(() => document.querySelector(".ob-logo").naturalWidth > 0);
await collect(fresh);
const used = await open({ knowledge: ["/tmp/kn/a.md"], onboarded: true });   // overlay + every settings page
await used.getByRole("button", { name: "Settings" }).click();
for (const s of ["AI model", "Languages", "Knowledge", "Shortcuts", "Speech", "General"]) await used.locator(".nav", { hasText: s }).click();
await collect(used);
await browser.close();
srv.kill();
const ok = violations.length === 0 && logoOk;
console.log(`CSP check (production build): ${ok ? "PASS" : "FAIL"}${violations.length ? "\n  " + violations.join("\n  ") : ""}${logoOk ? "" : "\n  logo did not load"}`);
process.exit(ok ? 0 : 1);
