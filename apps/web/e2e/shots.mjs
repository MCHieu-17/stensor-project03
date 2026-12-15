// Chụp ảnh giao diện + kiểm axe/tràn ngang bằng Chromium của Playwright qua CDP (không cần Chrome hệ thống).
// Dùng qua e2e/run.sh:  npm run ui:shots -- [tên-ảnh-lọc] [--out=thư-mục]
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const outArg = args.find((a) => a.startsWith("--out="));
const outDir = path.resolve(outArg ? outArg.slice(6) : path.join(here, "out"));
const filter = args.find((a) => !a.startsWith("--"));
const base = process.env.UI_URL ?? "http://localhost:3100";
fs.mkdirSync(outDir, { recursive: true });

const axeSrc = fs.readFileSync(path.join(here, "../../../node_modules/axe-core/axe.min.js"), "utf8");
const chromeRoot = path.join(os.homedir(), ".cache/ms-playwright");
const chromeDir = fs.readdirSync(chromeRoot).filter((d) => /^chromium-\d+$/.test(d)).sort().pop();
const bin = path.join(chromeRoot, chromeDir, "chrome-linux64/chrome");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const port = 9300 + Math.floor(Math.random() * 500);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "ui-shots-"));
const proc = spawn(bin, ["--headless=new", "--no-sandbox", "--disable-gpu", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "about:blank"], { stdio: "ignore" });
let targets;
for (let i = 0; i < 60; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(200); } }
const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const pending = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Page.enable");

const findFn = `(sel)=>{ if(sel.startsWith('text=')){const t=sel.slice(5); const els=[...document.querySelectorAll('button,a,[role=button],[role=radio],[role=tab],[role=menuitem],[role=checkbox],label,summary')].filter(e=>e.textContent.trim().includes(t)&&(e.offsetParent!==null||e.getAttribute('role')==='menuitem')); return els[0]; } return document.querySelector(sel); }`;
const click = (sel) => ev(`(()=>{const e=(${findFn})(${JSON.stringify(sel)}); if(!e) return 'NOT FOUND'; for(const t of ['pointerdown','mousedown','pointerup','mouseup','click']){e.dispatchEvent(new (t.startsWith('pointer')?PointerEvent:MouseEvent)(t,{bubbles:true,cancelable:true,button:0,pointerType:'mouse'}))} return 'ok'})()`);

// Mỗi kịch bản: tên, đường dẫn, các bước (click), khổ rộng. Giữ nhãn nút khớp với chữ trong giao diện.
const S = JSON.parse(fs.readFileSync(path.join(here, "scenarios.json"), "utf8"));
const results = [];
for (const sc of S) {
  if (filter && !sc.name.includes(filter)) continue;
  for (const w of sc.widths ?? [1280]) {
    const h = w < 600 ? 844 : 900;
    await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 });
    await send("Page.navigate", { url: base + sc.path });
    await sleep(sc.wait ?? 2800);
    for (const step of sc.steps ?? []) {
      if (step.click) { const r = await click(step.click); if (r !== "ok") console.log(`  [${sc.name}@${w}] không tìm thấy: ${step.click}`); }
      if (step.eval) await ev(step.eval);
      await sleep(step.wait ?? 500);
    }
    const name = `${sc.name}-${w}`;
    // axe + tràn ngang
    await ev(axeSrc);
    const report = await ev(`axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}}).then(r=>({v:r.violations.map(x=>({id:x.id,impact:x.impact,n:x.nodes.length,t:x.nodes.slice(0,2).map(n=>n.target.join(' '))})),overflow:document.documentElement.scrollWidth>window.innerWidth+1}))`);
    const full = await ev("document.documentElement.scrollHeight");
    if (!sc.viewportOnly && full > h) await send("Emulation.setDeviceMetricsOverride", { width: w, height: Math.min(full, 4000), deviceScaleFactor: 1, mobile: w < 600 });
    const shot = await send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(outDir, `${name}.png`), Buffer.from(shot.result.data, "base64"));
    const bad = (report?.v ?? []).filter((x) => x.impact === "serious" || x.impact === "critical");
    results.push({ name, serious: bad, minor: (report?.v ?? []).length - bad.length, overflow: report?.overflow });
    console.log(`${name}: axe serious/critical=${bad.length}${bad.length ? " " + bad.map((b) => `${b.id}×${b.n}`).join(",") : ""}${report?.overflow ? "  CUỘN NGANG" : ""}`);
  }
}
fs.writeFileSync(path.join(outDir, "report.json"), JSON.stringify(results, null, 1));
ws.close(); proc.kill();
await new Promise((r) => setTimeout(r, 500));
try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {}
process.exit(0);
