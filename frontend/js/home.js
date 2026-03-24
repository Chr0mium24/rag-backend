import { API_KEY_STORAGE_KEY, bindApiKeyInput, getApiKey } from "./shared.js";

const input = document.getElementById("apiKeyInput");
const badge = document.getElementById("apiKeyState");
const shortcuts = [...document.querySelectorAll("[data-page-link]")];

function refreshBadge() {
  const value = getApiKey(input);
  badge.textContent = value ? "已保存 API Key" : "未设置 API Key";
  badge.className = value
    ? "border border-emerald-200 bg-emerald-50 px-2 py-1 font-mono text-[11px] text-emerald-700"
    : "border border-amber-200 bg-amber-50 px-2 py-1 font-mono text-[11px] text-amber-700";
}

function bindShortcutHints() {
  shortcuts.forEach((link) => {
    link.addEventListener("click", () => {
      const key = getApiKey(input);
      if (key) {
        window.localStorage.setItem(API_KEY_STORAGE_KEY, key);
      }
    });
  });
}

function bootstrap() {
  bindApiKeyInput(input);
  input?.addEventListener("change", refreshBadge);
  input?.addEventListener("keyup", refreshBadge);
  bindShortcutHints();
  refreshBadge();
}

bootstrap();
