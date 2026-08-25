/**
 * Phase B2 â€” UI screenshot self-test.
 * Runs the production build via `vite preview`, captures desktop + mobile
 * screenshots into artifacts/ui-phase-b2/, and asserts the mobile fixes:
 *   - app shell uses dynamic viewport (h-dvh) so keyboard won't cover composer
 *   - header language buttons >= 44px touch target on mobile
 *   - sidebar kebab (chat options) visible without hover on mobile
 *   - icon-only buttons expose accessible names
 */
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

import { fileURLToPath } from "node:url";

const HERE = fileURLToPath(import.meta.url);           // .../web/scripts/ui-selftest.ts
const WEB_ROOT = resolve(HERE, "..", "..");            // .../products/chat/web
const REPO = resolve(WEB_ROOT, "..", "..", "..");      // repo root
const OUT = resolve(REPO, "artifacts", "ui-phase-b2");
mkdirSync(OUT, { recursive: true });

const PORT = 4173;
const URL = `http://127.0.0.1:${PORT}/`;

function startPreview(): any {
  // Spawn vite's JS entry directly (no .cmd shim -> no Windows EINVAL/shell needed)
  const viteBin = resolve(WEB_ROOT, "node_modules", "vite", "bin", "vite.js");
  const child = spawn(process.execPath, [viteBin, "preview", "--host", "127.0.0.1", "--port", String(PORT), "--strictPort"], {
    cwd: WEB_ROOT,
    stdio: "ignore",
  });
  return child;
}

async function waitReady() {
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(URL); if (r.ok) return; } catch {}
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("preview not reachable");
}

let failures = 0;
function check(name: string, ok: boolean, detail = "") {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? ` :: ${detail}` : ""}`);
  if (!ok) failures++;
}

(async () => {
  const server = await startPreview();
  await waitReady();
  const browser: Browser = await chromium.launch();

  try {
    // ---------- DESKTOP ----------
    const d = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await d.goto(URL, { waitUntil: "networkidle" });
    await d.waitForTimeout(700);
    await d.screenshot({ path: `${OUT}/desktop-overview.png`, fullPage: false });
    check("desktop renders root", (await d.locator("#root > *").count()) > 0);

  // ---------- MOBILE (Pixel-ish 390x844, DPR3) ----------
  const m = await browser.newPage({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
  });
  // Seed one session so the chat view (composer, messages, sidebar list) renders.
  await m.addInitScript(() => {
    const sess = {
      id: "sess_selftest01",
      title: "Self-test chat",
      updatedAt: Date.now(),
      messages: [
        { id: "m1", role: "user", content: "डाळिंबावरील तेल्या रोग उपाय काय?" },
        { id: "m2", role: "assistant", content: "तेल्या (Bacterial Blight) साठी: बाधित भाग काढा, तांब्याधारी औषध फवारणी — डोस लेबलनुसार." },
      ],
    };
    localStorage.setItem("krushi_sessions_u_local-review-user", JSON.stringify(sess));
    localStorage.setItem("krushi_cur_local-review-user", sess.id);
  });
  await m.goto(URL, { waitUntil: "networkidle" });
  await m.waitForTimeout(900);
  await m.screenshot({ path: `${OUT}/mobile-overview.png` });

    // 1. dvh shell: shell height should equal visual viewport height
    const shellH = await m.evaluate(() => {
      const el = document.querySelector(".app-ultra") as HTMLElement | null;
      return el ? Math.round(el.getBoundingClientRect().height) : -1;
    });
    check("mobile shell uses dynamic viewport (~844)", shellH >= 830 && shellH <= 860, `h=${shellH}`);

    // 1b. composer visible within viewport (keyboard-overlap proxy: dvh keeps it on-screen)
    const composer = await m.evaluate(() => {
      const ta = document.querySelector("textarea") as HTMLElement | null;
      if (!ta) return null;
      const r = ta.getBoundingClientRect();
      return { top: r.top, bottom: r.bottom, vh: window.innerHeight, visible: r.bottom <= window.innerHeight && r.top >= 0 };
    });
    check("composer textarea fully in viewport on mobile", !!composer && composer.visible, JSON.stringify(composer));

    // 2. touch targets: header language buttons >= 44px tall on mobile
    const langBtn = m.locator("header button").filter({ hasText: /मर|à¤¹à¤¿à¤‚|EN/ }).first();
    const langBox = await langBtn.boundingBox().catch(() => null);
    check(
      "language switcher >= 44px tall",
      !!langBox && langBox.height >= 44,
      langBox ? `h=${Math.round(langBox.height)}` : "not found",
    );

    // 3. sidebar kebab visible WITHOUT hover on mobile
    await m.locator('button[aria-label="Open sidebar"]').click();
    await m.waitForTimeout(400);
    await m.screenshot({ path: `${OUT}/mobile-sidebar.png` });
    const kebabVisible = await m.evaluate(() => {
      const btns = Array.from(document.querySelectorAll('button[aria-label^="Chat options"]')) as HTMLElement[];
      if (!btns.length) return false;
      const st = getComputedStyle(btns[0]);
      const r = btns[0].getBoundingClientRect();
      return st.display !== "none" && st.opacity === "1" && r.width > 0 && r.height >= 30;
    });
    check("sidebar chat-options kebab visible w/o hover", kebabVisible);

    const closeBtn = m.locator('button[aria-label="Close sidebar"]').last(); // last = real button (first is backdrop)
    const closeBox = await closeBtn.boundingBox().catch(() => null);
    check("sidebar close >= 44px", !!closeBox && closeBox.height >= 44, closeBox ? `h=${Math.round(closeBox.height)}` : "-");

    // a11y: icon-only buttons have names
    const unnamed = await m.evaluate(() =>
      Array.from(document.querySelectorAll("header button, .app-ultra button")).filter((b) => {
        const el = b as HTMLElement;
        if (el.offsetParent === null) return false;
        const label = el.getAttribute("aria-label") || el.textContent?.trim();
        const hasIconOnly = !el.textContent?.trim() && !!el.querySelector("svg");
        return hasIconOnly && (!label || !label.trim());
      }).length,
    );
    check("no unnamed visible icon-only buttons (header/sidebar)", unnamed === 0, `found=${unnamed}`);

    await m.locator('button[aria-label="Close sidebar"]').last().click();
    await m.waitForTimeout(300);
    await m.screenshot({ path: `${OUT}/mobile-after-close-sidebar.png` });

    // ---------- D1 ACCESSIBILITY ----------
    // 1. aria-live region exists
    const hasLive = await m.evaluate(() => !!document.querySelector('[aria-live="polite"][role="status"]'));
    check("aria-live status region present", hasLive);

    // 2. Settings dialog: role/aria-modal + focus trap + Escape + focus restore
    await m.locator('button[aria-label="Settings"]').first().click();
    await m.waitForTimeout(400);
    await m.screenshot({ path: `${OUT}/mobile-settings.png` });
    const dlg = await m.evaluate(() => {
      const el = document.querySelector('[role="dialog"][aria-modal="true"]') as HTMLElement | null;
      if (!el) return null;
      const st = getComputedStyle(el);
      return { visible: st.display !== "none", label: el.getAttribute("aria-label") };
    });
    check("settings dialog role=dialog aria-modal", !!dlg && dlg.visible, dlg ? dlg.label || "" : "-");

    // focus trap: hammer Tab 25x; activeElement must stay inside the dialog
    let trapped = true;
    for (let i = 0; i < 25; i++) {
      await m.keyboard.press("Tab");
      const inside = await m.evaluate(() => {
        const el = document.querySelector('[role="dialog"][aria-modal="true"]');
        return !!el && el.contains(document.activeElement);
      });
      if (!inside) { trapped = false; break; }
    }
    check("focus trapped inside settings dialog (25 tabs)", trapped);

    const toggleState = await m.evaluate(() => {
      const sw = document.querySelector('[role="switch"]') as HTMLElement | null;
      return sw ? { checked: sw.getAttribute("aria-checked") } : null;
    });
    check("toggle exposes role=switch + aria-checked", !!toggleState, toggleState ? `checked=${toggleState.checked}` : "-");

    // Escape closes and focus returns to the opener (gear button)
    await m.keyboard.press("Escape");
    await m.waitForTimeout(250);
    const closedAndRestored = await m.evaluate(() => {
      const dlgGone = !document.querySelector('[role="dialog"][aria-modal="true"]');
      const ae = document.activeElement as HTMLElement | null;
      return dlgGone && !!ae && ae.getAttribute("aria-label") === "Settings";
    });
    check("Escape closes dialog + focus restored to opener", closedAndRestored);

    console.log(failures === 0 ? "\nALL UI CHECKS PASSED" : `\n${failures} CHECK(S) FAILED`);

    // ---------- D3 VIRTUALIZATION (separate 60-message session) ----------
    const m2 = await browser.newPage({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    await m2.addInitScript(() => {
      const msgs: unknown[] = [];
      for (let i = 0; i < 60; i++) {
        msgs.push({ id: `u${i}`, role: "user", content: `प्रश्न क्रमांक ${i + 1} — भुरी उपाय काय?` });
        msgs.push({ id: `a${i}`, role: "assistant", content: `उत्तर ${i + 1}: भुरीसाठी गंधकयुक्त फवारणी लेबलनुसार करा.` });
      }
      const sess = { id: "sess_longtest01", title: "Long chat", updatedAt: Date.now(), messages: msgs };
      // NOTE: storage shape is a MAP of sessions, not a bare session
      localStorage.setItem("krushi_sessions_u_local-review-user", JSON.stringify({ [sess.id]: sess }));
      localStorage.setItem("krushi_cur_local-review-user", sess.id);
    });
    await m2.goto(URL, { waitUntil: "networkidle" });
    await m2.waitForTimeout(900);
    const vstats = await m2.evaluate(() => {
      const rendered = document.querySelectorAll("[data-index]").length;
      const store = JSON.parse(localStorage.getItem("krushi_sessions_u_local-review-user") || "{}");
      const total = Object.values<any>(store)[0]?.messages?.length ?? 0;
      const container = document.querySelector("[data-index]")?.parentElement as HTMLElement | null;
      return { rendered, total, containerH: container ? Math.round(container.getBoundingClientRect().height) : 0 };
    });
    check(
      "long chat virtualized (rendered << total)",
      vstats.rendered < vstats.total / 2 && vstats.rendered > 3,
      `rendered=${vstats.rendered}/${vstats.total} containerH=${vstats.containerH}`,
    );
    await m2.screenshot({ path: `${OUT}/mobile-longchat.png` });
    await m2.close();

    // ---------- D4 PWA / OFFLINE ----------
    const m3 = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    await m3.addInitScript(() => {
      const sess = { id: "sess_selftest01", title: "t", updatedAt: Date.now(), messages: [{ id: "m1", role: "user", content: "नमस्कार" }] };
      localStorage.setItem("krushi_sessions_u_local-review-user", JSON.stringify({ [sess.id]: sess }));
      localStorage.setItem("krushi_cur_local-review-user", sess.id);
    });
    await m3.goto(URL, { waitUntil: "networkidle" });
    const manifestOk = await m3.evaluate(async () => {
      const link = document.querySelector('link[rel="manifest"]') as HTMLLinkElement | null;
      if (!link) return false;
      try { const r = await fetch(link.href); return r.ok; } catch { return false; }
    });
    check("web manifest linked + fetchable", manifestOk);

    const themeColor = await m3.evaluate(() => !!document.querySelector('meta[name="theme-color"]'));
    check("theme-color meta present", themeColor);

    // SW registration (prod build registers on load)
    await m3.waitForTimeout(1200);
    const swOk = await m3.evaluate(async () => {
      if (!("serviceWorker" in navigator)) return false;
      const reg = await navigator.serviceWorker.getRegistration();
      return !!reg || !!(await navigator.serviceWorker.ready.catch(() => null));
    });
    check("service worker registered", swOk);

    // Offline banner
    await m3.context().setOffline(true);
    await m3.waitForTimeout(400);
    const banner = await m3.evaluate(() => {
      const el = Array.from(document.querySelectorAll('[role="status"]')).find((e) =>
        /offline|ऑफलाइन|ऑफलाइन/i.test(e.textContent || ""),
      );
      return !!el && (el as HTMLElement).offsetParent !== null;
    });
    await m3.screenshot({ path: `${OUT}/mobile-offline.png` });
    await m3.context().setOffline(false);
    check("offline banner appears when offline", banner);
    await m3.close();

    console.log(failures === 0 ? "\nALL UI CHECKS PASSED (final)" : `\n${failures} CHECK(S) FAILED`);
  } finally {
    await browser.close();
    server.kill();
  }
  process.exit(failures === 0 ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
