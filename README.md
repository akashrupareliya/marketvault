# MarketVault

**Range first. Relevant strikes only.** MarketVault is a deterministic research data engine with a RangeForge-powered daily/weekday range desk. Normal Research downloads daily underlying history, not options chains. No paid AI API is required.

This is a functional **0.1 research release**, not a claim that the entire production specification is finished. Read [implementation status](IMPLEMENTATION.md), [provider evidence](docs/PROVIDERS.md), and [acceptance results](docs/VALIDATION.md).

## Use it

Windows: install Python 3.12 (64-bit), extract the release, double-click `Install-MarketVault.bat`, then `Launch-MarketVault.bat`. Choose QQQ and a trading date, then **Research range**. The local address is `http://127.0.0.1:8765`.

Cross-platform:

```sh
python -m venv .venv
# Windows: .venv\Scripts\python -m pip install -e ".[test]"
.venv/bin/python -m pip install -e ".[test]"
marketvault --data-dir data/marketvault init
marketvault --data-dir data/marketvault plan QQQ --session 2026-12-03
marketvault --data-dir data/marketvault serve
```

The installed `marketvault` command is inside your virtual environment's Scripts/bin directory. Activation is optional. Set `MARKETVAULT_DATA_DIR` to keep the same persistent archive across installations. No system-wide settings or administrator privileges are changed. Re-run Install to repair; do not copy virtual environments between folders.

## Research without external APIs

Use your existing daily CSV with `marketvault plan-file SYMBOL --file daily.csv --provenance provenance.json --session YYYY-MM-DD --as-of TIMESTAMP`. This path makes no provider calls; see [offline workflow and input schema](references/offline-research.md). Missing data remains an explicit error. The browser Research button still uses the configured provider; the offline path is currently CLI/SDK only.

## What the range means

RangeForge uses the prior completed close and historical high/low excursions relative to the preceding close. The default sample matches the target weekday; fewer than 20 matching observations triggers a disclosed all-days fallback. The 80th-percentile excursions plus 0.15 ATR padding form a **data selection envelope**, not a statistically calibrated forecast or a trading signal. No current-day high/low or later candle enters a historical plan.

Options selection intersects that envelope with observed contract identity, 3–7 calendar DTE by default, and a 24-contract cap. This can exclude strategies that need farther strikes. Missing delta never becomes a moneyness approximation. Unsupported filters stop clearly.

## Why some options requests are blocked

Syncster's options Parquet files mix many strikes in large row groups. Downloading them and filtering afterward would violate the selective-download default. Only its server-side filtered interface is enabled for options, and that endpoint returned HTTP 501 in verification. No full-chain fallback is enabled. Yahoo's options-chain endpoint also cannot honor server-side strike filters, so it is not used.

The underlying and option strike price bases must match. Yahoo's retrospectively split-adjusted history cannot silently select historical unadjusted strikes from a different source. `plan_from_daily` accepts explicitly verified unadjusted history with provenance; the ordinary Yahoo plan remains useful for range research. This release does **not** claim a successful real historical QQQ options backtest.

## Useful commands

```sh
marketvault providers
marketvault doctor
marketvault coverage --symbol QQQ
marketvault download QQQ --start 2025-06-10T13:30:00Z --end 2025-06-10T20:00:00Z
marketvault query DATASET_HANDLE --timeframe 5m --limit 1000 --output qqq-5m.parquet
marketvault backtest DATASET_HANDLE
marketvault mcp
```

Downloads return dataset handles, provenance and byte counts. Exact completed requests reuse validated snapshots. Failed requests retain their job record and can be retried. The reference backtest is a one-share next-open integration check; it does not establish profitability or realistic options execution.

## Interfaces

- Python: `from marketvault.service import MarketVault`; `plan`, `plan_from_daily`, `download_stocks`, `download_options`, `get_stock_bars`, `get_option_chain`, `coverage`.
- REST: run `marketvault serve`; local OpenAPI at `/docs`. `/v1/plans`, `/v1/providers`, `/v1/coverage`, `/v1/doctor`, `/v1/jobs/download`, `/v1/datasets/{handle}`.
- MCP: official Python MCP SDK, stdio. Five bounded, read-only tools; no implicit downloads or arbitrary SQL/shell access.
- Portable AI instructions: [SKILL.md](SKILL.md). Numerical work stays in Python; return compact plans and dataset handles rather than candles to models.

## Hosted and persistent operation

The `cloud/` deployment is a protected **range desk** that runs independently of your laptop. It uses the same tested range code and UI. Vercel All Deployments authentication is required. The instance cache is ephemeral; it is **not** the durable archive, a background scheduler, or continuous signal monitoring. Full data ingestion is disabled there.

For a durable server, the included Dockerfile runs the full API with a persistent `/data` volume and a required `MARKETVAULT_TOKEN` (at least 32 random characters). Docker is optional for local Windows use. No paid infrastructure subscription, cron schedule, notification recipient, or brokerage order is enabled automatically. See [architecture and roadmap](docs/ARCHITECTURE.md).

## Maintenance

Back up the entire data directory while the service is stopped, including the SQLite catalog and immutable Parquet snapshots. Restore to a new directory, point `MARKETVAULT_DATA_DIR` there, and run `doctor`. Quota defaults to 2 GB; a low-space check prevents new publication. Invalid records produce a quarantine diagnostic; no input prices are silently repaired.

To uninstall, stop the service and remove its application folder after backing up any local data you want to keep. External configured data is separate. No service or startup task is installed.

Original code is MIT licensed; **that does not grant rights to provider data**. Provider candles, credentials, and private research archives are excluded from Git and release bundles.
