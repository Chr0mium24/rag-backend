const textInput = document.getElementById("textInput");
const apiKeyInput = document.getElementById("apiKeyInput");
const submitTextBtn = document.getElementById("submitTextBtn");
const pickFileBtn = document.getElementById("pickFileBtn");
const fileInput = document.getElementById("fileInput");
const fileNameLabel = document.getElementById("fileNameLabel");
const statusText = document.getElementById("statusText");
const resultView = document.getElementById("resultView");
const providerTag = document.getElementById("providerTag");
const routeTag = document.getElementById("routeTag");
const warnTag = document.getElementById("warnTag");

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
textInput.addEventListener("keydown", async (event) => {
  const isSubmitKey = (event.metaKey || event.ctrlKey) && event.key === "Enter";
  if (!isSubmitKey) return;
  event.preventDefault();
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
  setLoading(true);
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
  } finally {
    setLoading(false);
  }
}

async function requestProcessFile(file) {
  setLoading(true);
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
  } finally {
    setLoading(false);
  }
}

function setStatus(text) {
  statusText.textContent = text;
}

function setLoading(loading) {
  submitTextBtn.disabled = loading;
  pickFileBtn.disabled = loading;
  const disabledClass = "opacity-50 cursor-not-allowed";
  submitTextBtn.classList.toggle("opacity-50", loading);
  submitTextBtn.classList.toggle("cursor-not-allowed", loading);
  pickFileBtn.classList.toggle("opacity-50", loading);
  pickFileBtn.classList.toggle("cursor-not-allowed", loading);
  if (!loading) {
    submitTextBtn.classList.remove(...disabledClass.split(" "));
    pickFileBtn.classList.remove(...disabledClass.split(" "));
  }
}

function setMeta(result) {
  providerTag.textContent = `provider:${result?.provider || "-"}`;
  routeTag.textContent = `route:${result?.route || "-"}`;
  const count = Array.isArray(result?.warnings) ? result.warnings.length : 0;
  warnTag.textContent = `warn:${count}`;
}

function renderMessage(message, type = "info") {
  setStatus(type === "error" ? "失败" : "完成");
  setMeta({});
  const color = type === "error" ? "border-red-200 bg-red-50 text-red-700" : "border-amber-200 bg-amber-50 text-amber-700";
  resultView.innerHTML = `<div class="border px-4 py-3 text-sm ${color}">${escapeHtml(message)}</div>`;
}

function renderResult(result) {
  setStatus(result.ok ? "成功" : "失败");
  setMeta(result);
  const cards = [];

  if (result.ok) {
    cards.push(renderProviderData(result));
    if (Array.isArray(result.warnings) && result.warnings.length > 0) {
      cards.push(`
        <div class="border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          ${escapeHtml(result.warnings.join("\n"))}
        </div>
      `);
    }
  } else {
    cards.push(`
      <div class="border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
        ${escapeHtml(result.error?.message || "unknown error")}
      </div>
    `);
  }

  cards.push(renderRaw(result));
  resultView.innerHTML = cards.join("");
}

function renderProviderData(result) {
  const p = result.provider;
  const d = result.data || {};

  if (p === "bili") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-neutral-500">${escapeHtml(d.up_name || "")}</div>
        ${d.cover_url ? `<img src="${escapeAttr(d.cover_url)}" alt="cover" class="mt-3 max-h-64 border border-neutral-200 object-cover" />` : ""}
        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">bvid:${escapeHtml(d.bvid || "-")}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">streams:${(d.streams || []).length}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">subtitle_len:${(d.subtitle?.text || "").length}</span>
        </div>
      </div>
    `;
  }

  if (p === "xhs") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-neutral-500">${escapeHtml(d.nickname || "")}</div>
        <div class="mt-3 whitespace-pre-wrap border border-neutral-200 bg-neutral-50 p-3 text-sm text-neutral-700">${escapeHtml(d.desc || "")}</div>
        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">images:${(d.image_urls || []).length}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">ocr:${d.image_ocr_success_count ?? 0}/${d.image_ocr_total_count ?? 0}</span>
        </div>
        ${d.image_ocr_text ? `<pre class="mt-3 max-h-56 overflow-auto border border-neutral-200 bg-neutral-950 p-3 font-mono text-xs text-neutral-100">${escapeHtml(d.image_ocr_text)}</pre>` : ""}
      </div>
    `;
  }

  if (p === "wechat") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "(no title)")}</div>
        <div class="mt-3 whitespace-pre-wrap border border-neutral-200 bg-neutral-50 p-3 text-sm text-neutral-700">${escapeHtml(d.desc || "")}</div>
      </div>
    `;
  }

  if (p === "ocr") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">OCR Text</div>
        <pre class="mt-3 max-h-72 overflow-auto border border-neutral-200 bg-neutral-950 p-3 font-mono text-xs text-neutral-100">${escapeHtml(d.text || "")}</pre>
      </div>
    `;
  }

  return `<div class="border border-neutral-200 p-4 text-sm text-neutral-700">未知 provider 数据</div>`;
}

function renderRaw(obj) {
  return `
    <details class="border border-neutral-200 p-4">
      <summary class="cursor-pointer text-sm font-semibold text-neutral-700">Raw JSON</summary>
      <pre class="mt-3 max-h-80 overflow-auto border border-neutral-200 bg-neutral-950 p-3 font-mono text-xs text-neutral-100">${escapeHtml(JSON.stringify(obj, null, 2))}</pre>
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
