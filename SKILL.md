---
name: marketvault
description: Plan narrow daily or weekday-based research with RangeForge, inspect market-data coverage, and retrieve only selectively available stock/options observations. Use for historical data preparation and reproducible research, not brokerage execution.
---

Use the installed `marketvault` CLI or Python SDK. Calculations, downloads and storage require no AI model.

1. Honor the requested access mode. When external APIs are deferred, use [offline research](references/offline-research.md) and `plan-file`; do not run `plan` or downloads. Missing local data is a specific blocker, not permission to generate prices.
2. Start with `providers` and `coverage --symbol TICKER`; distinguish documented capability, tested capability and unavailable access.
3. For a daily range, run `plan TICKER --session YYYY-MM-DD`. It downloads underlying daily history only. Read `basis`, sample size, source, price adjustment and warnings. The envelope is a data-acquisition boundary, not a calibrated forecast.
4. Before requesting options, require a saved range plan, compatible verified price bases, bounded dates/DTE, and actual server-side strike filtering. Never download the full chain as an undisclosed fallback. Current Syncster selective retrieval is blocked; do not call it successful.
5. Query by immutable dataset handle. Read only observations known at the simulated clock. Trade-observed chains are incomplete. Missing bid/ask, Greeks, listing dates and deliverables stay unknown.
6. Use point-in-time delta only when available. Estimated BSM/CRR values must carry model, explicit dated inputs, units and assumptions. Do not replace an actual premium with a theoretical one.
7. Prefer aggregate plans, coverage and up to 100 sample rows in model context. MCP tools are read-only; downloads are explicit CLI/SDK/API operations with limits.

Read [provider limitations](docs/PROVIDERS.md) before selecting a source, [interface guide](docs/INTERFACES.md) for calls, and [architecture](docs/ARCHITECTURE.md) for strategy-builder or monitoring work. No live orders, outbound notifications or strategy promotion is authorized by this skill.
