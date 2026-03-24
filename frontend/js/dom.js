export const dom = {
  ragTextInput: document.getElementById("ragTextInput"),
  ragTitleInput: document.getElementById("ragTitleInput"),
  ragSourceIdInput: document.getElementById("ragSourceIdInput"),
  submitRagTextBtn: document.getElementById("submitRagTextBtn"),
  submitRagImageBtn: document.getElementById("submitRagImageBtn"),
  pickRagImageBtn: document.getElementById("pickRagImageBtn"),
  ragImageInput: document.getElementById("ragImageInput"),
  ragImageNameLabel: document.getElementById("ragImageNameLabel"),
  textInput: document.getElementById("textInput"),
  apiKeyInput: document.getElementById("apiKeyInput"),
  submitTextBtn: document.getElementById("submitTextBtn"),
  pickFileBtn: document.getElementById("pickFileBtn"),
  fileInput: document.getElementById("fileInput"),
  fileNameLabel: document.getElementById("fileNameLabel"),
  statusText: document.getElementById("statusText"),
  copyJsonBtn: document.getElementById("copyJsonBtn"),
  resultView: document.getElementById("resultView"),
  providerTag: document.getElementById("providerTag"),
  routeTag: document.getElementById("routeTag"),
  warnTag: document.getElementById("warnTag"),
};

export function assertDomReady() {
  const missing = Object.entries(dom)
    .filter(([, value]) => !value)
    .map(([key]) => key);
  if (missing.length > 0) {
    throw new Error(`Missing DOM nodes: ${missing.join(", ")}`);
  }
}
