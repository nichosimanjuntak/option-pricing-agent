# Gate 2 decision — SPY, ^SPX (2026-12-14 → 2027-01-15)

- Run folder: `runs/SPY_SPX_20261211T084423Z`
- Recorded: 2026-12-11 17:12 +08:00 (Asia/Shanghai)
- User's words: "accept all, please go ahead"

## Questions and answers

1. **Spot/forward** (4,061 INPUT_FORWARD_MISMATCH rows): the option quotes imply a different spot from the file
   spot (SPY median +1.83%, 8/8 chains, 83 rows; ^SPX median −0.79%, 25/25 chains, 3,978 rows).
   Options offered: re-run Agent A with a re-fetched (or parity-implied) spot and re-price, OR accept these rows
   with 'IV/Greeks biased' as a limitation.
   - User answer: **accept** — accept the rows with 'IV/Greeks biased' as a limitation; no re-fetch, no re-price.
2. **Arbitrage-failing quotes** (147 QUOTE_ARBITRAGE rows): options offered: exclude them, OR re-fetch a second
   snapshot and re-check with Agent D.
   - User answer: **accept** — exclude them; no second snapshot.
3. **Acceptance**: accept the 0 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the
   limitations listed in each row.
   - User answer: **accept**.
4. **Held back** (8,487 rows): options offered: accept them as unresolved, OR change Gate 1 rules (e.g.
   --include-itm) and re-run.
   - User answer: **accept** — accept as unresolved; no Gate 1 rule change, no re-run.

## Accepted categories

- **INPUT_FORWARD_MISMATCH** (4,061 rows: SPY 83, ^SPX 3,978) — **accepted**, with 'IV/Greeks biased' recorded
  as a limitation on each row.
- **QUOTE_ARBITRAGE** (147 rows: SPY 6, ^SPX 141) — **excluded**; quote treated as unreliable.
- **CONSISTENT / CONSISTENT_D_WARN / UNTESTED** (0 rows) — **accepted** as the reviewed output (none present).
- **HELD_BACK** (8,487 rows: SPY 3,553, ^SPX 4,934) — **accepted as unresolved**, kept in the decision table.

Accepted set = `output/4_reconcile/decision_table.csv` filtered to the accepted categories
(i.e. INPUT_FORWARD_MISMATCH). No separate CSV is written.
