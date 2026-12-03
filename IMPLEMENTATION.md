# Implementation and acceptance status

## Phase 0 - completed discovery, limited provider verification
Latest local/remote RangeForge 0.4.0 verified before changes; upgraded shared planner to 0.5. No prior MarketVault repo found. Verified Syncster catalog/revision/schemas/ranges; tested live filtered options endpoint and recorded 501. Compared capability/rights of Yahoo, CryptoSpartan, HF Data Library. See docs/PROVIDERS.md.

## Phase 1 - functional stock foundation; options source blocked
Implemented bounded provider interface, real stock ingestion, Parquet/SQLite catalog, DuckDB queries, CLI, snapshot digests and duplicate checks. Actual QQQ stock sample passes. Strict selective options interface exists, but verified real options acquisition is blocked; this phase is not fully accepted.

## Phase 2 - partial integrity and options analytics
Implemented observed-only chain selection, completed-bar clock guards, tuple/OCC parsing, BSM/CRR estimates with dated inputs, expiry validation and provenance. Full historical listed master, independently verified corporate actions, accurate adjusted deliverables, discrete-dividend pricing and market Greek comparison remain blocked/unimplemented. No complete-chain claim.

## Phase 3 - functional research integration with limits
Shared RangeForge planner, SDK, five-minute aggregation, cutoff replay iterator and genuine stock reference backtest implemented. Interactive replay controls, VectorBT/LEAN adapters, portfolio accounting, option execution model and large-scale benchmarks remain future work.

## Phase 4 - functional interfaces
CLI, bounded REST, official MCP read-only tools, portable skill and dashboard implemented. Hosted protected range desk prepared; full archive runs locally or on a persistent authenticated worker. No background scheduler, emails or trading alerts have been enabled.

## Phase 5 - partial hardening
Local tests and real-data checks recorded in docs/VALIDATION.md. Source history credential-pattern scan passed (97 tracked text blobs). CI and clean installer verification are being run. Dependency security audit, adversarial multi-user testing, broad numerical oracle coverage, full crash recovery, range-resumable jobs, retention/compaction, backup automation and billion-row benchmarks remain incomplete.

## Minimum acceptance checklist
1 clean install: pending recorded check; 2 portable init: implemented/tested; 3 verified free provider: pass; 4 real QQQ stock: pass; 5 real selectively downloaded historical QQQ options: BLOCKED (provider 501 plus adjustment compatibility); 6 persistent local storage: pass; 7 offline query: pass; 8 complete five-minute generation: pass; 9 historical observed-contract selection: fixture tests only; 10 delta/DTE: tests, real Greeks unavailable; 11 estimates labeled: pass; 12 causal guards: pass for tested paths; 13 coverage: snapshot coverage implemented, full interval heatmap incomplete; 14 missing data: explicit; 15 duplicate-free ingestion: tested; 16 failed-job retry: tested, arbitrary crash/range resume incomplete; 17 RangeForge planner integration: pass, full intraday export adapter deferred; 18 reference stock backtest: pass, options blocked; 19 CLI: implemented; 20 tests: 74 pass combined; 21 documentation: present; 22 no mandatory paid services: local path yes; 23 no fabricated normal data: enforced/tested.

Remaining legitimate alternatives: use an entitled provider with server-side contract/strike selection and verified reference/adjustment metadata, or import a small already-authorized contract-specific dataset. Do not defeat the selective default by fetching all strikes. No claim that all six phases are complete.
