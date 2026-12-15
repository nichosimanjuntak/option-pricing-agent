# Gate 1 decision — run SPY_SPX_20261215T041608Z

- Time: 2026-12-15 12:51:21 Asia/Shanghai (2026-12-15T04:51:21Z)
- What was approved:
  - Fetched inputs as reported in `validation_report.md`: risk-free 4.17% continuous (^IRX, flat), dividend yield 1.08% (SPY history; ^SPX proxy=True), contract styles (SPY american/physical, ^SPX european/cash), multiplier 100.
  - The Gate 1 row proposal: **4,513 of 12,539 rows** (SPY 921: 443 calls / 478 puts; ^SPX 3,592: 1,692 calls / 1,900 puts), rule = INFER_IV/READY, >= 2 days to expiry, OTM/ATM only.
  - The 8,026 held-back rows staying in the decision table as unresolved with their reasons.
  - No fixed volatility override (models infer per-quote).
- The user's words: "approve all"
- approved_rows.csv sha256: 4a9bb994b1a6e10ad6b3ded6df36132669e54420ff6082879955848343099fe1
