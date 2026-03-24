function getAuthHeaders(apiKey) {
  const headers = {};
  const key = apiKey?.trim();
  if (key) {
    headers["X-API-Key"] = key;
  }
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

async function requestJson(path, { method = "GET", apiKey, body } = {}) {
  const headers = {
    ...getAuthHeaders(apiKey),
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return parseResponse(response);
}

export async function ingestRag({ text, file, title, sourceId, metadata }, apiKey) {
  const form = new FormData();
  if (text?.trim()) form.append("text", text.trim());
  if (file) form.append("file", file, file.name);
  if (title?.trim()) form.append("title", title.trim());
  if (sourceId?.trim()) form.append("source_id", sourceId.trim());
  if (metadata && Object.keys(metadata).length > 0) {
    form.append("metadata_json", JSON.stringify(metadata));
  }

  const response = await fetch("/v1/rag/ingest", {
    method: "POST",
    headers: getAuthHeaders(apiKey),
    body: form,
  });
  return parseResponse(response);
}

export async function searchRag({ query, limit, sourceId }, apiKey) {
  return requestJson("/v1/rag/search", {
    method: "POST",
    apiKey,
    body: {
      query,
      limit,
      source_id: sourceId || undefined,
    },
  });
}

export async function listRagSources({ limit = 20, offset = 0 } = {}, apiKey) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  const response = await fetch(`/v1/rag/sources?${params.toString()}`, {
    method: "GET",
    headers: getAuthHeaders(apiKey),
  });
  return parseResponse(response);
}

export async function getRagSource(sourceId, apiKey) {
  const response = await fetch(`/v1/rag/sources/${encodeURIComponent(sourceId)}`, {
    method: "GET",
    headers: getAuthHeaders(apiKey),
  });
  return parseResponse(response);
}

export async function updateRagSource(sourceId, { title, metadata, replaceMetadata }, apiKey) {
  const body = {};
  if (title?.trim()) {
    body.title = title.trim();
  }
  if (metadata && Object.keys(metadata).length > 0) {
    body.metadata = metadata;
  } else if (replaceMetadata) {
    body.metadata = {};
  }
  body.replace_metadata = Boolean(replaceMetadata);

  return requestJson(`/v1/rag/sources/${encodeURIComponent(sourceId)}`, {
    method: "PATCH",
    apiKey,
    body,
  });
}

export async function deleteRagSource(sourceId, apiKey) {
  const response = await fetch(`/v1/rag/sources/${encodeURIComponent(sourceId)}`, {
    method: "DELETE",
    headers: getAuthHeaders(apiKey),
  });
  return parseResponse(response);
}
