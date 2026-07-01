"""Parsing helpers for Ethereum-style transaction receipts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping


class ReceiptFormatError(ValueError):
    """Raised when a receipt payload cannot be interpreted."""


@dataclass(frozen=True)
class ReceiptSummary:
    """Normalized fields used by the CLI and tests."""

    transaction_hash: str
    status: int | None
    gas_used: int
    log_count: int

    @property
    def failed(self) -> bool:
        """Return True only when the receipt status is explicitly failed."""
        return self.status == 0


def _as_mapping(value: Any, context: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ReceiptFormatError(f"{context} must be a JSON object")
    return value


def _quantity(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ReceiptFormatError(f"{field} must be a quantity, not a boolean")
    if isinstance(value, int):
        if value < 0:
            raise ReceiptFormatError(f"{field} must not be negative")
        return value
    if not isinstance(value, str):
        raise ReceiptFormatError(f"{field} must be a hex string or integer")
    text = value.strip()
    if not text:
        raise ReceiptFormatError(f"{field} must not be empty")
    base = 16 if text.lower().startswith("0x") else 10
    if base == 16:
        text = text[2:]
        if not text:
            raise ReceiptFormatError(f"{field} must contain digits after 0x")
    try:
        parsed = int(text, base)
    except ValueError as exc:
        raise ReceiptFormatError(f"{field} is not a valid quantity: {value!r}") from exc
    if parsed < 0:
        raise ReceiptFormatError(f"{field} must not be negative")
    return parsed


def _status(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        if value in (0, 1):
            return value
        raise ReceiptFormatError("status must be 0 or 1")
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"0", "0x0", "false", "failed"}:
            return 0
        if text in {"1", "0x1", "true", "success"}:
            return 1
        raise ReceiptFormatError(f"status is not recognized: {value!r}")
    raise ReceiptFormatError("status must be a string, integer, boolean, or null")


def _transaction_hash(raw: Mapping[str, Any]) -> str:
    for key in ("transactionHash", "transaction_hash", "hash"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise ReceiptFormatError("transactionHash is required")


def _log_count(raw: Mapping[str, Any]) -> int:
    if "logs" not in raw:
        return 0
    logs = raw["logs"]
    if logs is None:
        return 0
    if isinstance(logs, list):
        return len(logs)
    raise ReceiptFormatError("logs must be an array")


def parse_receipt(value: Any) -> ReceiptSummary:
    """Normalize one receipt object into a ReceiptSummary."""
    raw = _as_mapping(value, "receipt")
    gas_raw = raw.get("gasUsed", raw.get("gas_used"))
    if gas_raw is None:
        raise ReceiptFormatError("gasUsed is required")
    return ReceiptSummary(
        transaction_hash=_transaction_hash(raw),
        status=_status(raw.get("status")),
        gas_used=_quantity(gas_raw, "gasUsed"),
        log_count=_log_count(raw),
    )


def _receipt_items(data: Any) -> Iterable[Any]:
    if isinstance(data, Mapping):
        if "receipts" in data:
            data = data["receipts"]
        else:
            return [data]
    if not isinstance(data, list):
        raise ReceiptFormatError("top-level JSON must be an array or object")
    return data


def load_receipts(path: Path) -> list[ReceiptSummary]:
    """Read and normalize receipts from a JSON file."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReceiptFormatError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReceiptFormatError(f"invalid JSON in {path}: {exc.msg}") from exc
    return [parse_receipt(item) for item in _receipt_items(data)]


def filter_receipts(
    receipts: Iterable[ReceiptSummary], failed_only: bool = False
) -> list[ReceiptSummary]:
    """Return receipts in order, optionally keeping only failed statuses."""
    if failed_only:
        return [receipt for receipt in receipts if receipt.failed]
    return list(receipts)
