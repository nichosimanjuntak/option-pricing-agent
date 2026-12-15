# Gate 2 decision — run SPY_SPX_20261215T041608Z

- Time: 2026-12-15 13:08:38 +08:00 (Asia/Shanghai)
- Tickers: SPY, ^SPX — expiry window 2026-12-14 to 2027-01-15
- Decided by: the human, via the Leader. The Leader did not answer for the user.

## Questions and answers

1. **Spot/forward mismatch (3,646 priced rows: SPY 58, ^SPX 3,588)** — re-run Agent A with a re-fetched (or parity-implied) spot, or accept these rows with 'IV/Greeks biased' as a limitation?
   **User answer: accept.** These rows stay in the final set with 'IV/Greeks biased under the stated inputs' as a stated limitation. No re-run, no new fetch.
2. **Arbitrage-failing quotes (4 rows, all ^SPX)** — exclude them, or re-fetch a second snapshot and re-check with Agent D?
   **User answer: exclude.** The 4 quotes (SPXW261231P05720000, SPXW261231P05730000, SPXW261231P06385000, SPX270115P04925000) are excluded from the reviewed/final set; their B/C price, IV and Greeks are not to be used.
3. **Model-vs-quote disagreements (3 rows, no arbitrage)** — keep them as 'use with caution' or exclude them?
   **User answer: keep.** The 3 ONE_MODEL_FLAG rows stay in the final set, marked 'use with caution'.
4. **Acceptance** — accept the 860 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the limitations listed in each row?
   **User answer: accept.** The 802 CONSISTENT, 11 CONSISTENT_D_WARN and 47 UNTESTED rows are the reviewed output, with each row's listed limitations.
5. **Held back (8,026 rows)** — accept them as unresolved, or change Gate 1 rules (e.g. --include-itm) and re-run?
   **User answer: accept.** The 8,026 held-back rows remain unresolved, never priced; no Gate 1 rule change, no re-run.

## Accepted categories (final set = decision_table.csv filtered to these)

| Category | Rows | In final set? |
|---|---|---|
| CONSISTENT | 802 | Yes |
| CONSISTENT_D_WARN | 11 | Yes |
| UNTESTED | 47 | Yes |
| ONE_MODEL_FLAG | 3 | Yes, 'use with caution' |
| INPUT_FORWARD_MISMATCH | 3,646 | Yes, 'IV/Greeks biased' limitation |
| QUOTE_ARBITRAGE | 4 | **No — excluded by user** |
| HELD_BACK | 8,026 | No — accepted as unresolved |

- Final set: 4,509 rows (4,513 priced minus 4 excluded QUOTE_ARBITRAGE).
- Accepted as unresolved, not priced: 8,026 held-back rows.
- No separate CSV is produced: the accepted set is decision_table.csv filtered to the accepted categories above.
