# Interfaces and conventions

Python:

```python
from marketvault.service import MarketVault
v = MarketVault('data/marketvault')
plan = v.plan('QQQ', '2026-12-03')
result = v.download_stocks('QQQ', '2025-06-10T13:30:00Z', '2025-06-10T20:00:00Z')
bars = v.get_stock_bars(result['dataset'], timeframe='5m')
```

For verified user-supplied daily bars, `plan_from_daily(bars, symbol, session, as_of, provenance, **settings)` saves the same plan schema. A verified unadjusted price basis is required before historical strike retrieval; do not simply relabel adjusted data.

REST examples: `POST /v1/plans` with `{"symbol":"QQQ","session":"2026-12-03"}`; `GET /v1/coverage?symbol=QQQ`; `POST /v1/jobs/download` with asset, symbol, start/end and a plan ID for options. Remote durable services require `Authorization: Bearer ...`; the hosted range desk uses Vercel All Deployments authentication and disables bulk ingestion. Caller input cannot select filesystem paths or arbitrary SQL.

Local MCP configuration (replace executable/data path for your installation):

```json
{"mcpServers":{"marketvault":{"command":"/absolute/path/.venv/bin/marketvault","args":["--data-dir","/absolute/path/private-data","mcp"]}}}
```

Windows executable: `.venv\\Scripts\\marketvault.exe`. This example is for clients accepting `mcpServers` JSON (such as Claude Desktop); Codex uses its own MCP configuration format. Install the skill by placing this repository's `SKILL.md` and `docs/` together in a client-discovered skill directory, or point the agent at this repository. The application runs without either client installed. No claim that every client shares the same configuration format.

Dataset snapshots: content-addressed Parquet plus metadata in SQLite. File digest verified before reads. Exact request replay is cached; failed jobs are explicitly retryable. Queries use `[start,end)` UTC boundaries and enforce row limits. Source bars are start-stamped. Aggregated bars are end-stamped and include `complete` and `observed_minutes`. Incomplete buckets remain flagged, never gap-filled.

`get_option_chain` exposes only completed, prior observed contract bars; it is not a full historical listed-contract master. It includes staleness metadata. Reference contract identities are tuples, not fabricated OCC metadata. `parse_occ` parses identifiers without assuming a multiplier.

Estimated pricing requires explicit spot, strike, exact expiry, observation clock, dated risk-free/dividend/volatility inputs (or actual premium for IV inversion), exercise style, and confirmation of a standard deliverable. BSM is European; CRR uses 300 steps for American exercise. Continuous dividend yield is an assumption, not a discrete dividend model. Vega/rho are per percentage point; theta is per day. Exotic/adjusted deliverables and near-expiry stability beyond tested cases remain unsupported.
