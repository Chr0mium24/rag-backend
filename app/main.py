from __future__ import annotations

import json
import sys

from app.provider_service import get_provider_service


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: uv run python -m app.main "<text>"')
        raise SystemExit(2)

    text = sys.argv[1]
    result = get_provider_service().process_text(text)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
