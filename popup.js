const $ = (id) => document.getElementById(id);

async function render() {
  const { points = [], status, settings } = await chrome.storage.local.get(["points", "status", "settings"]);
  if (settings && !render.loaded) {
    $("times").value = settings.times;
    $("delay").value = settings.delay;
  }
  render.loaded = true;

  const list = $("list");
  list.innerHTML = "";
  points.forEach((p, i) => {
    const d = document.createElement("div");
    d.className = "pt";
    const t = document.createElement("span");
    t.className = "t";
    t.textContent = `${i + 1}. [نافذة ${p.windowId % 1000}] ${p.title || p.url} — ${p.label}`;
    t.title = p.url;
    const x = document.createElement("button");
    x.textContent = "✕";
    x.onclick = async () => {
      const cur = (await chrome.storage.local.get("points")).points || [];
      await chrome.storage.local.set({ points: cur.filter((q) => q.id !== p.id) });
    };
    d.append(t, x);
    list.append(d);
  });
  if (!points.length) list.innerHTML = "<small>لا توجد نقاط بعد.</small>";

  if (status) {
    $("status").textContent = status.running
      ? `يعمل… الجولة ${status.round}${status.times ? " / " + status.times : ""} — نجح ${status.ok} / فشل ${status.fail}`
      : `متوقف — جولات: ${status.round} — نجح ${status.ok} / فشل ${status.fail}`;
  }
}

$("pick").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return;
  await chrome.runtime.sendMessage({ type: "pick", tabId: tab.id });
  window.close();
};

$("start").onclick = async () => {
  const times = Math.max(0, parseInt($("times").value) || 0);
  const delay = Math.max(0, parseInt($("delay").value) || 0);
  await chrome.storage.local.set({ settings: { times, delay } });
  await chrome.runtime.sendMessage({ type: "start", times, delay });
};
$("stop").onclick = () => chrome.runtime.sendMessage({ type: "stop" });

chrome.storage.onChanged.addListener(render);
render();
