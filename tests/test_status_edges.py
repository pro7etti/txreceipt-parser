import unittest

from receipt_parser.parser import ReceiptFormatError, parse_receipt


class StatusEdgeTest(unittest.TestCase):
    def test_missing_status_is_not_failed(self):
        summary = parse_receipt(
            {"transactionHash": "0xaaa", "gasUsed": "0x10", "logs": []}
        )
        self.assertIsNone(summary.status)
        self.assertFalse(summary.failed)

    def test_string_status_aliases(self):
        failed = parse_receipt(
            {"transactionHash": "0xbbb", "status": "failed", "gasUsed": 1}
        )
        success = parse_receipt(
            {"transactionHash": "0xccc", "status": "success", "gasUsed": 1}
        )
        self.assertTrue(failed.failed)
        self.assertFalse(success.failed)

    def test_rejects_unknown_status(self):
        with self.assertRaises(ReceiptFormatError):
            parse_receipt(
                {"transactionHash": "0xddd", "status": "maybe", "gasUsed": 1}
            )
