const textInput = document.getElementById("textInput");
const apiKeyInput = document.getElementById("apiKeyInput");
const submitTextBtn = document.getElementById("submitTextBtn");
const pickFileBtn = document.getElementById("pickFileBtn");
const fileInput = document.getElementById("fileInput");
const fileNameLabel = document.getElementById("fileNameLabel");
const statusText = document.getElementById("statusText");
const resultView = document.getElementById("resultView");

const API_KEY_STORAGE_KEY = "spider_ui_api_key";

apiKeyInput.value = window.localStorage.getItem(API_KEY_STORAGE_KEY) || "";
apiKeyInput.addEventListener("change", () => {
  window.localStorage.setItem(API_KEY_STORAGE_KEY, apiKeyInput.value.trim());
});

submitTextBtn.addEventListener("click", async () => {
  const text = textInput.value.trim();
  if (!text) {
    renderMessage("请输入文本内容", "warn");
    return;
  }
  await requestProcessText(text);
});

pickFileBtn.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", async () => {
  const file = fileInput.files?.[0];
  if (!file) return;
  fileNameLabel.textContent = file.name;
  await requestProcessFile(file);
});

function getAuthHeaders() {
  const key = apiKeyInput.value.trim();
  const headers = {};
  if (key) headers["X-API-Key"] = key;
  return headers;
}

async function requestProcessText(text) {
  setStatus("请求中...");
  try {
    const res = await fetch("/v1/process_text", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (!res.ok) {
      renderMessage(`${res.status}: ${JSON.stringify(data)}`, "error");
      return;
    }
    renderResult(data);
  } catch (err) {
    renderMessage(String(err), "error");
  }
}

async function requestProcessFile(file) {
  setStatus("上传并处理文件中...");
  try {
    const form = new FormData();
    form.append("file", file, file.name);
    const res = await fetch("/v1/process_file", {
      method: "POST",
      headers: getAuthHeaders(),
      body: form,
    });
    const data = await res.json();
    if (!res.ok) {
      renderMessage(`${res.status}: ${JSON.stringify(data)}`, "error");
      return;
    }
    renderResult(data);
  } catch (err) {
    renderMessage(String(err), "error");
  }
}

function setStatus(text) {
  statusText.textContent = text;
}

function renderMessage(message, type = "info") {
  setStatus(type === "error" ? "失败" : "完成");
  const color = type === "error" ? "text-rose-700 bg-rose-50 border-rose-200" : "text-amber-700 bg-amber-50 border-amber-200";
  resultView.innerHTML = `<div class="rounded-lg border p-3 text-sm ${color}">${escapeHtml(message)}</div>`;
}

function renderResult(result) {
  setStatus(result.ok ? "成功" : "失败");
  const cards = [];

  if (result.ok) {
    cards.push(`<div class="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">provider: <b>${escapeHtml(result.provider)}</b> | route: <b>${escapeHtml(result.route)}</b></div>`);
    cards.push(renderProviderData(result));
  } else {
    cards.push(`<div class="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">${escapeHtml(result.error?.message || "unknown error")}</div>`);
  }

  cards.push(renderRaw(result));
  resultView.innerHTML = cards.join("");
}

function renderProviderData(result) {
  const p = result.provider;
  const d = result.data || {};

  if (p === "bili") {
    return `
      <div class="rounded-xl border border-slate-200 p-4">
        <div class="text-lg font-semibold">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-slate-500">${escapeHtml(d.up_name || "")}</div>
        ${d.cover_url ? `<img src="${escapeAttr(d.cover_url)}" alt="cover" class="mt-3 max-h-64 rounded-lg border" />` : ""}
        <div class="mt-3 text-sm text-slate-700">字幕长度：${(d.subtitle?.text || "").length}</div>
      </div>
    `;
  }

  if (p === "xhs") {
    return `
      <div class="rounded-xl border border-slate-200 p-4">
        <div class="text-lg font-semibold">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-slate-500">${escapeHtml(d.nickname || "")}</div>
        <div class="mt-2 text-sm text-slate-700 whitespace-pre-wrap">${escapeHtml(d.desc || "")}</div>
        <div class="mt-3 text-sm text-slate-700">图片 OCR：${d.image_ocr_success_count ?? 0}/${d.image_ocr_total_count ?? 0}</div>
        ${d.image_ocr_text ? `<pre class="mt-3 max-h-56 overflow-auto rounded-lg bg-slate-100 p-3 text-xs">${escapeHtml(d.image_ocr_text)}</pre>` : ""}
      </div>
    `;
  }

  if (p === "wechat") {
    return `
      <div class="rounded-xl border border-slate-200 p-4">
        <div class="text-lg font-semibold">${escapeHtml(d.title || "(no title)")}</div>
        <div class="mt-2 text-sm text-slate-700 whitespace-pre-wrap">${escapeHtml(d.desc || "")}</div>
      </div>
    `;
  }

  if (p === "ocr") {
    return `
      <div class="rounded-xl border border-slate-200 p-4">
        <div class="text-sm text-slate-600">OCR 文本</div>
        <pre class="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-100 p-3 text-xs">${escapeHtml(d.text || "")}</pre>
      </div>
    `;
  }

  return `<div class="rounded-xl border border-slate-200 p-4 text-sm text-slate-700">未知 provider 数据</div>`;
}

function renderRaw(obj) {
  return `
    <details class="rounded-xl border border-slate-200 p-4">
      <summary class="cursor-pointer text-sm font-medium text-slate-700">Raw JSON</summary>
      <pre class="mt-3 max-h-80 overflow-auto rounded-lg bg-slate-100 p-3 text-xs">${escapeHtml(JSON.stringify(obj, null, 2))}</pre>
    </details>
  `;
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttr(str) {
  return escapeHtml(str);
}
