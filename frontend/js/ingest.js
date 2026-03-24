import { ingestRag } from "./api.js";
import {
  bindApiKeyInput,
  bindCopyButtons,
  escapeHtml,
  findPrimaryUrl,
  getApiKey,
  readJsonObject,
  renderAlert,
  renderAnchor,
  renderCopyBlock,
  renderFactPills,
  renderJsonDetails,
  renderKeyValueGrid,
  setStatus,
} from "./shared.js";

const dom = {
  apiKeyInput: document.getElementById("apiKeyInput"),
  statusText: document.getElementById("statusText"),
  textInput: document.getElementById("textInput"),
  textTitleInput: document.getElementById("textTitleInput"),
  textSourceIdInput: document.getElementById("textSourceIdInput"),
  textMetadataInput: document.getElementById("textMetadataInput"),
  submitTextBtn: document.getElementById("submitTextBtn"),
  fileInput: document.getElementById("fileInput"),
  fileName: document.getElementById("fileName"),
  fileTitleInput: document.getElementById("fileTitleInput"),
  fileSourceIdInput: document.getElementById("fileSourceIdInput"),
  fileMetadataInput: document.getElementById("fileMetadataInput"),
  submitFileBtn: document.getElementById("submitFileBtn"),
  resultView: document.getElementById("resultView"),
};

function setLoading(loading) {
  [dom.submitTextBtn, dom.submitFileBtn].forEach((button) => {
    button.disabled = loading;
    button.classList.toggle("opacity-50", loading);
    button.classList.toggle("cursor-not-allowed", loading);
  });
}

function renderResult(result) {
  const metadata = result.metadata || {};
  const summary = metadata.source_summary || {};
  const sourceUrl = findPrimaryUrl(summary) || findPrimaryUrl(metadata);
  const heading = result.title ? escapeHtml(result.title) : "入库完成";
  const facts = renderFactPills([
    ["source_id", result.source_id],
    ["collection", result.collection],
    ["title", result.title],
    ["source_type", result.source_type],
    ["chunk_count", result.chunk_count],
    ["content_length", result.content_length],
  ]);

  dom.resultView.innerHTML = `
    <section class="space-y-4">
      <div class="border border-neutral-200 bg-white p-5">
        <div class="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <div class="text-xs font-semibold uppercase tracking-[0.14em] text-neutral-500">RAG Ingest</div>
            <h2 class="mt-1 text-2xl font-extrabold tracking-tight text-neutral-950">${heading}</h2>
          </div>
          ${sourceUrl ? `<div class="text-sm">${renderAnchor(sourceUrl, "打开原始来源")}</div>` : ""}
        </div>
        <div class="mt-4 flex flex-wrap gap-2">${facts}</div>
      </div>
      <div class="grid gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(320px,1fr)]">
        <div class="border border-neutral-200 bg-white p-5">
          <div class="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-neutral-500">Source Summary</div>
          ${
            Object.keys(summary).length > 0
              ? renderKeyValueGrid(summary)
              : `<div class="text-sm text-neutral-500">本次没有结构化摘要，已经按普通文本或文件入库。</div>`
          }
        </div>
        <div class="space-y-4">
          <div class="border border-neutral-200 bg-white p-5">
            <div class="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-neutral-500">Metadata</div>
            ${renderCopyBlock(JSON.stringify(metadata, null, 2), "max-h-[28rem]")}
          </div>
          ${renderJsonDetails("Raw Result", result, "max-h-[28rem]")}
        </div>
      </div>
    </section>
  `;
}

function renderError(response) {
  const message = response?.payload?.message || response?.payload?.detail?.message || "请求失败";
  dom.resultView.innerHTML = `
    <section class="space-y-4">
      ${renderAlert(`${response.status}: ${message}`, "error")}
      ${renderJsonDetails("Raw Error", response.payload || response)}
    </section>
  `;
}

async function submitTextIngest() {
  const text = dom.textInput.value.trim();
  if (!text) {
    dom.resultView.innerHTML = renderAlert("请输入文本或链接。");
    return;
  }

  setLoading(true);
  setStatus(dom.statusText, "入库文本中...");
  try {
    const response = await ingestRag(
      {
        text,
        title: dom.textTitleInput.value.trim(),
        sourceId: dom.textSourceIdInput.value.trim(),
        metadata: readJsonObject(dom.textMetadataInput.value, "文本 metadata"),
      },
      getApiKey(dom.apiKeyInput)
    );
    if (!response.ok) {
      renderError(response);
      return;
    }
    renderResult(response.payload);
    setStatus(dom.statusText, "文本入库完成");
  } catch (error) {
    dom.resultView.innerHTML = renderAlert(String(error), "error");
    setStatus(dom.statusText, "文本入库失败");
  } finally {
    setLoading(false);
  }
}

async function submitFileIngest() {
  const file = dom.fileInput.files?.[0];
  if (!file) {
    dom.resultView.innerHTML = renderAlert("请选择要上传的文件。");
    return;
  }

  setLoading(true);
  setStatus(dom.statusText, "入库文件中...");
  try {
    const response = await ingestRag(
      {
        file,
        title: dom.fileTitleInput.value.trim(),
        sourceId: dom.fileSourceIdInput.value.trim(),
        metadata: readJsonObject(dom.fileMetadataInput.value, "文件 metadata"),
      },
      getApiKey(dom.apiKeyInput)
    );
    if (!response.ok) {
      renderError(response);
      return;
    }
    renderResult(response.payload);
    setStatus(dom.statusText, "文件入库完成");
  } catch (error) {
    dom.resultView.innerHTML = renderAlert(String(error), "error");
    setStatus(dom.statusText, "文件入库失败");
  } finally {
    setLoading(false);
  }
}

function bootstrap() {
  bindApiKeyInput(dom.apiKeyInput);
  bindCopyButtons(dom.resultView, (text) => setStatus(dom.statusText, text));
  dom.submitTextBtn.addEventListener("click", submitTextIngest);
  dom.submitFileBtn.addEventListener("click", submitFileIngest);
  dom.fileInput.addEventListener("change", () => {
    const file = dom.fileInput.files?.[0];
    dom.fileName.textContent = file ? file.name : "尚未选择文件";
  });
}

bootstrap();
