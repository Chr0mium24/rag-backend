import { searchRag } from "./api.js";
import {
  bindApiKeyInput,
  bindCopyButtons,
  buildSourceManagerUrl,
  escapeHtml,
  findPrimaryUrl,
  getApiKey,
  normalizePositiveInt,
  renderAlert,
  renderAnchor,
  renderCopyBlock,
  renderEmptyState,
  renderFactPills,
  renderJsonDetails,
  renderKeyValueGrid,
  setStatus,
} from "./shared.js";

const dom = {
  apiKeyInput: document.getElementById("apiKeyInput"),
  statusText: document.getElementById("statusText"),
  queryInput: document.getElementById("queryInput"),
  limitInput: document.getElementById("limitInput"),
  sourceIdInput: document.getElementById("sourceIdInput"),
  searchBtn: document.getElementById("searchBtn"),
  resultView: document.getElementById("resultView"),
};

function setLoading(loading) {
  dom.searchBtn.disabled = loading;
  dom.searchBtn.classList.toggle("opacity-50", loading);
  dom.searchBtn.classList.toggle("cursor-not-allowed", loading);
}

function renderSearchResults(result) {
  const items = Array.isArray(result.items) ? result.items : [];
  if (items.length === 0) {
    dom.resultView.innerHTML = renderEmptyState("没有检索结果", "可以试试换个关键词，或缩小 source_id 范围。");
    return;
  }

  const cards = items
    .map((item, index) => {
      const metadata = item.metadata || {};
      const sourceMetadata = metadata.source_metadata || {};
      const sourceUrl = findPrimaryUrl(sourceMetadata);
      const title = metadata.title ? escapeHtml(metadata.title) : "Untitled Source";
      const sourceId = metadata.source_id ? String(metadata.source_id) : "";
      const chunkIndex = Number(metadata.chunk_index || 0) + 1;
      const chunkCount = Number(metadata.chunk_count || 0);
      return `
        <article class="border border-neutral-200 bg-white p-5">
          <div class="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">Hit ${index + 1}</div>
              <h2 class="mt-1 text-lg font-bold tracking-tight text-neutral-950">${title}</h2>
            </div>
            <div class="flex flex-wrap gap-2 text-xs">
              ${renderFactPills([
                ["score", Number(item.score || 0).toFixed(4)],
                ["chunk", `${chunkIndex}/${chunkCount}`],
                ["chars", metadata.char_count],
                ["source_id", sourceId],
              ])}
            </div>
          </div>
          <div class="mt-4 flex flex-wrap gap-4 text-sm">
            <a href="${buildSourceManagerUrl(sourceId)}" class="text-cyan-700 underline decoration-cyan-300 underline-offset-2 hover:text-cyan-900 hover:decoration-cyan-700">打开 Source 详情</a>
            ${sourceUrl ? renderAnchor(sourceUrl, "打开原始来源") : ""}
          </div>
          <div class="mt-4">
            ${renderCopyBlock(item.chunk || "", "max-h-56")}
          </div>
          <details class="mt-4 border border-neutral-200 bg-neutral-50 p-4">
            <summary class="cursor-pointer text-sm font-semibold text-neutral-700">Source Metadata</summary>
            <div class="mt-3">${renderKeyValueGrid(sourceMetadata)}</div>
          </details>
        </article>
      `;
    })
    .join("");

  dom.resultView.innerHTML = `
    <section class="space-y-4">
      <div class="border border-neutral-200 bg-white p-5">
        <div class="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">Search Summary</div>
            <h2 class="mt-1 text-2xl font-extrabold tracking-tight text-neutral-950">${result.count} 个结果</h2>
          </div>
          <div class="flex flex-wrap gap-2 text-xs">
            ${renderFactPills([
              ["limit", result.limit],
              ["collection", result.collection],
              ["query", String(result.query || "")],
            ])}
          </div>
        </div>
      </div>
      ${cards}
      ${renderJsonDetails("Raw Result", result)}
    </section>
  `;
}

async function runSearch() {
  const query = dom.queryInput.value.trim();
  if (!query) {
    dom.resultView.innerHTML = renderAlert("请输入检索关键词。");
    return;
  }

  setLoading(true);
  setStatus(dom.statusText, "检索中...");
  try {
    const response = await searchRag(
      {
        query,
        limit: normalizePositiveInt(dom.limitInput.value, 5, { min: 1, max: 20 }),
        sourceId: dom.sourceIdInput.value.trim(),
      },
      getApiKey(dom.apiKeyInput)
    );
    if (!response.ok) {
      const message = response?.payload?.message || "检索失败";
      dom.resultView.innerHTML = `
        <section class="space-y-4">
          ${renderAlert(`${response.status}: ${message}`, "error")}
          ${renderJsonDetails("Raw Error", response.payload || response)}
        </section>
      `;
      setStatus(dom.statusText, "检索失败");
      return;
    }
    renderSearchResults(response.payload);
    setStatus(dom.statusText, `完成，共 ${response.payload.count} 个结果`);
  } catch (error) {
    dom.resultView.innerHTML = renderAlert(String(error), "error");
    setStatus(dom.statusText, "检索失败");
  } finally {
    setLoading(false);
  }
}

function bootstrap() {
  bindApiKeyInput(dom.apiKeyInput);
  bindCopyButtons(dom.resultView, (text) => setStatus(dom.statusText, text));
  dom.searchBtn.addEventListener("click", runSearch);
  dom.queryInput.addEventListener("keydown", async (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      await runSearch();
    }
  });
}

bootstrap();
