import { processFile, processText } from "./api.js";
import { assertDomReady, dom } from "./dom.js";
import { renderMessage, renderResult, setLoading, setStatus } from "./render.js";

const API_KEY_STORAGE_KEY = "spider_ui_api_key";

function getApiKey() {
  return dom.apiKeyInput.value.trim();
}

async function handleProcessText() {
  const text = dom.textInput.value.trim();
  if (!text) {
    renderMessage(dom, "请输入文本内容", "warn");
    return;
  }

  setLoading(dom, true);
  setStatus(dom, "请求中...");
  try {
    const response = await processText(text, getApiKey());
    if (!response.ok) {
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    renderResult(dom, response.payload);
  } catch (err) {
    renderMessage(dom, String(err), "error");
  } finally {
    setLoading(dom, false);
  }
}

async function handleProcessFile(file) {
  setLoading(dom, true);
  setStatus(dom, "上传并处理文件中...");
  try {
    const response = await processFile(file, getApiKey());
    if (!response.ok) {
      renderMessage(dom, `${response.status}: ${JSON.stringify(response.payload)}`, "error");
      return;
    }
    renderResult(dom, response.payload);
  } catch (err) {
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
  dom.textInput.addEventListener("keydown", async (event) => {
    const isSubmitKey = (event.metaKey || event.ctrlKey) && event.key === "Enter";
    if (!isSubmitKey) return;
    event.preventDefault();
    await handleProcessText();
  });

  dom.pickFileBtn.addEventListener("click", () => dom.fileInput.click());
  dom.fileInput.addEventListener("change", async () => {
    const file = dom.fileInput.files?.[0];
    if (!file) return;
    dom.fileNameLabel.textContent = file.name;
    await handleProcessFile(file);
  });
}

function bootstrap() {
  assertDomReady();
  bindEvents();
}

bootstrap();
