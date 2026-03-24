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

export async function processText(text, apiKey) {
  const response = await fetch("/debug/v1/process_text", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(apiKey),
    },
    body: JSON.stringify({ text }),
  });
  return parseResponse(response);
}

export async function processFile(file, apiKey) {
  const form = new FormData();
  form.append("file", file, file.name);
  const response = await fetch("/debug/v1/process_file", {
    method: "POST",
    headers: getAuthHeaders(apiKey),
    body: form,
  });
  return parseResponse(response);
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
