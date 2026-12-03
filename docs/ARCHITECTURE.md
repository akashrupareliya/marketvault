# Architecture and development plan

## Implemented system

```mermaid
flowchart LR
    UI[Range desk / CLI / agent] --> API[Versioned API or Python SDK]
    API --> RF[RangeForge prior-session planner]
    RF --> PLAN[Immutable range-plan handle]
    PLAN --> SELECT[Strike / expiry / observed-time limits]
    SELECT --> CAPS[Provider capability and price-basis checks]
    CAPS --> FETCH[Bounded selective request]
    FETCH --> VALIDATE[OHLCV / timestamps / duplicate checks]
    VALIDATE --> STORE[Immutable Parquet + SQLite catalog]
    STORE --> QUERY[DuckDB bounded queries]
    QUERY --> REPLAY[Session aggregation / replay / reference test]
```

One Python process with independent modules is sufficient initially. RangeForge owns range mathematics, not data acquisition policy. MarketVault owns provider access, storage, lineage and query behavior. Strategy logic must consume these stable interfaces rather than call providers directly.

Pandas and NumPy are reused because RangeForge already depends on them. DuckDB handles Parquet queries; PyArrow is used only for bounded remote row groups and local serialization. Adding Polars or Numba before measuring a bottleneck would create a redundant stack. SQLite is the transactional catalog; DuckDB connections are per query. Data snapshots are immutable and hash checked.

Canonical bar timestamps are UTC. Provider minute bars are start-stamped; completed resampled bars are end-stamped. Retrieval queries use `[start,end)`. Historical chain queries require complete source minutes at or before the simulated clock. Trade-observed chains are explicitly incomplete; absence of a trade does not prove a contract was not listed. An OCC identifier does not prove multiplier or deliverable; these remain unknown without reference evidence.

## Hosted topology

**Now:** private authenticated Vercel range desk; no laptop required for range calculations. This is on-demand computation with temporary instance cache. Public GitHub Pages hosts documentation only, not provider data.

**Next durable deployment:** one small Python worker/API service, persistent Parquet volume or private object storage, and a persistent catalog. Authenticate the API; keep data private. Put the public documentation/frontend separately from protected research data. Do not store the durable archive only in a serverless `/tmp` directory. Choose the provider/hosting spend limit before provisioning a paid worker. A single service with a job table is preferable to a queue cluster at this scale.

## Stage 1 — dependable research archive

Deliver: a provider that truly filters option contracts server-side, verified reference/corporate-action data, revision-aware incremental ingestion, durable jobs, backups, and coverage diagnostics. Require actual historical QQQ options observations with known price bases. Reject source substitutions that mix consolidated and single-venue data. Acceptance: real download, interruption recovery, chain selection at a historical clock, and independently checked samples. Existing strict selective blocker must be resolved before claiming complete options coverage.

## Stage 2 — Strategy Builder

Use a versioned declarative strategy schema: universe, timeframe, indicators, entry/exit predicates, risk limits, sizing, option-selection rule, and execution assumptions. No arbitrary Python supplied through the public API. Separate signal generation from portfolio accounting. Persist strategy version, data snapshot, feature version and experiment ID. Start with a small stock strategy and one simple long-option rule; multi-leg strategies follow verified quote/leg synchronization.

## Stage 3 — testing and improvement

Use chronological train/validation/untouched test partitions, walk-forward evaluation, purging/embargo where labels overlap, transaction costs, execution delays, stale-quote rejection and corporate-action handling. Compare to simple baselines. Log every trial, including failed variants, to control selection bias. Improve only on training/validation periods; do not repeatedly optimize against the final holdout. Report drawdown, turnover, exposure, uncertainty, coverage and cost sensitivity alongside returns.

Promotion gate: reproducible results, acceptable missing-data rate, independently checked calculations, bounded risk and out-of-sample stability. Current one-share bar-based reference test is only an integration check, not this stage.

## Stage 4 — paper signals and alerts

Deploy a durable session-aware worker. At each completed bar: check market calendar, watermarks and provider freshness; evaluate approved immutable strategy versions; write a signal event with an idempotency key `(strategy_version, instrument, bar_close, signal_type)`; create an outbox record. A separate notifier handles configured recipients, retries and delivery receipts. No duplicate alert on restart. Never send a signal using stale or revised-inconsistently inputs. Paper trades and live observations stay separate from historical backtests.

Suggested event fields: event ID, strategy version, instrument/contract ID, event time, decision time, price-basis version, dataset watermark, evidence, risk limits, expiry, status and alert-delivery ID. Directional alerts are not orders. Recipient/channel configuration and notification authorization are required before sending anything.

## Stage 5 — continuous supervision

Monitor feed lag, missing sessions, job failures, budget/storage, reconciliation differences, strategy drift and alerts awaiting delivery. Use market sessions rather than constant 24/7 polling for US equities. Stop evaluating when freshness or quality gates fail; show an operational alert. Include heartbeat checks, durable restart recovery, rollbacks and kill switches. Run nightly reconciliation and scheduled backups independently of any AI agent.

AI may explain aggregate results or draft a new strategy version for review. It must not silently tune or promote a live strategy. Neither paid AI nor an always-open chat is required.

## Future execution boundary

No order execution is authorized or implemented. A future broker layer requires separate authorization, paper testing, instrument/position reconciliation, order idempotency, maximum loss limits, kill switch, audit trail and human-controlled enablement. Data licenses must permit the intended trading use; an academic-only source cannot be repurposed silently.
