# Offline range research

Use the installed environment executable (Windows: `.venv/Scripts/marketvault.exe`). No activation is required. Work in the extracted application directory or supply an absolute executable path.

```text
marketvault --data-dir PRIVATE_FOLDER plan-file QQQ --file daily.csv --provenance provenance.json --session 2025-06-10 --as-of 2025-06-10T13:30:00Z
```

CSV columns: `date,open,high,low,close,volume`; one completed regular session per row, dates `YYYY-MM-DD`. Supply enough contiguous exchange sessions through the preceding session for warm-up and weekday sampling. About 312 sessions supports the default 252-session study plus warm-up. Missing sessions or invalid OHLC fail clearly. A short weekday sample falls back to all sessions and reports that fact.

Provenance JSON example (replace with truthful source details):
```json
{"source":"user supplied export","adjustment":"unknown","timezone":"America/New_York"}
```

Retain source/export date and any license restrictions. `unadjusted_verified` requires actual evidence from the exporter; never set it just to unlock a download. Split-adjusted prices cannot silently select unadjusted historical strikes. The result adds the source-file SHA-256 and records local-file access. The command does not contact providers or download options.

Read `basis`, `samples`, `anchor_date`, `history_start/end`, `atr14`, `adr20`, `lower/upper`, `warnings` and `provenance`. Store the `plan_id`; the saved plan is in the configured private data directory. Unknown data means no result, never an invented example. Explicit test fixtures must retain TEST FIXTURE provenance and must not support a market conclusion.

For already available option observations use the SDK `select_contracts` only after reconciling price bases. Require contract identity, actual observation time, underlying, right, expiry and strike. A missing premium, quote or Greek stays missing. A range envelope alone does not recommend an option or establish a profitable strategy.
