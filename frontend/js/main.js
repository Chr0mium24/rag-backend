import { ingestRag, processFile, processText } from "./api.js";
import { assertDomReady, dom } from "./dom.js";
import { renderMessage, renderResult, setLoading, setStatus } from "./render.js";

const API_KEY_STORAGE_KEY = "rag_backend_ui_api_key";
let latestResult = null;

function getApiKey() {
  return dom.apiKeyInput.value.trim();
}

async function copyTextToClipboard(text) {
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

function flashCopyButton(text) {
  const original = "复制 JSON";
  dom.copyJsonBtn.textContent = text;
  window.setTimeout(() => {
    dom.copyJsonBtn.textContent = original;
  }, 1200);
}

async function copyLatestJson() {
  if (!latestResult) {
    setStatus(dom, "无可复制结果");
    flashCopyButton("无数据");
    return;
  }
  const text = JSON.stringify(latestResult, null, 2);
  try {
    const ok = await copyTextToClipboard(text);
    if (!ok) {
      throw new Error("copy failed");
    }
    setStatus(dom, "JSON 已复制");
    flashCopyButton("已复制");
  } catch {
    setStatus(dom, "复制失败");
    flashCopyButton("失败");
  }
}

async function handleProcessText() {
  const text = dom.textInput.value.trim();
  if (!text) {
    latestResult = null;
    renderMessage(dom, "请输入文本内容", "warn");
    return;
  }

  latestResult = null;
  setLoading(dom, true);
  setStatus(dom, "请求中...");
  try {
    const response = await processText(text, getApiKey());
    if (!response.ok) {
      latestResult = { status: response.status, body: response.payload };
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    latestResult = response.payload;
    renderResult(dom, response.payload);
  } catch (err) {
    latestResult = null;
    renderMessage(dom, String(err), "error");
  } finally {
    setLoading(dom, false);
  }
}

async function handleProcessFile(file) {
  latestResult = null;
  setLoading(dom, true);
  setStatus(dom, "上传并处理文件中...");
  try {
    const response = await processFile(file, getApiKey());
    if (!response.ok) {
      latestResult = { status: response.status, body: response.payload };
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    latestResult = response.payload;
    renderResult(dom, response.payload);
  } catch (err) {
    latestResult = null;
    renderMessage(dom, String(err), "error");
  } finally {
    setLoading(dom, false);
  }
}

function getRagPayload() {
  return {
    text: dom.ragTextInput.value.trim(),
    title: dom.ragTitleInput.value.trim(),
    sourceId: dom.ragSourceIdInput.value.trim(),
  };
}

async function handleRagTextIngest() {
  const payload = getRagPayload();
  if (!payload.text) {
    latestResult = null;
    renderMessage(dom, "请输入文本或链接", "warn");
    return;
  }

  latestResult = null;
  setLoading(dom, true);
  setStatus(dom, "入库文本中...");
  try {
    const response = await ingestRag(payload, getApiKey());
    if (!response.ok) {
      latestResult = { status: response.status, body: response.payload };
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    latestResult = response.payload;
    renderResult(dom, response.payload);
  } catch (err) {
    latestResult = null;
    renderMessage(dom, String(err), "error");
  } finally {
    setLoading(dom, false);
  }
}

async function handleRagImageIngest(file) {
  if (!file) {
    latestResult = null;
    renderMessage(dom, "请选择图片文件", "warn");
    return;
  }

  const payload = getRagPayload();
  latestResult = null;
  setLoading(dom, true);
  setStatus(dom, "入库图片中...");
  try {
    const response = await ingestRag({ ...payload, file }, getApiKey());
    if (!response.ok) {
      latestResult = { status: response.status, body: response.payload };
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    latestResult = response.payload;
    renderResult(dom, response.payload);
  } catch (err) {
    latestResult = null;
    renderMessage(dom, String(err), "error");
  } finally {
    setLoading(dom, false);
  }
}

function bindEvents() {
  dom.apiKeyInput.value = window.localStorage.getItem(API_KEY_STORAGE_KEY) || "";
  dom.apiKeyInput.addEventListener("change", () => {
    window.localStorage.setItem(API_KEY_STORAGE_KEY, getApiKey());
  });

  dom.submitTextBtn.addEventListener("click", handleProcessText);
  dom.submitRagTextBtn.addEventListener("click", handleRagTextIngest);
  dom.submitRagImageBtn.addEventListener("click", async () => {
    const file = dom.ragImageInput.files?.[0];
    await handleRagImageIngest(file);
  });
  dom.textInput.addEventListener("keydown", async (event) => {
    const isSubmitKey = (event.metaKey || event.ctrlKey) && event.key === "Enter";
    if (!isSubmitKey) return;
    event.preventDefault();
    await handleProcessText();
  });
  dom.ragTextInput.addEventListener("keydown", async (event) => {
    const isSubmitKey = (event.metaKey || event.ctrlKey) && event.key === "Enter";
    if (!isSubmitKey) return;
    event.preventDefault();
    await handleRagTextIngest();
  });

  dom.pickFileBtn.addEventListener("click", () => dom.fileInput.click());
  dom.pickRagImageBtn.addEventListener("click", () => dom.ragImageInput.click());
  dom.copyJsonBtn.addEventListener("click", copyLatestJson);
  dom.resultView.addEventListener("click", async (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const copyBtn = target.closest("[data-copy-black-btn]");
    if (!copyBtn) return;
    const block = copyBtn.closest("[data-copy-block]");
    const pre = block?.querySelector("pre");
    const text = pre?.textContent || "";
    if (!text.trim()) {
      setStatus(dom, "无可复制文本");
      return;
    }
    const originalLabel = copyBtn.textContent || "复制";
    try {
      const ok = await copyTextToClipboard(text);
      if (!ok) {
        throw new Error("copy failed");
      }
      setStatus(dom, "文本已复制");
      copyBtn.textContent = "已复制";
      window.setTimeout(() => {
        copyBtn.textContent = originalLabel;
      }, 1000);
    } catch {
      setStatus(dom, "复制失败");
      copyBtn.textContent = "失败";
      window.setTimeout(() => {
        copyBtn.textContent = originalLabel;
      }, 1000);
    }
  });
  dom.fileInput.addEventListener("change", async () => {
    const file = dom.fileInput.files?.[0];
    if (!file) return;
    dom.fileNameLabel.textContent = file.name;
    await handleProcessFile(file);
  });
  dom.ragImageInput.addEventListener("change", () => {
    const file = dom.ragImageInput.files?.[0];
    dom.ragImageNameLabel.textContent = file ? file.name : "";
  });
}

function bootstrap() {
  assertDomReady();
  bindEvents();
}

bootstrap();
