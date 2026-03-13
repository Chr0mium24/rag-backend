from __future__ import annotations

import sys
from pathlib import Path


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def ensure_vendor_on_path(vendor_name: str) -> Path:
    vendor_dir = _repo_root() / "vendors" / vendor_name
    if not vendor_dir.exists():
        raise RuntimeError(f"Vendor not found: {vendor_dir}")

    vendor_path = str(vendor_dir)
    if vendor_path not in sys.path:
        sys.path.insert(0, vendor_path)
    return vendor_dir

