import { chromium } from "playwright";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const HERE = fileURLToPath(import.meta.url);
const OUT = "C:/Users/haran/source/repos/KrushiVerse-AI/artifacts/local-run";
const URL_ = "http://127.0.0.1:5174/";
const Q = "\u0921\u093e\u0933\u093f\u0902\u092c\u093e\u0935\u0930\u0940\u0932 \u0924\u0947\u0932\u094d\u092f\u093e \u0930\u094b\u0917 \u0928\u093f\u092f\u0902\u0924\u094d\u0930\u0923";

console.log("script Q codepoints:", [...Q].slice(0, 3).map((c) => c.codePointAt(0)!.toString(16)));

const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1280, height: 860 } });
p.on("response", async (r) => {
  if (r.url().includes("/api/chat")) {
    let body = "";
    try { body = (await r.text()).slice(0, 160); } catch {}
    console.log("NET", r.status(), r.request().method(), r.url().slice(0, 60), "ct=", r.headers()["content-type"], "|", body.replace(/\n/g, " "));
  }
});
await p.goto(URL_, { waitUntil: "networkidle" });
const ta = p.locator("textarea").first();
await ta.fill(Q);
const typed = await ta.inputValue();
console.log("typed codepoints:", [...typed].slice(0, 3).map((c) => c.codePointAt(0)!.toString(16)));
await p.locator('button[aria-label*="Send"], button[type="submit"]').first().click();

let answered = false;
for (let i = 0; i < 30; i++) {
  await p.waitForTimeout(2500);
  answered = await p.evaluate(() => {
    const bubbles = Array.from(document.querySelectorAll(".msg-enter"));
    return bubbles.some((el) => {
      const t = el.textContent || "";
      return t.includes("\u0924\u091c\u094d\u091e");
    });
  });
  if (answered) break;
}
await p.screenshot({ path: `${OUT}/live-03-answer.png` });
console.log(answered ? "VERIFIED assistant advisory" : "NOT RENDERED");
await b.close();
process.exit(answered ? 0 : 1);

