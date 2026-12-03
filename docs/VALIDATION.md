# Validation - December 3, 2026

- Combined local Windows RangeForge and MarketVault tests: **74 passed in 213.03 seconds** (one upstream Starlette deprecation warning). Includes causality, early close/DST, strict selective failures, integrity recovery, duplicate conflicts, retry, API auth, Greeks and read-only MCP registration.
- Real Yahoo plans: QQQ, GOOGL, NVDA; 49 matching-weekday observations per test. No options prices fetched for planning.
- Real Syncster QQQ sample: June 10, 2025, 390 one-minute regular-session observations; 78 complete five-minute bars. Exact request reuse returned cache hit. End-to-end three-plan plus stock-download check took 30.37 seconds on this Windows environment; this is a small-sample measurement, not a scalability claim.
- Reference next-open one-share backtest ran on those genuine bars, five position changes. This is an integration check, not an options test or performance claim. No bid/ask execution was available.
- Actual QQQ options file metadata inspected, but strict server-filter request returned HTTP 501. Real historical options prices were NOT downloaded through a bulk workaround. Options backtest acceptance is blocked.
- Independent numerical oracle: BSM standard case S=K=100, r=.05, q=0, sigma=.2, T=1 gives 10.450583572185565; American no-dividend call converges within tested tolerance. Broader market Greeks, discrete dividends, adjusted contracts and near-expiry robustness remain unverified.

Clean relocated installation, hosted checks and CI results are recorded below when verified. No large-scale billion-row performance claim, all-platform certification or production-readiness claim is made.

## Local continuation

The Windows installer previously completed in a separately extracted folder with a new virtual environment; dependency checks and imports passed. The new offline CLI accepts only explicit local CSV and provenance files. All three skill entrypoints passed the skill-creator structural validator. External provider sign-in and further live API testing are deferred at the user's request. Hosted health was checked earlier; hosted browser Research remains unverified.

Latest local MarketVault regression: **12 passed in 20.56 seconds**, one upstream Starlette warning. The offline CLI test forbids provider calls, checks saved-plan reproducibility and rejects incomplete provenance. RangeForge engine code is unchanged from the prior 74-test combined run; its skill and references were improved.
