import { spawn } from "node:child_process";
import { existsSync, writeFileSync } from "node:fs";
import path from "node:path";

const appUrl = process.argv[2];
const outputDir = process.argv[3];
if (!appUrl || !outputDir) throw new Error("Usage: node ui_e2e.mjs <app-url> <output-dir>");
const edgeCandidates = [
  process.env.LCSC_EDGE_PATH,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe"
].filter(Boolean);
const edge = edgeCandidates.find(candidate => existsSync(candidate));
if (!edge) throw new Error("Microsoft Edge not found; set LCSC_EDGE_PATH to msedge.exe");
const debugPort = Number(process.env.LCSC_UI_DEBUG_PORT || 9333);
const profile = path.join(outputDir, "edge-profile");
const skipExport = process.env.LCSC_UI_SKIP_EXPORT === "1";
const offlinePreview = process.env.LCSC_UI_OFFLINE === "1";
const browser = spawn(edge, [
  "--headless=new", `--remote-debugging-port=${debugPort}`, `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--use-angle=swiftshader",
  "--window-size=1440,960", "about:blank"
], { stdio: ["ignore", "ignore", "pipe"] });
let browserLog = "";
browser.stderr.on("data", chunk => { browserLog += chunk.toString(); });
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function waitFor(check, timeout, label) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    const value = await check();
    if (value) return value;
    await delay(200);
  }
  throw new Error(`Timeout: ${label}`);
}

let socket;
const pending = new Map();
const errors = [];
let nextId = 1;
function cdp(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const result = await cdp("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text + ": " + JSON.stringify(result.exceptionDetails.exception));
  return result.result.value;
}
async function screenshot(name) {
  const result = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(path.join(outputDir, name), Buffer.from(result.data, "base64"));
}

try {
  await waitFor(async () => {
    try { const response = await fetch(`http://127.0.0.1:${debugPort}/json/version`); return response.ok; }
    catch { return false; }
  }, 15000, "Edge DevTools");
  const pages = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
  const page = pages.find(item => item.type === "page");
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  socket.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const request = pending.get(message.id);
      if (!request) return;
      pending.delete(message.id);
      if (message.error) request.reject(new Error(JSON.stringify(message.error)));
      else request.resolve(message.result);
    } else if (message.method === "Runtime.exceptionThrown") {
      errors.push(message.params.exceptionDetails.text + ": " + (message.params.exceptionDetails.exception?.description || ""));
    } else if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") {
      errors.push(message.params.args.map(arg => arg.value || arg.description || "").join(" "));
    }
  };
  await cdp("Runtime.enable");
  await cdp("Page.enable");
  await cdp("Emulation.setDeviceMetricsOverride", { width: 1440, height: 960, deviceScaleFactor: 1, mobile: false });
  await cdp("Page.navigate", { url: appUrl });
  await waitFor(() => evaluate("document.readyState === 'complete' && !!window.StepViewer"), 15000, "application load");
  await delay(600);
  await screenshot("ui-initial.png");

  let component;
  if (offlinePreview) {
    component = { id: "C2040", offline: true };
  } else {
    await evaluate("document.getElementById('searchForm').requestSubmit()");
    await waitFor(() => evaluate("!document.getElementById('componentCard').hidden"), 60000, "component search");
    component = await evaluate(`({
      id: document.getElementById('componentId').textContent,
      title: document.getElementById('componentTitle').textContent,
      package: document.getElementById('componentPackage').textContent,
      stepDisabled: document.getElementById('optionStep').disabled,
      schlibDisabled: document.getElementById('optionSchlib').disabled,
      datasheetDisabled: document.getElementById('optionDatasheet').disabled
    })`);
    await screenshot("ui-searched.png");
  }

  let exportResult;
  if (skipExport) {
    await waitFor(() => evaluate("!!document.querySelector('.history-item[data-id=\"C2040\"]')"), 10000, "existing C2040 history");
    await evaluate("document.querySelector('.history-item[data-id=\"C2040\"]').click()");
    exportResult = { text: "使用已验证的 C2040 导出文件", success: true };
  } else {
    await evaluate(`for (const id of ['optionStep','optionPcblib','optionSchlib','optionDatasheet']) {
      const input = document.getElementById(id); input.checked = true; input.dispatchEvent(new Event('change'));
    }; document.getElementById('exportButton').click()`);
    await waitFor(() => evaluate(`!document.getElementById('exportResult').hidden && !document.getElementById('exportButtonText').textContent.includes('正在')`), 300000, "four-file export");
    exportResult = await evaluate(`({ text: document.getElementById('exportResult').textContent, success: document.getElementById('exportResult').classList.contains('success') })`);
    if (!exportResult.success) throw new Error("Export failed: " + exportResult.text);
  }
  await waitFor(() => evaluate("!document.getElementById('fitView').disabled || !document.getElementById('viewerError').hidden"), 120000, "STEP preview");
  const previewError = await evaluate("document.getElementById('viewerError').hidden ? '' : document.getElementById('viewerErrorMessage').textContent");
  if (previewError) throw new Error("Preview failed: " + previewError);
  await delay(700);
  await screenshot("ui-final.png");
  const preview = await evaluate(`({
    title: document.getElementById('viewerTitle').textContent,
    meshes: document.getElementById('meshCount').textContent,
    triangles: document.getElementById('triangleCount').textContent,
    history: document.querySelectorAll('.history-item').length,
    webgl: !!document.getElementById('viewerCanvas').getContext('webgl2') || !!document.getElementById('viewerCanvas').getContext('webgl')
  })`);
  await evaluate(`window.__contextMenuCancelled = false;
    document.getElementById('viewerCanvas').addEventListener('contextmenu', event => {
      window.__contextMenuCancelled = event.defaultPrevented;
    });
    window.__beforePan = document.getElementById('viewerCanvas').toDataURL(); true`);
  const panPoint = await evaluate(`(() => { const rect = document.getElementById('viewerCanvas').getBoundingClientRect();
    return { x: Math.round(rect.left + rect.width / 2), y: Math.round(rect.top + rect.height / 2) }; })()`);
  await cdp("Input.dispatchMouseEvent", { type: "mousePressed", ...panPoint, button: "right", buttons: 2, clickCount: 1 });
  await cdp("Input.dispatchMouseEvent", { type: "mouseMoved", x: panPoint.x + 85, y: panPoint.y + 30, button: "right", buttons: 2 });
  await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", x: panPoint.x + 85, y: panPoint.y + 30, button: "right", buttons: 0, clickCount: 1 });
  await delay(500);
  const rightPan = await evaluate(`(() => {
    const menuEvent = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    document.getElementById('viewerCanvas').dispatchEvent(menuEvent);
    return { contextMenuCancelled: menuEvent.defaultPrevented,
      viewChanged: window.__beforePan !== document.getElementById('viewerCanvas').toDataURL() };
  })()`);
  await evaluate("document.getElementById('wireframeToggle').click(); document.getElementById('rotateToggle').click()");
  const controls = await evaluate(`({ wireframe: document.getElementById('wireframeToggle').classList.contains('active'), rotating: document.getElementById('rotateToggle').classList.contains('active') })`);
  console.log(JSON.stringify({ component, exportResult, preview, rightPan, controls, runtimeErrors: errors }, null, 2));
  if (!preview.webgl || !rightPan.contextMenuCancelled || !rightPan.viewChanged || !controls.wireframe || !controls.rotating) throw new Error("Viewer controls, right-pan, or WebGL validation failed");
  if (errors.length) throw new Error("Browser runtime errors were reported");
} catch (error) {
  try { if (socket) await screenshot("ui-failure.png"); } catch {}
  console.error(error.stack || error);
  console.error(browserLog.split("\n").slice(-15).join("\n"));
  process.exitCode = 1;
} finally {
  if (socket) socket.close();
  browser.kill();
}
