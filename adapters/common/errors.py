from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AdapterError(Exception):
    message: str
    provider: str
    operation: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        parts = [f"[{self.provider}.{self.operation}] {self.message}"]
        if self.details:
            parts.append(f"details={self.details}")
        return " ".join(parts)


class AdapterInputError(AdapterError):
    pass


class AdapterConfigError(AdapterError):
    pass


class AdapterRequestError(AdapterError):
    pass


class AdapterResponseError(AdapterError):
    pass

