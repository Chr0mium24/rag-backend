import { processFile, processText } from "./api.js";
import { assertDomReady, dom } from "./dom.js";
import { renderMessage, renderResult, setLoading, setStatus } from "./render.js";

const API_KEY_STORAGE_KEY = "spider_ui_api_key";
let latestResult = null;

function getApiKey() {
  return dom.apiKeyInput.value.trim();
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
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "true");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      document.body.removeChild(textarea);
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
  dom.copyJsonBtn.addEventListener("click", copyLatestJson);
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
