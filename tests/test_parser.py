import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from receipt_parser.cli import main
from receipt_parser.parser import (
    ReceiptFormatError,
    filter_receipts,
    load_receipts,
    parse_receipt,
)


class ParseReceiptTest(unittest.TestCase):
    def test_parses_hex_quantity_and_logs(self):
        summary = parse_receipt(
            {
                "transactionHash": "0xabc",
                "status": "0x1",
                "gasUsed": "0x5208",
                "logs": [{"address": "0x1"}, {"address": "0x2"}],
            }
        )
        self.assertEqual(summary.transaction_hash, "0xabc")
        self.assertEqual(summary.gas_used, 21000)
        self.assertEqual(summary.log_count, 2)
        self.assertFalse(summary.failed)

    def test_failed_status_and_boolean_status(self):
        failed = parse_receipt(
            {"transactionHash": "0x1", "status": "0x0", "gasUsed": 10, "logs": []}
        )
        success = parse_receipt(
            {"hash": "0x2", "status": True, "gas_used": "42", "logs": []}
        )
        self.assertTrue(failed.failed)
        self.assertFalse(success.failed)
        self.assertEqual(success.transaction_hash, "0x2")
        self.assertEqual(success.gas_used, 42)

    def test_missing_logs_defaults_to_zero(self):
        summary = parse_receipt({"transactionHash": "0x3", "gasUsed": "0x1"})
        self.assertEqual(summary.log_count, 0)
        self.assertIsNone(summary.status)

    def test_rejects_bad_gas(self):
        with self.assertRaises(ReceiptFormatError):
            parse_receipt({"transactionHash": "0x4", "gasUsed": "nope"})

    def test_rejects_non_object_receipt(self):
        with self.assertRaises(ReceiptFormatError):
            parse_receipt(["not", "a", "receipt"])


class LoadReceiptsTest(unittest.TestCase):
    def test_loads_array_payload(self):
        payload = [
            {"transactionHash": "0x1", "status": "0x1", "gasUsed": "0x10", "logs": []},
            {
                "transactionHash": "0x2",
                "status": "0x0",
                "gasUsed": "0x20",
                "logs": [{}],
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            receipts = load_receipts(path)
        self.assertEqual(len(receipts), 2)
        self.assertEqual(receipts[1].log_count, 1)

    def test_loads_wrapped_payload_and_filters_failed(self):
        payload = {
            "receipts": [
                {"transactionHash": "0x1", "status": "0x1", "gasUsed": 1},
                {"transactionHash": "0x2", "status": "0x0", "gasUsed": 2},
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            receipts = load_receipts(path)
        failed = filter_receipts(receipts, failed_only=True)
        self.assertEqual([item.transaction_hash for item in failed], ["0x2"])

    def test_invalid_json_reports_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ReceiptFormatError):
                load_receipts(path)


class CliTest(unittest.TestCase):
    def test_failed_only_output(self):
        payload = {
            "receipts": [
                {"transactionHash": "0x1", "status": "0x1", "gasUsed": "0x10", "logs": []},
                {
                    "transactionHash": "0x2",
                    "status": "0x0",
                    "gasUsed": "0x20",
                    "logs": [{}, {}],
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main([str(path), "--failed-only"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("0x2 gas=32 logs=2 status=failed", text)
        self.assertNotIn("0x1 gas=16", text)
        self.assertIn("total receipts=1 gas=32 logs=2", text)

    def test_missing_file_returns_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.json"
            err = io.StringIO()
            with redirect_stderr(err):
                code = main([str(path)])
        self.assertEqual(code, 2)
        self.assertIn("receipt:", err.getvalue())
