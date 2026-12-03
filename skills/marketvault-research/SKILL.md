---
name: marketvault-research
description: Use installed RangeForge and MarketVault to derive daily or weekday range envelopes from local historical files and limit option research to nearby evidenced strikes. Use for reproducible research preparation, not order execution.
---

Locate the installed MarketVault executable and the user's actual daily history. Read [offline workflow](references/offline-research.md) for the runnable command and schema. The skill contains instructions, not a bundled Python runtime or market dataset.

Default to local files when external providers are deferred. Run `plan-file` with an explicit target session, timezone-aware decision cutoff and truthful provenance. Keep outputs in a configurable private data directory. Missing files or incomplete sessions must be reported specifically; never substitute generated prices.

Use the computed weekday envelope before considering options. Report bounds, prior-close anchor/date, ATR14, ADR20, sample count, fallback warnings and plan handle. The envelope limits acquisition; it does not prove probability of profit or specify a trade.

When actual option data is available, intersect observed contracts with the plan's bounds, expiry window and cap. Check underlying/strike adjustment compatibility. Do not widen to a full chain, infer a missing premium, or substitute moneyness for missing point-in-time Greeks. Future observations cannot support a historical choice.

For later strategy work, separate hypotheses, chronological holdout tests, realistic execution assumptions, paper signals and explicitly authorized alerts. The current range plan is not a validated strategy. No live orders or automatic notifications follow from this skill.
