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

function renderAnchor(url, label) {
  if (!url) return "";
  return `<a href="${escapeAttr(url)}" target="_blank" rel="noreferrer" class="underline decoration-neutral-300 underline-offset-2 hover:decoration-neutral-900">${escapeHtml(label)}</a>`;
}

function markdownToHtml(markdownText) {
  const source = String(markdownText || "");
  if (!source) return "";
  const markedApi = globalThis.marked;
  if (!markedApi || typeof markedApi.parse !== "function") {
    return `<pre class="max-h-72 overflow-auto border border-neutral-200 bg-neutral-50 p-3 font-mono text-xs text-neutral-800">${escapeHtml(source)}</pre>`;
  }
  const rawHtml = markedApi.parse(source, { gfm: true, breaks: true });
  const purifier = globalThis.DOMPurify;
  if (purifier && typeof purifier.sanitize === "function") {
    return purifier.sanitize(rawHtml);
  }
  return rawHtml;
}

function renderCopyableDarkBlock(text, maxHeightClass = "max-h-72") {
  const raw = String(text || "");
  if (!raw) return "";
  return `
    <div data-copy-block class="relative mt-3">
      <button
        data-copy-black-btn="1"
        class="absolute right-2 top-2 border border-neutral-600 bg-neutral-900 px-2 py-1 text-[11px] font-semibold text-neutral-200 transition hover:border-neutral-400 hover:bg-neutral-800"
        type="button"
      >
        复制
      </button>
      <pre class="${maxHeightClass} overflow-auto border border-neutral-200 bg-neutral-950 p-3 pr-16 font-mono text-xs text-neutral-100">${escapeHtml(raw)}</pre>
    </div>
  `;
}

export function setStatus(dom, text) {
  dom.statusText.textContent = text;
}

export function setLoading(dom, loading) {
  dom.submitRagTextBtn.disabled = loading;
  dom.submitRagImageBtn.disabled = loading;
  dom.pickRagImageBtn.disabled = loading;
  dom.submitRagTextBtn.classList.toggle("opacity-50", loading);
  dom.submitRagTextBtn.classList.toggle("cursor-not-allowed", loading);
  dom.submitRagImageBtn.classList.toggle("opacity-50", loading);
  dom.submitRagImageBtn.classList.toggle("cursor-not-allowed", loading);
  dom.pickRagImageBtn.classList.toggle("opacity-50", loading);
  dom.pickRagImageBtn.classList.toggle("cursor-not-allowed", loading);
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
    if (Array.isArray(d.videos)) {
      const videos = d.videos.filter((item) => item && typeof item === "object");
      const itemsHtml = videos
        .map(
          (item, index) => `
            <div class="border border-neutral-200 bg-neutral-50 p-3 text-xs text-neutral-700">
              <div class="font-semibold">${index + 1}. ${escapeHtml(item.title || "(no title)")}</div>
              <div class="mt-1 flex flex-wrap gap-2 font-mono text-[11px] text-neutral-500">
                <span>bvid:${escapeHtml(item.bvid || "-")}</span>
                <span>play:${escapeHtml(item.play ?? "-")}</span>
                <span>danmaku:${escapeHtml(item.danmaku ?? "-")}</span>
              </div>
              <div class="mt-2 grid gap-1">
                ${renderAnchor(item.video_url, "视频链接")}
                ${renderAnchor(item.cover_url, "封面链接")}
              </div>
            </div>
          `
        )
        .join("");
      return `
        <div class="border border-neutral-200 p-4">
          <div class="text-lg font-bold tracking-tight">UP 投稿列表</div>
          <div class="mt-1 text-sm text-neutral-500">${renderAnchor(d.author_url, "UP 主页")}</div>
          <div class="mt-3 flex flex-wrap gap-2 text-xs">
            <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">mid:${escapeHtml(d.mid ?? "-")}</span>
            <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">count:${escapeHtml(d.total_count ?? videos.length)}</span>
            <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">page:${escapeHtml(d.page ?? 1)}/${escapeHtml(d.total_pages ?? 1)}</span>
          </div>
          <div class="mt-3 max-h-72 space-y-2 overflow-auto">${itemsHtml || `<div class="text-xs text-neutral-500">暂无投稿</div>`}</div>
        </div>
      `;
    }

    const direct = d.direct_links || {};
    const subtitleText = d.subtitle?.text || "";
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-neutral-500">${escapeHtml(d.up_name || "")}</div>
        <div class="mt-3 grid gap-2 text-xs text-neutral-700">
          ${renderAnchor(d.video_page_url, "视频页面")}
          ${renderAnchor(d.up_homepage, "UP 主页")}
          ${renderAnchor(d.cover_url, "封面链接")}
          ${renderAnchor(direct.playback, "播放直链")}
          ${renderAnchor(direct.video, "视频直链")}
          ${renderAnchor(direct.audio, "音频直链")}
        </div>
        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">bvid:${escapeHtml(d.bvid || "-")}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">streams:${(d.streams || []).length}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">subtitle_len:${(d.subtitle?.text || "").length}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">subtitle_lang:${escapeHtml(d.subtitle?.language_doc || d.subtitle?.language || "-")}</span>
        </div>
        ${
          subtitleText
            ? renderCopyableDarkBlock(subtitleText, "max-h-56")
            : ""
        }
      </div>
    `;
  }

  if (p === "xhs") {
    if (Array.isArray(d.notes)) {
      const notes = d.notes.filter((item) => item && typeof item === "object");
      const itemsHtml = notes
        .map(
          (item, index) => `
            <div class="border border-neutral-200 bg-neutral-50 p-3 text-xs text-neutral-700">
              <div class="font-semibold">${index + 1}. ${escapeHtml(item.title || "(no title)")}</div>
              <div class="mt-1 truncate text-neutral-500">${escapeHtml(item.desc || "")}</div>
              <div class="mt-1 flex flex-wrap gap-2 font-mono text-[11px] text-neutral-500">
                <span>type:${escapeHtml(item.type || "-")}</span>
                <span>like:${escapeHtml(item.liked_count ?? "-")}</span>
                <span>images:${escapeHtml(Array.isArray(item.image_urls) ? item.image_urls.length : 0)}</span>
              </div>
              <div class="mt-2 grid gap-1">
                ${renderAnchor(item.note_url, "帖子链接")}
                ${renderAnchor(item.video_url, "视频链接")}
              </div>
            </div>
          `
        )
        .join("");
      return `
        <div class="border border-neutral-200 p-4">
          <div class="text-lg font-bold tracking-tight">小红书作者帖子</div>
          <div class="mt-1 text-sm text-neutral-500">${renderAnchor(d.user_url, "作者主页")}</div>
          <div class="mt-3 flex flex-wrap gap-2 text-xs">
            <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">user:${escapeHtml(d.user_id || "-")}</span>
            <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">count:${escapeHtml(d.count ?? notes.length)}</span>
          </div>
          <div class="mt-3 max-h-72 space-y-2 overflow-auto">${itemsHtml || `<div class="text-xs text-neutral-500">暂无帖子</div>`}</div>
        </div>
      `;
    }

    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "")}</div>
        <div class="mt-1 text-sm text-neutral-500">${escapeHtml(d.nickname || "")}</div>
        <div class="mt-3 whitespace-pre-wrap border border-neutral-200 bg-neutral-50 p-3 text-sm text-neutral-700">${escapeHtml(d.desc || "")}</div>
        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">images:${(d.image_urls || []).length}</span>
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">ocr:${d.image_ocr_success_count ?? 0}/${d.image_ocr_total_count ?? 0}</span>
        </div>
        ${d.image_ocr_text ? renderCopyableDarkBlock(d.image_ocr_text, "max-h-56") : ""}
      </div>
    `;
  }

  if (p === "wechat") {
    const imageUrls = Array.isArray(d.image_urls)
      ? d.image_urls.filter((item) => typeof item === "string" && item.trim())
      : [];
    const contentText = typeof d.content_text === "string" ? d.content_text.trim() : "";
    const imageLinks = imageUrls
      .map((url, index) =>
        `<div class="text-xs">${renderAnchor(url, `图片 ${index + 1}`)}</div>`
      )
      .join("");
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-lg font-bold tracking-tight">${escapeHtml(d.title || "(no title)")}</div>
        <div class="mt-3 whitespace-pre-wrap border border-neutral-200 bg-neutral-50 p-3 text-sm text-neutral-700">${escapeHtml(d.desc || "")}</div>
        ${
          contentText
            ? `<div class="mt-3 whitespace-pre-wrap border border-neutral-200 bg-white p-3 text-sm text-neutral-800">${escapeHtml(contentText)}</div>`
            : ""
        }
        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">images:${imageUrls.length}</span>
        </div>
        ${
          imageLinks
            ? `<div class="mt-3 max-h-56 space-y-2 overflow-auto border border-neutral-200 bg-neutral-50 p-3">${imageLinks}</div>`
            : `<div class="mt-3 border border-neutral-200 bg-neutral-50 p-3 text-xs text-neutral-500">未提取到图片链接</div>`
        }
      </div>
    `;
  }

  if (p === "ocr") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">OCR Text</div>
        ${renderCopyableDarkBlock(d.text || "", "max-h-72")}
      </div>
    `;
  }

  if (p === "jina") {
    return `
      <div class="border border-neutral-200 p-4">
        <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">Jina Parsed Markdown</div>
        <div class="markdown-content mt-3 border border-neutral-200 bg-neutral-50 p-4 text-sm leading-7 text-neutral-800">${markdownToHtml(d.text || "")}</div>
      </div>
    `;
  }

  return `<div class="border border-neutral-200 p-4 text-sm text-neutral-700">未知 provider 数据</div>`;
}

function renderRaw(obj) {
  return `
    <details class="border border-neutral-200 p-4">
      <summary class="cursor-pointer text-sm font-semibold text-neutral-700">Raw JSON</summary>
      ${renderCopyableDarkBlock(JSON.stringify(obj, null, 2), "max-h-80")}
    </details>
  `;
}

function renderRagIngestResult(result) {
  const metadata = result.metadata || {};
  const summary = metadata.source_summary || {};
  const metadataJson = JSON.stringify(metadata, null, 2);

  const facts = [
    ["source_id", result.source_id],
    ["collection", result.collection],
    ["title", result.title],
    ["source_type", result.source_type],
    ["chunk_count", result.chunk_count],
    ["content_length", result.content_length],
  ]
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(
      ([key, value]) =>
        `<span class="border border-neutral-300 px-2 py-1 font-mono text-neutral-700">${escapeHtml(key)}:${escapeHtml(value)}</span>`
    )
    .join("");

  const summaryHtml = Object.entries(summary)
    .map(([key, value]) => {
      const normalized =
        typeof value === "string"
          ? value
          : Array.isArray(value) || typeof value === "object"
            ? JSON.stringify(value, null, 2)
            : String(value);
      return `
        <div class="border border-neutral-200 bg-neutral-50 p-3">
          <div class="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-neutral-500">${escapeHtml(key)}</div>
          <div class="whitespace-pre-wrap break-words text-sm text-neutral-800">${escapeHtml(normalized)}</div>
        </div>
      `;
    })
    .join("");

  return `
    <div class="border border-neutral-200 p-4">
      <div class="text-lg font-bold tracking-tight">RAG Ingest Result</div>
      <div class="mt-3 flex flex-wrap gap-2 text-xs">${facts}</div>
      ${
        Object.keys(summary).length
          ? `<div class="mt-4 grid gap-3">${summaryHtml}</div>`
          : `<div class="mt-4 border border-neutral-200 bg-neutral-50 p-3 text-sm text-neutral-500">本次没有结构化摘要，已按普通文本/文件入库。</div>`
      }
      <details class="mt-4 border border-neutral-200 p-4">
        <summary class="cursor-pointer text-sm font-semibold text-neutral-700">Metadata</summary>
        ${renderCopyableDarkBlock(metadataJson, "max-h-72")}
      </details>
    </div>
  `;
}

export function renderResult(dom, result) {
  setStatus(dom, result.ok ? "成功" : "失败");
  setMeta(dom, result);
  const cards = [];

  if (result.ok) {
    if ("provider" in result) {
      cards.push(renderProviderData(result));
    } else if ("source_id" in result && "collection" in result) {
      cards.push(renderRagIngestResult(result));
    } else {
      cards.push(`<div class="border border-neutral-200 p-4 text-sm text-neutral-700">请求成功</div>`);
    }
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
