from __future__ import annotations

import json
from typing import Any


def parse_json_object(raw: str | None, *, field_name: str) -> dict[str, Any]:
    if raw is None or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{field_name} must be valid JSON.") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{field_name} must decode to an object.")
    return data
