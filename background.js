// ===== MultiClicker background =====
let running = false;
let progress = {};
let activeTabs = [];
let lastTimes = 0;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getPoints() {
  const { points = [] } = await chrome.storage.local.get("points");
  return points;
}
async function setStatus(s) {
  await chrome.storage.local.set({ status: s });
}

// ---- دالة تُنفَّذ داخل الصفحة: الالتقاط ----
function pagePicker() {
  if (window.__mcPicking) return;
  window.__mcPicking = true;

  const box = document.createElement("div");
  box.style.cssText =
    "position:fixed;z-index:2147483647;pointer-events:none;border:2px solid #e53935;background:rgba(229,57,53,.15);transition:all .05s;";
  const tip = document.createElement("div");
  tip.textContent = "انقر على النقطة المطلوبة — Esc للإلغاء";
  tip.style.cssText =
    "position:fixed;top:8px;left:50%;transform:translateX(-50%);z-index:2147483647;background:#222;color:#fff;padding:6px 14px;border-radius:6px;font:14px sans-serif;pointer-events:none;";
  document.documentElement.append(box, tip);

  const selectorOf = (el) => {
    if (el.id && document.querySelectorAll("#" + CSS.escape(el.id)).length === 1)
      return "#" + CSS.escape(el.id);
    const parts = [];
    while (el && el.nodeType === 1 && el !== document.documentElement) {
      let part = el.tagName.toLowerCase();
      if (el.id && document.querySelectorAll("#" + CSS.escape(el.id)).length === 1) {
        parts.unshift("#" + CSS.escape(el.id));
        break;
      }
      const sib = el.parentElement
        ? [...el.parentElement.children].filter((c) => c.tagName === el.tagName)
        : [];
      if (sib.length > 1) part += `:nth-of-type(${sib.indexOf(el) + 1})`;
      parts.unshift(part);
      el = el.parentElement;
    }
    return parts.join(" > ");
  };

  const move = (e) => {
    const el = document.elementFromPoint(e.clientX, e.clientY);
    if (!el) return;
    const r = el.getBoundingClientRect();
    Object.assign(box.style, {
      left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px",
    });
  };
  const cleanup = () => {
    window.__mcPicking = false;
    box.remove(); tip.remove();
    document.removeEventListener("mousemove", move, true);
    document.removeEventListener("click", click, true);
    document.removeEventListener("mousedown", block, true);
    document.removeEventListener("mouseup", block, true);
    document.removeEventListener("keydown", key, true);
  };
  const block = (e) => { e.preventDefault(); e.stopPropagation(); };
  const click = (e) => {
    block(e);
    const el = document.elementFromPoint(e.clientX, e.clientY);
    if (!el) return cleanup();
    const r = el.getBoundingClientRect();
    cleanup();
    chrome.runtime.sendMessage({
      type: "picked",
      point: {
        selector: selectorOf(el),
        rx: r.width ? (e.clientX - r.left) / r.width : 0.5,
        ry: r.height ? (e.clientY - r.top) / r.height : 0.5,
        fx: e.clientX / window.innerWidth,
        fy: e.clientY / window.innerHeight,
        label: (el.innerText || el.getAttribute("aria-label") || el.tagName).trim().slice(0, 30),
      },
    });
  };
  const key = (e) => { if (e.key === "Escape") cleanup(); };

  document.addEventListener("mousemove", move, true);
  document.addEventListener("click", click, true);
  document.addEventListener("mousedown", block, true);
  document.addEventListener("mouseup", block, true);
  document.addEventListener("keydown", key, true);
}

// ---- دالة تُنفَّذ داخل الصفحة: النقر ----
function pageClick(p) {
  let el = null;
  try { el = document.querySelector(p.selector); } catch (_) {}
  let x, y;
  if (el) {
    const r = el.getBoundingClientRect();
    x = r.left + r.width * p.rx;
    y = r.top + r.height * p.ry;
  } else {
    x = p.fx * window.innerWidth;
    y = p.fy * window.innerHeight;
    el = document.elementFromPoint(x, y);
  }
  if (!el) return false;
  const base = { bubbles: true, cancelable: true, composed: true, view: window, clientX: x, clientY: y, button: 0 };
  el.dispatchEvent(new PointerEvent("pointerdown", { ...base, pointerType: "mouse", isPrimary: true, buttons: 1 }));
  el.dispatchEvent(new MouseEvent("mousedown", { ...base, buttons: 1 }));
  if (typeof el.focus === "function") try { el.focus({ preventScroll: true }); } catch (_) {}
  el.dispatchEvent(new PointerEvent("pointerup", { ...base, pointerType: "mouse", isPrimary: true }));
  el.dispatchEvent(new MouseEvent("mouseup", base));
  el.dispatchEvent(new MouseEvent("click", base));
  return true;
}

// ---- حلقة سريعة تعمل داخل كل صفحة (لا تتأثر بتقييد المؤقتات في التبويبات الخلفية) ----
function pageRunner(points, times, delay, startAt) {
  window.__mcStop = false;
  const click = (p) => {
    let el = null;
    try { el = document.querySelector(p.selector); } catch (_) {}
    let x, y;
    if (el) {
      const r = el.getBoundingClientRect();
      x = r.left + r.width * p.rx; y = r.top + r.height * p.ry;
    } else {
      x = p.fx * innerWidth; y = p.fy * innerHeight;
      el = document.elementFromPoint(x, y);
    }
    if (!el) return false;
    const b = { bubbles: true, cancelable: true, composed: true, view: window, clientX: x, clientY: y, button: 0 };
    el.dispatchEvent(new PointerEvent("pointerdown", { ...b, pointerType: "mouse", isPrimary: true, buttons: 1 }));
    el.dispatchEvent(new MouseEvent("mousedown", { ...b, buttons: 1 }));
    el.dispatchEvent(new PointerEvent("pointerup", { ...b, pointerType: "mouse", isPrimary: true }));
    el.dispatchEvent(new MouseEvent("mouseup", b));
    el.dispatchEvent(new MouseEvent("click", b));
    return true;
  };
  const ch = new MessageChannel();
  let round = 0, ok = 0, fail = 0, next = 0, lastReport = 0;
  const report = (done) => {
    try { chrome.runtime.sendMessage({ type: "progress", round, ok, fail, done }); } catch (_) {}
  };
  ch.port1.onmessage = () => {
    const now = Date.now();
    if (window.__mcStop || (times && round >= times)) { report(true); return; }
    if (now < startAt || now < next) { ch.port2.postMessage(0); return; }
    for (const p of points) { click(p) ? ok++ : fail++; }
    round++;
    next = now + delay;
    if (now - lastReport > 250) { lastReport = now; report(false); }
    ch.port2.postMessage(0);
  };
  ch.port2.postMessage(0);
}

async function runLoop({ times, delay }) {
  if (running) return;
  const points = await getPoints();
  if (!points.length) return;
  running = true;
  progress = {};
  const byTab = {};
  points.forEach((p) => (byTab[p.tabId] = byTab[p.tabId] || []).push(p));
  const startAt = Date.now() + 400; // بدء موحّد لكل التبويبات
  activeTabs = Object.keys(byTab).map(Number);
  await Promise.all(activeTabs.map((tabId) =>
    chrome.scripting.executeScript({ target: { tabId }, func: pageRunner, args: [byTab[tabId], times, delay, startAt] })
      .catch(() => { progress[tabId] = { round: 0, ok: 0, fail: 1, done: true }; })
  ));
  await publish(times);
}

async function publish(times) {
  const vals = Object.values(progress);
  const done = vals.length >= activeTabs.length && vals.every((v) => v.done);
  if (done) running = false;
  await setStatus({
    running,
    round: Math.max(0, ...vals.map((v) => v.round)),
    times,
    ok: vals.reduce((a, v) => a + v.ok, 0),
    fail: vals.reduce((a, v) => a + v.fail, 0),
  });
}

async function stopAll() {
  await Promise.all(activeTabs.map((tabId) =>
    chrome.scripting.executeScript({ target: { tabId }, func: () => { window.__mcStop = true; } }).catch(() => {})
  ));
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    if (msg.type === "pick") {
      await chrome.storage.local.set({ pendingPick: { tabId: msg.tabId } });
      await chrome.scripting.executeScript({ target: { tabId: msg.tabId }, func: pagePicker });
      sendResponse({ ok: true });
    } else if (msg.type === "picked") {
      const tab = sender.tab;
      const points = await getPoints();
      points.push({
        id: Date.now() + "" + Math.random().toString(36).slice(2, 6),
        tabId: tab.id, windowId: tab.windowId,
        title: tab.title || "", url: tab.url || "",
        ...msg.point,
      });
      await chrome.storage.local.set({ points });
      sendResponse({ ok: true });
    } else if (msg.type === "start") {
      lastTimes = msg.times;
      runLoop({ times: msg.times, delay: msg.delay });
      sendResponse({ ok: true });
    } else if (msg.type === "stop") {
      await stopAll();
      sendResponse({ ok: true });
    } else if (msg.type === "progress") {
      progress[sender.tab.id] = { round: msg.round, ok: msg.ok, fail: msg.fail, done: msg.done };
      await publish(lastTimes);
      sendResponse({ ok: true });
    }
  })();
  return true;
});

// حذف نقاط التبويبات المغلقة
chrome.tabs.onRemoved.addListener(async (tabId) => {
  const points = (await getPoints()).filter((p) => p.tabId !== tabId);
  await chrome.storage.local.set({ points });
});
