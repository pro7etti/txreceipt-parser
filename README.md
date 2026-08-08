# txreceipt-parser

Read Ethereum-style transaction receipt JSON and print gas used and log counts per transaction. The CLI accepts a file path and can restrict output to failed transactions.

```sh
python -m receipt_parser.cli receipts.json --failed-only
```

Each line reports the transaction hash, gas used, log count, and status. A final total line aggregates the selected receipts.

Tests use unittest discovery under tests/.
