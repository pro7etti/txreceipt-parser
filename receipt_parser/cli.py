"""Command line entry point for receipt parsing."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .parser import ReceiptFormatError, ReceiptSummary, filter_receipts, load_receipts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Parse transaction receipts and report gas used and log counts.",
    )
    parser.add_argument("path", type=Path, help="JSON file containing one or more receipts")
    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="only include receipts whose status is explicitly failed",
    )
    return parser


def _status_label(status: int | None) -> str:
    if status == 0:
        return "failed"
    if status == 1:
        return "success"
    return "unknown"


def format_receipt(receipt: ReceiptSummary) -> str:
    return (
        f"{receipt.transaction_hash} "
        f"gas={receipt.gas_used} "
        f"logs={receipt.log_count} "
        f"status={_status_label(receipt.status)}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.path)
    except ReceiptFormatError as exc:
        print(f"receipt: {exc}", file=sys.stderr)
        return 2
    selected = filter_receipts(receipts, failed_only=args.failed_only)
    if not selected:
        print("no receipts matched")
        return 0
    total_gas = 0
    total_logs = 0
    for receipt in selected:
        print(format_receipt(receipt))
        total_gas += receipt.gas_used
        total_logs += receipt.log_count
    print(f"total receipts={len(selected)} gas={total_gas} logs={total_logs}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
