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

export function setStatus(dom, text) {
  dom.statusText.textContent = text;
}

export function setLoading(dom, loading) {
  dom.submitTextBtn.disabled = loading;
  dom.pickFileBtn.disabled = loading;
  dom.submitTextBtn.classList.toggle("opacity-50", loading);
  dom.submitTextBtn.classList.toggle("cursor-not-allowed", loading);
  dom.pickFileBtn.classList.toggle("opacity-50", loading);
  dom.pickFileBtn.classList.toggle("cursor-not-allowed", loading);
}

function setMeta(dom, result) {
  dom.providerTag.textContent = `provider:${result?.provider || "-"}`;
  dom.routeTag.textContent = `route:${result?.route || "-"}`;
  const count = Array.isArray(result?.warnings) ? result.warnings.length : 0;
  dom.warnTag.textContent = `warn:${count}`;
}

export function renderMessage(dom, message, type = "info") {
  setStatus(dom, type === "error" ? "失败" : "完成");
  setMeta(dom, {});
  const color =
    type === "error"
      ? "border-red-200 bg-red-50 text-red-700"
      : "border-amber-200 bg-amber-50 text-amber-700";
  dom.resultView.innerHTML = `<div class="border px-4 py-3 text-sm ${color}">${escapeHtml(message)}</div>`;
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

export function renderResult(dom, result) {
  setStatus(dom, result.ok ? "成功" : "失败");
  setMeta(dom, result);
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
  dom.resultView.innerHTML = cards.join("");
}
