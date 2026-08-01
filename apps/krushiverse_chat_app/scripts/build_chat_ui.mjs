/**
 * P2 prebuild: compile chat JSX offline → no Babel-in-browser.
 *
 * Source of truth: apps/krushiverse_chat_app/web/index.source.html
 * Output:          deploy/firebase/public/index.html + chat-app.js
 *
 * Usage:
 *   node apps/krushiverse_chat_app/scripts/build_chat_ui.mjs
 *   npm run build:ui  (from apps/krushiverse_chat_app)
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_ROOT = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(APP_ROOT, "..", "..");
const SOURCE_HTML = path.join(APP_ROOT, "web", "index.source.html");
const OUT_DIR = path.join(REPO_ROOT, "deploy", "firebase", "public");
const JSX_PATH = path.join(APP_ROOT, "web", "src", "chat-app.jsx");
const JS_OUT = path.join(APP_ROOT, "web", "dist", "chat-app.js");
const PUBLIC_JS = path.join(OUT_DIR, "chat-app.js");
const PUBLIC_HTML = path.join(OUT_DIR, "index.html");

function die(msg) {
  console.error("[build_chat_ui]", msg);
  process.exit(1);
}

function extractBabelBlock(html) {
  const re = /<script\s+type=["']text\/babel["']>([\s\S]*?)<\/script>/i;
  const m = html.match(re);
  if (!m) die("No <script type=\"text/babel\"> block in source HTML");
  return m[1];
}

function stripBabelFromHtml(html) {
  let out = html;
  // Remove Babel standalone CDN
  out = out.replace(
    /<script[^>]*@babel\/standalone\/babel\.min\.js[^>]*><\/script>\s*/gi,
    ""
  );
  out = out.replace(
    /<script[^>]*babel\.min\.js[^>]*><\/script>\s*/gi,
    ""
  );
  // Replace in-browser JSX with prebuilt bundle
  out = out.replace(
    /<script\s+type=["']text\/babel["']>[\s\S]*?<\/script>/i,
    '    <script src="./chat-app.js" defer></script>'
  );
  // Mark build provenance
  if (!out.includes("data-chat-build")) {
    out = out.replace(
      "<head>",
      '<head>\n    <meta name="kv-chat-build" data-chat-build="p2-prebuilt" content="no-babel-runtime" />'
    );
  }
  return out;
}

function ensureEsbuild() {
  // Prefer local esbuild from chat app node_modules, else npx
  const localBin = path.join(
    APP_ROOT,
    "node_modules",
    "esbuild",
    "bin",
    "esbuild"
  );
  if (fs.existsSync(localBin)) return { cmd: process.execPath, args: [localBin] };
  return { cmd: "npx", args: ["--yes", "esbuild"] };
}

function main() {
  if (!fs.existsSync(SOURCE_HTML)) {
    die(`Missing source: ${SOURCE_HTML}`);
  }
  const html = fs.readFileSync(SOURCE_HTML, "utf8");
  const jsx = extractBabelBlock(html);

  fs.mkdirSync(path.dirname(JSX_PATH), { recursive: true });
  fs.mkdirSync(path.dirname(JS_OUT), { recursive: true });
  fs.mkdirSync(OUT_DIR, { recursive: true });

  fs.writeFileSync(JSX_PATH, jsx, "utf8");
  console.log("[build_chat_ui] extracted JSX →", path.relative(REPO_ROOT, JSX_PATH));

  const { cmd, args: baseArgs } = ensureEsbuild();
  const args = [
    ...baseArgs,
    JSX_PATH,
    `--outfile=${JS_OUT}`,
    "--format=iife",
    "--jsx=transform",
    "--jsx-factory=React.createElement",
    "--jsx-fragment=React.Fragment",
    "--target=es2018",
    "--minify",
    "--legal-comments=none",
  ];

  console.log("[build_chat_ui] compiling with esbuild…");
  const r = spawnSync(cmd, args, { stdio: "inherit", shell: process.platform === "win32" });
  if (r.status !== 0) die(`esbuild failed (exit ${r.status})`);

  if (!fs.existsSync(JS_OUT)) die("esbuild did not write output");

  fs.copyFileSync(JS_OUT, PUBLIC_JS);
  const prodHtml = stripBabelFromHtml(html);
  fs.writeFileSync(PUBLIC_HTML, prodHtml, "utf8");

  // Guard: production HTML must not load babel standalone
  const check = fs.readFileSync(PUBLIC_HTML, "utf8");
  if (/babel\.min\.js|type=["']text\/babel["']/.test(check)) {
    die("Production HTML still references Babel — abort");
  }
  if (!/chat-app\.js/.test(check)) {
    die("Production HTML missing chat-app.js script tag");
  }

  console.log("[build_chat_ui] wrote", path.relative(REPO_ROOT, PUBLIC_HTML));
  console.log("[build_chat_ui] wrote", path.relative(REPO_ROOT, PUBLIC_JS));
  console.log("[build_chat_ui] OK — no Babel-in-browser");
}

main();
