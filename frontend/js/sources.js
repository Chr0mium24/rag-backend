import { deleteRagSource, getRagSource, listRagSources, updateRagSource } from "./api.js";
import {
  bindApiKeyInput,
  bindCopyButtons,
  escapeAttr,
  escapeHtml,
  findPrimaryUrl,
  getApiKey,
  normalizePositiveInt,
  readJsonObject,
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
  refreshBtn: document.getElementById("refreshBtn"),
  prevBtn: document.getElementById("prevBtn"),
  nextBtn: document.getElementById("nextBtn"),
  limitInput: document.getElementById("limitInput"),
  sourceList: document.getElementById("sourceList"),
  listMeta: document.getElementById("listMeta"),
  detailView: document.getElementById("detailView"),
};

const state = {
  limit: 20,
  offset: 0,
  total: 0,
  nextOffset: null,
  selectedSourceId: new URLSearchParams(window.location.search).get("source_id") || "",
};

function setLoading(button, loading) {
  if (!button) return;
  button.disabled = loading;
  button.classList.toggle("opacity-50", loading);
  button.classList.toggle("cursor-not-allowed", loading);
}

function updatePagerMeta() {
  const start = state.total === 0 ? 0 : state.offset + 1;
  const end = Math.min(state.offset + state.limit, state.total);
  dom.listMeta.textContent = `${start}-${end} / ${state.total}`;
  dom.prevBtn.disabled = state.offset <= 0;
  dom.nextBtn.disabled = state.nextOffset === null;
  [dom.prevBtn, dom.nextBtn].forEach((button) => {
    button.classList.toggle("opacity-50", button.disabled);
    button.classList.toggle("cursor-not-allowed", button.disabled);
  });
}

function renderSourceList(payload) {
  const items = Array.isArray(payload.items) ? payload.items : [];
  state.total = payload.total || 0;
  state.nextOffset = payload.next_offset ?? null;
  updatePagerMeta();

  if (items.length === 0) {
    dom.sourceList.innerHTML = renderEmptyState("还没有 source", "先去入库页写入文本、链接或文件。");
    return;
  }

  dom.sourceList.innerHTML = items
    .map((item) => {
      const selected = item.source_id === state.selectedSourceId;
      const sourceUrl = findPrimaryUrl(item.metadata);
      return `
        <button
          type="button"
          data-source-id="${escapeAttr(item.source_id)}"
          class="w-full border px-4 py-4 text-left transition ${
            selected
              ? "border-neutral-900 bg-neutral-950 text-neutral-50"
              : "border-neutral-200 bg-white text-neutral-900 hover:border-neutral-500 hover:bg-neutral-50"
          }"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <div class="text-sm font-semibold">${escapeHtml(item.title ? item.title : item.source_id)}</div>
              <div class="mt-1 font-mono text-[11px] ${selected ? "text-neutral-300" : "text-neutral-500"}">${escapeHtml(item.source_id)}</div>
            </div>
            <div class="text-[11px] font-mono ${selected ? "text-neutral-300" : "text-neutral-500"}">${item.chunk_count} chunks</div>
          </div>
          <div class="mt-3 flex flex-wrap gap-2 text-[11px]">
            ${renderFactPills([
              ["type", item.source_type],
            ])}
          </div>
          ${
            sourceUrl
              ? `<div class="mt-3 text-xs ${selected ? "text-cyan-200" : "text-cyan-700"}">${renderAnchor(sourceUrl, "打开来源")}</div>`
              : ""
          }
        </button>
      `;
    })
    .join("");
}

function renderSourceDetail(item) {
  const metadata = item.metadata || {};
  const sourceUrl = findPrimaryUrl(metadata);
  const chunks = Array.isArray(item.chunks) ? item.chunks : [];
  const titleValue = item.title ? escapeAttr(item.title) : "";
  const titleText = escapeHtml(item.title ? item.title : item.source_id);
  const sourceIdText = escapeHtml(item.source_id);
  const metadataJson = escapeHtml(JSON.stringify(metadata, null, 2));

  dom.detailView.innerHTML = `
    <section class="space-y-4">
      <div class="border border-neutral-200 bg-white p-5">
        <div class="flex flex-col gap-3 xl:flex-row xl:items-start xl:justify-between">
          <div>
            <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">Selected Source</div>
            <h2 class="mt-1 text-2xl font-extrabold tracking-tight text-neutral-950">${titleText}</h2>
            <div class="mt-2 font-mono text-xs text-neutral-500">${sourceIdText}</div>
          </div>
          <div class="flex flex-wrap gap-2 text-xs">
            ${renderFactPills([
              ["type", item.source_type],
              ["chunks", item.chunk_count],
            ])}
          </div>
        </div>
        ${sourceUrl ? `<div class="mt-4 text-sm">${renderAnchor(sourceUrl, "打开原始来源")}</div>` : ""}
      </div>

      <div class="grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(320px,0.9fr)]">
        <div class="space-y-4">
          <div class="border border-neutral-200 bg-white p-5">
            <div class="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-neutral-500">Metadata</div>
            ${renderKeyValueGrid(metadata)}
          </div>
          <div class="border border-neutral-200 bg-white p-5">
            <div class="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-neutral-500">Chunks</div>
            <div class="space-y-4">
              ${
                chunks.length > 0
                  ? chunks
                      .map(
                        (chunk) => `
                          <article class="border border-neutral-200 bg-neutral-50 p-4">
                            <div class="mb-3 flex flex-wrap gap-2 text-[11px]">
                              ${renderFactPills([
                                ["index", chunk.chunk_index + 1],
                                ["chars", chunk.char_count],
                                ["id", chunk.id],
                              ])}
                            </div>
                            ${renderCopyBlock(chunk.text || "", "max-h-48")}
                          </article>
                        `
                      )
                      .join("")
                  : `<div class="text-sm text-neutral-500">这个 source 还没有 chunk 数据。</div>`
              }
            </div>
          </div>
        </div>

        <div class="space-y-4">
          <form id="editForm" class="border border-neutral-200 bg-white p-5">
            <div class="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-neutral-500">Update Source</div>
            <label class="mb-2 block text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500" for="editTitle">Title</label>
            <input id="editTitle" type="text" value="${titleValue}" class="w-full border border-neutral-300 px-3 py-3 text-sm outline-none transition focus:border-neutral-900" />
            <label class="mb-2 mt-4 block text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500" for="editMetadata">Metadata JSON</label>
            <textarea id="editMetadata" rows="12" class="w-full border border-neutral-300 px-3 py-3 font-mono text-xs outline-none transition focus:border-neutral-900">${metadataJson}</textarea>
            <label class="mt-4 flex items-center gap-2 text-sm text-neutral-700">
              <input id="replaceMetadata" type="checkbox" class="h-4 w-4 border-neutral-300 text-neutral-900 focus:ring-neutral-900" />
              覆盖 metadata，而不是 merge
            </label>
            <div class="mt-4 flex flex-wrap gap-3">
              <button id="saveSourceBtn" type="submit" class="bg-neutral-950 px-4 py-3 text-sm font-semibold text-white transition hover:bg-neutral-800">保存修改</button>
              <button id="deleteSourceBtn" type="button" class="border border-red-300 px-4 py-3 text-sm font-semibold text-red-700 transition hover:border-red-500 hover:bg-red-50">删除 Source</button>
            </div>
          </form>
          ${renderJsonDetails("Raw Source", item)}
        </div>
      </div>
    </section>
  `;

  const editForm = document.getElementById("editForm");
  const deleteBtn = document.getElementById("deleteSourceBtn");
  editForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await saveSelectedSource();
  });
  deleteBtn?.addEventListener("click", async () => {
    await deleteSelectedSource();
  });
}

async function loadSourceList() {
  setLoading(dom.refreshBtn, true);
  try {
    state.limit = normalizePositiveInt(dom.limitInput.value, 20, { min: 1, max: 100 });
    dom.limitInput.value = String(state.limit);
    const response = await listRagSources({ limit: state.limit, offset: state.offset }, getApiKey(dom.apiKeyInput));
    if (!response.ok) {
      dom.sourceList.innerHTML = renderAlert(`${response.status}: ${response?.payload?.message || "加载失败"}`, "error");
      return;
    }
    const items = Array.isArray(response?.payload?.items) ? response.payload.items : [];
    renderSourceList({ ...response.payload, items });

    if (state.selectedSourceId) {
      const exists = items.some((item) => item.source_id === state.selectedSourceId);
      if (exists) {
        await loadSourceDetail(state.selectedSourceId);
      } else if (items.length > 0) {
        state.selectedSourceId = items[0].source_id;
        await loadSourceDetail(state.selectedSourceId);
      } else {
        dom.detailView.innerHTML = renderEmptyState("没有详情可展示", "左侧出现 source 后，点击任意一项即可查看详情。");
      }
    } else if (items.length > 0) {
      state.selectedSourceId = items[0].source_id;
      await loadSourceDetail(state.selectedSourceId);
    } else {
      dom.detailView.innerHTML = renderEmptyState("没有详情可展示", "左侧出现 source 后，点击任意一项即可查看详情。");
    }
  } catch (error) {
    dom.sourceList.innerHTML = renderAlert(String(error), "error");
  } finally {
    updatePagerMeta();
    setLoading(dom.refreshBtn, false);
  }
}

async function loadSourceDetail(sourceId) {
  if (!sourceId) return;
  state.selectedSourceId = sourceId;
  setStatus(dom.statusText, `加载 ${sourceId} 中...`);
  try {
    const response = await getRagSource(sourceId, getApiKey(dom.apiKeyInput));
    if (!response.ok) {
      dom.detailView.innerHTML = renderAlert(`${response.status}: ${response?.payload?.message || "加载详情失败"}`, "error");
      setStatus(dom.statusText, "详情加载失败");
      return;
    }
    renderSourceDetail(response.payload.item);
    setStatus(dom.statusText, `已加载 ${sourceId}`);
    highlightSelectedSource();
    const url = new URL(window.location.href);
    url.searchParams.set("source_id", sourceId);
    window.history.replaceState({}, "", url.toString());
  } catch (error) {
    dom.detailView.innerHTML = renderAlert(String(error), "error");
    setStatus(dom.statusText, "详情加载失败");
  }
}

function highlightSelectedSource() {
  [...dom.sourceList.querySelectorAll("[data-source-id]")].forEach((button) => {
    const selected = button.getAttribute("data-source-id") === state.selectedSourceId;
    button.classList.toggle("border-neutral-900", selected);
    button.classList.toggle("bg-neutral-950", selected);
    button.classList.toggle("text-neutral-50", selected);
    button.classList.toggle("border-neutral-200", !selected);
    button.classList.toggle("bg-white", !selected);
    button.classList.toggle("text-neutral-900", !selected);
  });
}

async function saveSelectedSource() {
  const titleInput = document.getElementById("editTitle");
  const metadataInput = document.getElementById("editMetadata");
  const replaceInput = document.getElementById("replaceMetadata");
  const saveBtn = document.getElementById("saveSourceBtn");

  setLoading(saveBtn, true);
  setStatus(dom.statusText, "保存中...");
  try {
    const response = await updateRagSource(
      state.selectedSourceId,
      {
        title: titleInput?.value || "",
        metadata: readJsonObject(metadataInput?.value || "{}", "metadata"),
        replaceMetadata: Boolean(replaceInput?.checked),
      },
      getApiKey(dom.apiKeyInput)
    );
    if (!response.ok) {
      dom.detailView.insertAdjacentHTML("afterbegin", renderAlert(`${response.status}: ${response?.payload?.message || "更新失败"}`, "error"));
      setStatus(dom.statusText, "保存失败");
      return;
    }
    renderSourceDetail(response.payload.item);
    await loadSourceList();
    setStatus(dom.statusText, "保存完成");
  } catch (error) {
    dom.detailView.insertAdjacentHTML("afterbegin", renderAlert(String(error), "error"));
    setStatus(dom.statusText, "保存失败");
  } finally {
    setLoading(saveBtn, false);
  }
}

async function deleteSelectedSource() {
  if (!state.selectedSourceId) return;
  const confirmed = window.confirm(`确认删除 source ${state.selectedSourceId} 吗？`);
  if (!confirmed) return;

  const deleteBtn = document.getElementById("deleteSourceBtn");
  setLoading(deleteBtn, true);
  setStatus(dom.statusText, "删除中...");
  try {
    const response = await deleteRagSource(state.selectedSourceId, getApiKey(dom.apiKeyInput));
    if (!response.ok) {
      dom.detailView.insertAdjacentHTML("afterbegin", renderAlert(`${response.status}: ${response?.payload?.message || "删除失败"}`, "error"));
      setStatus(dom.statusText, "删除失败");
      return;
    }
    state.selectedSourceId = "";
    dom.detailView.innerHTML = renderAlert("Source 已删除。", "success");
    await loadSourceList();
    setStatus(dom.statusText, "删除完成");
  } catch (error) {
    dom.detailView.insertAdjacentHTML("afterbegin", renderAlert(String(error), "error"));
    setStatus(dom.statusText, "删除失败");
  } finally {
    setLoading(deleteBtn, false);
  }
}

function bindEvents() {
  bindApiKeyInput(dom.apiKeyInput);
  bindCopyButtons(dom.detailView, (text) => setStatus(dom.statusText, text));
  dom.refreshBtn.addEventListener("click", async () => {
    state.offset = 0;
    await loadSourceList();
  });
  dom.prevBtn.addEventListener("click", async () => {
    if (state.offset <= 0) return;
    state.offset = Math.max(0, state.offset - state.limit);
    await loadSourceList();
  });
  dom.nextBtn.addEventListener("click", async () => {
    if (state.nextOffset === null) return;
    state.offset = state.nextOffset;
    await loadSourceList();
  });
  dom.limitInput.addEventListener("change", async () => {
    state.offset = 0;
    await loadSourceList();
  });
  dom.sourceList.addEventListener("click", async (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const button = target.closest("[data-source-id]");
    if (!button) return;
    await loadSourceDetail(button.getAttribute("data-source-id") || "");
  });
}

async function bootstrap() {
  bindEvents();
  state.limit = normalizePositiveInt(dom.limitInput.value, 20, { min: 1, max: 100 });
  dom.limitInput.value = String(state.limit);
  await loadSourceList();
}

bootstrap();
