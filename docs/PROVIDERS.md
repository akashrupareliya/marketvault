# Provider capability and licensing evidence

Verified December 3, 2026. Capability claims below separate documentation from actual tests.

| Provider | Verified evidence | Options selectivity | Limitations / rights |
|---|---|---|---|
| Yahoo via yfinance | Actual QQQ, GOOGL and NVDA daily range runs; existing RangeForge live regression evidence | Not enabled: chain API does not provide narrow strike filtering | Personal research; split-adjusted historical basis; no public-data redistribution permission assumed |
| Syncster historical-market-data | API catalog, pinned revision, exact QQQ Parquet schemas and HTTP byte ranges; actual QQQ stock minute sample | HF filtered endpoint returned 501; full-year/whole-chain fallback disabled | License `other`, research/education; adjustment unknown; no general redistribution permission verified |
| CryptoSpartan stocks_bars_1m | API catalog, revision and card schema inspected | No options in verified card | Card MIT; source Alpaca Historical Bars; upstream redistribution rights unresolved; adapter not enabled |
| HF Data Library | Official service documentation and terms inspected | No options capability established | Academic/educational use only; registration; single-exchange IEX, not consolidated; not enabled for future trading signals |
| Alpaca, Massive, Tradier, IBKR, Questrade, Databento | Future candidates only | Must verify entitled contract-filter APIs | No account entitlement, pricing or data rights assumed; not implemented |

Syncster pinned dataset revision: `eff0dac55d843b3b83caec819efa213021a3e3e5`.

QQQ 2025 options file is 236,156,646 bytes, 24,013,569 rows, 49 row groups. Folder year means **expiration year**, not observation year. Some observations for that expiration year precede January 1. The schema has `ts, underlying, expiry, right, strike, open, high, low, close, volume`; no bid/ask, Greeks or contract deliverable is present. No optional field is fabricated.

The verified stock sample requested June 10, 2025 regular session only. Remote Parquet pruning read one row group: 8,124,088 transferred bytes from a 17,046,974-byte source file, retaining 390 requested rows. This demonstrates savings against the whole file but also shows that row-group pruning is not byte-exact row filtering. Options do not use this coarse-price fallback because the user requested no unnecessary far-strike prices.

Reuse decisions: reuse RangeForge rather than duplicate indicators; use DuckDB/Arrow Parquet and the official MCP SDK rather than invent a protocol; BSM and CRR estimates are narrowly implemented with independent known-value checks. Broader backtesting platforms (LEAN, VectorBT, Backtesting.py) remain downstream adapters, not competing engines reimplemented here. No comparative superiority claim or large-dataset benchmark is made.

Sources:

- https://huggingface.co/datasets/syncster-data/historical-market-data
- https://huggingface.co/docs/dataset-viewer/filter
- https://huggingface.co/datasets/CryptoSpartan/stocks_bars_1m
- https://hfdatalibrary.com/pages/terms
- https://github.com/ranaroussi/yfinance

Public source licensing covers only original code. Keep all provider market observations and derived private archives outside GitHub Pages and the public repository. Recheck current terms before commercial use, public display or live signals.
