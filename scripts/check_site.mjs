// Visual check: console errors, failed requests, phone layout, and the README screenshot.
// Usage: node scripts/check_site.mjs [base_url] (default http://localhost:8000/)
import { createRequire } from "module";
const { chromium } = createRequire(import.meta.url)("playwright");

const base = process.argv[2] || "http://localhost:8000/";
const browser = await chromium.launch();
const problems = [];

async function open(url, opts = {}) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1, ...opts });
  page.on("console", (m) => { if (m.type() === "error") problems.push(`console: ${m.text()} @ ${url}`); });
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message} @ ${url}`));
  page.on("response", (r) => { if (r.status() >= 400) problems.push(`${r.status()} ${r.url()}`); });
  page.on("requestfailed", (r) => problems.push(`failed ${r.url()} ${r.failure()?.errorText}`));
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  return page;
}

// 4 km pixels (the middle step)
const p1 = await open(`${base}?level=2`);
await p1.screenshot({ path: "docs/screenshot.png" });
console.log("readout:", await p1.textContent("#readout"));
for (let i = 0; i <= 4; i++) {
  await p1.fill("#level", String(i));
  await p1.dispatchEvent("#level", "input");
  await p1.waitForTimeout(300);
}
await p1.click("#showLabels");
await p1.click("#lang");
console.log("ja:", await p1.textContent("h1"), "/", await p1.textContent("#readout"));

const p2 = await open(`${base}?level=3`, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
await p2.screenshot({ path: "data/check_phone.png", fullPage: true });
if (await p2.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)) problems.push("horizontal overflow on phone");

await browser.close();
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
console.log("OK: no console errors, no failed requests");
