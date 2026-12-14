// Public build (VITE_PUBLIC_BUILD=1): the Claude-subscription provider is hidden and Anthropic is the default.
import { chromium } from "playwright";
import { STUB, startVite } from "./harness.mjs";

const vite = await startVite(1432, { VITE_PUBLIC_BUILD: "1" });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 600, height: 632 } });
await page.addInitScript(STUB, {});   // empty store → defaults
await page.goto("http://localhost:1432/");
await page.waitForFunction(() => window.__handlers?.engine);
await page.waitForTimeout(300);
const conf = (await page.evaluate(() => window.__calls)).filter((c) => c.cmd === "engine_send")
  .map((c) => JSON.parse(c.args.line)).find((m) => m.cmd === "configure");
// a fresh install starts in the setup wizard; its AI step shows the same provider cards as Settings
await page.getByRole("button", { name: "Get started" }).click();
await page.locator("h1", { hasText: "Connect an AI" }).waitFor();
const cards = await page.locator(".option-title").allTextContents();
const ok = conf?.settings.provider === "anthropic" && !cards.includes("Claude subscription") && cards.includes("Anthropic API key");
console.log(`Public build: default provider ${conf?.settings.provider}; provider cards: ${cards.join(", ")} → ${ok ? "PASS" : "FAIL"}`);
await browser.close();
vite.kill();
process.exit(ok ? 0 : 1);
