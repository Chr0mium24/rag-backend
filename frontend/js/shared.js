export const API_KEY_STORAGE_KEY = "rag_backend_ui_api_key";

export function bindApiKeyInput(input) {
  if (!input) return;
  input.value = window.localStorage.getItem(API_KEY_STORAGE_KEY) || "";
  input.addEventListener("change", () => {
    window.localStorage.setItem(API_KEY_STORAGE_KEY, input.value.trim());
  });
}

export function getApiKey(input) {
  return input?.value?.trim() || "";
}

export function setStatus(element, text) {
  if (element) {
    element.textContent = text;
  }
}

export function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function escapeAttr(str) {
  return escapeHtml(str);
}

export function isProbablyUrl(value) {
  return /^https?:\/\//i.test(String(value || "").trim());
}

export function renderAnchor(url, label = url) {
  if (!url || !isProbablyUrl(url)) return escapeHtml(label || "");
  return `<a href="${escapeAttr(url)}" target="_blank" rel="noreferrer" class="inline-flex items-center gap-1 text-cyan-700 underline decoration-cyan-300 underline-offset-2 hover:text-cyan-900 hover:decoration-cyan-700">${escapeHtml(label)}</a>`;
}

export function renderFactPills(items) {
  return items
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(
      ([label, value]) =>
        `<span class="border border-neutral-300 bg-white px-2 py-1 font-mono text-[11px] text-neutral-700">${escapeHtml(label)}:${escapeHtml(String(value))}</span>`
    )
    .join("");
}

export function renderCopyBlock(text, maxHeightClass = "max-h-72") {
  const raw = String(text || "");
  return `
    <div data-copy-block class="relative">
      <button
        data-copy-button="1"
        class="absolute right-2 top-2 border border-neutral-600 bg-neutral-900 px-2 py-1 text-[11px] font-semibold text-neutral-200 transition hover:border-neutral-400 hover:bg-neutral-800"
        type="button"
      >
        复制
      </button>
      <pre class="${maxHeightClass} overflow-auto border border-neutral-200 bg-neutral-950 p-3 pr-16 font-mono text-xs text-neutral-100">${escapeHtml(raw)}</pre>
    </div>
  `;
}

export function renderJsonDetails(label, value, maxHeightClass = "max-h-80") {
  return `
    <details class="border border-neutral-200 bg-white p-4">
      <summary class="cursor-pointer text-sm font-semibold text-neutral-700">${escapeHtml(label)}</summary>
      <div class="mt-3">${renderCopyBlock(JSON.stringify(value, null, 2), maxHeightClass)}</div>
    </details>
  `;
}

export function renderAlert(message, type = "info") {
  const tone =
    type === "error"
      ? "border-red-200 bg-red-50 text-red-800"
      : type === "success"
        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
        : "border-amber-200 bg-amber-50 text-amber-800";
  return `<div class="border px-4 py-3 text-sm ${tone}">${escapeHtml(message)}</div>`;
}

export function renderEmptyState(title, text) {
  return `
    <div class="border border-dashed border-neutral-300 bg-white/70 px-5 py-8 text-center">
      <div class="text-sm font-semibold text-neutral-800">${escapeHtml(title)}</div>
      <div class="mt-2 text-sm text-neutral-500">${escapeHtml(text)}</div>
    </div>
  `;
}

export function readJsonObject(text, fieldName = "metadata") {
  const raw = String(text || "").trim();
  if (!raw) return {};
  let parsed;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error(`${fieldName} 必须是合法 JSON`);
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`${fieldName} 必须是 JSON object`);
  }
  return parsed;
}

export async function copyTextToClipboard(text) {
  const value = String(text ?? "");
  if (!value) return false;
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return true;
  }
  const textarea = document.createElement("textarea");
  textarea.value = value;
  textarea.setAttribute("readonly", "true");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(textarea);
  return ok;
}

export function bindCopyButtons(container, onStatus) {
  if (!container) return;
  container.addEventListener("click", async (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const copyBtn = target.closest("[data-copy-button]");
    if (!copyBtn) return;
    const block = copyBtn.closest("[data-copy-block]");
    const pre = block?.querySelector("pre");
    const text = pre?.textContent || "";
    if (!text.trim()) {
      onStatus?.("无可复制文本");
      return;
    }
    const originalLabel = copyBtn.textContent || "复制";
    try {
      const ok = await copyTextToClipboard(text);
      if (!ok) {
        throw new Error("copy failed");
      }
      onStatus?.("文本已复制");
      copyBtn.textContent = "已复制";
    } catch {
      onStatus?.("复制失败");
      copyBtn.textContent = "失败";
    }
    window.setTimeout(() => {
      copyBtn.textContent = originalLabel;
    }, 1000);
  });
}

const URL_KEYS = [
  "source_ref",
  "url",
  "note_url",
  "video_page_url",
  "author_url",
  "user_url",
  "video_url",
  "up_homepage",
  "cover_url",
  "homepage",
];

export function findPrimaryUrl(value) {
  if (!value) return null;
  if (typeof value === "string" && isProbablyUrl(value)) return value;
  if (Array.isArray(value)) {
    for (const item of value) {
      const nested = findPrimaryUrl(item);
      if (nested) return nested;
    }
    return null;
  }
  if (typeof value === "object") {
    for (const key of URL_KEYS) {
      const candidate = value[key];
      if (typeof candidate === "string" && isProbablyUrl(candidate)) {
        return candidate;
      }
    }
    for (const nested of Object.values(value)) {
      const candidate = findPrimaryUrl(nested);
      if (candidate) return candidate;
    }
  }
  return null;
}

function renderValue(key, value) {
  if (value === null || value === undefined || value === "") {
    return `<span class="text-neutral-400">-</span>`;
  }
  if (typeof value === "string") {
    if (isProbablyUrl(value) || key.toLowerCase().includes("url") || key.toLowerCase().includes("ref")) {
      return renderAnchor(value);
    }
    return `<div class="whitespace-pre-wrap break-words text-sm text-neutral-800">${escapeHtml(value)}</div>`;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return `<div class="text-sm text-neutral-800">${escapeHtml(String(value))}</div>`;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return `<span class="text-neutral-400">[]</span>`;
    }
    return `<div class="space-y-2">${value
      .map((item) => `<div class="rounded-sm border border-neutral-200 bg-white px-3 py-2">${renderValue(key, item)}</div>`)
      .join("")}</div>`;
  }
  return renderKeyValueGrid(value);
}

export function renderKeyValueGrid(obj) {
  const entries = Object.entries(obj || {});
  if (entries.length === 0) {
    return `<div class="text-sm text-neutral-400">无数据</div>`;
  }
  return `<div class="grid gap-3">${entries
    .map(
      ([key, value]) => `
        <div class="border border-neutral-200 bg-neutral-50 p-3">
          <div class="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-neutral-500">${escapeHtml(key)}</div>
          ${renderValue(key, value)}
        </div>
      `
    )
    .join("")}</div>`;
}

export function buildSourceManagerUrl(sourceId) {
  const normalized = String(sourceId || "").trim();
  if (!normalized) {
    return "/ui/sources.html";
  }
  return `/ui/sources.html?source_id=${encodeURIComponent(normalized)}`;
}

export function normalizePositiveInt(value, fallback, { min = 1, max = Number.MAX_SAFE_INTEGER } = {}) {
  const parsed = Number.parseInt(String(value ?? ""), 10);
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.min(max, Math.max(min, parsed));
}
