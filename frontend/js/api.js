function getAuthHeaders(apiKey) {
  const headers = {};
  const key = apiKey?.trim();
  if (key) headers["X-API-Key"] = key;
  return headers;
}

async function parseResponse(response) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  return {
    ok: response.ok,
    status: response.status,
    payload,
  };
}

export async function ingestRag({ text, file, title, sourceId }, apiKey) {
  const form = new FormData();
  if (text?.trim()) form.append("text", text.trim());
  if (file) form.append("file", file, file.name);
  if (title?.trim()) form.append("title", title.trim());
  if (sourceId?.trim()) form.append("source_id", sourceId.trim());

  const response = await fetch("/v1/rag/ingest", {
    method: "POST",
    headers: getAuthHeaders(apiKey),
    body: form,
  });
  return parseResponse(response);
}
