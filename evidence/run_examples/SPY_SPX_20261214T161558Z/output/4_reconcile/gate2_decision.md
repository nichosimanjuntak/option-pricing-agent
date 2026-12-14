# Gate 2 decision — run SPY_SPX_20261214T161558Z

- **Time**: 2026-12-15 00:42:30 Asia/Shanghai (2026-12-14 16:42 UTC)
- **Approved by**: user (web)
- **User's words**: "approve all"
- **Inputs to this gate**: reconcile_summary.md (reconcile.py, Integrity OK) and review_summary.md (review.py, verdict PASS with warnings — 158 PASS / 3 WARN / 0 FAIL / 6 INFO).
- **What was approved** (all five Gate 2 questions accepted as-is, no re-run, no re-fetch):
  1. **Spot/forward**: accept the 934 INPUT_FORWARD_MISMATCH rows (SPY, 8/12 chains, quotes imply spot −0.29% off file spot) with the limitation that their IVs/Greeks are biased and must not be used as-is.
  2. **Arbitrage-failing quotes**: keep all 68 QUOTE_ARBITRAGE rows in the decision table with the action "do not use the price, IV or Greeks; quote treated as unreliable"; no second-snapshot re-check.
  3. **Model-vs-quote disagreements**: keep all 157 rows (MODELS_DISAGREE_WITH_QUOTE 75, ONE_MODEL_FLAG 82) flagged "use with caution".
  4. **Acceptance**: accept the 4,078 CONSISTENT (3,330) / CONSISTENT_D_WARN (455) / UNTESTED (293) rows as the reviewed output, with the per-row limitations in the decision table.
  5. **Held back**: accept the 8,054 held-back rows as unresolved with their recorded reasons (Gate 1 rules unchanged, no re-run).
- **Resulting accepted set**: the full decision table (13,291 rows: 5,237 priced + 8,054 held back), all categories, as delivered in decision_table.csv.
- approved_rows.csv sha256: 22ebf2dd3cd642d583bd4ab5e92551ddc8e6622623a6450cef1e1b0ca719515a
