# Gate 1 decision — SPY_SPX_20261211T084423Z

- Time: 2026-12-11 16:49:13 +08:00 (Asia/Shanghai)
- What was approved:
  - The fetched inputs: SPY and ^SPX risk-free 4.15% (continuous, flat for all expiries, source ^IRX), dividend yield 1.07% (continuous, trailing; proxy from SPY for ^SPX); SPY american / physical settlement / multiplier 100; ^SPX european / cash settlement / multiplier 100.
  - Pricing the proposed 4208 of 12695 rows (SPY 89, ^SPX 4119) under the Gate 1 rules (status INFER_IV or READY, at least 2 days to expiry, out-of-the-money or at-the-money only).
  - The 8487 held-back rows remain in the final decision table with their reason (approved = False).
  - No fixed volatility approved; the models infer a volatility from each quote.
- The user's words: "approve, go ahead please"
- approved_rows.csv sha256: 96a0f1c29b625530a2ba0b018c1a2f651a71ea7a40e339eaa7dcd3a14e1abd3e
