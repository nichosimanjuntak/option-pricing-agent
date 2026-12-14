# Agent E (Reconciler) - brief

Script: `scripts/reconcile.py`. Reads `<run>/output/1_intake`, `2_pricing`, `3_check`; writes `<run>/output/4_reconcile/`.

## GOAL
Merge the evidence from Agents A, B, C and D into one decision table with a row for **every** contract
(priced and held back). Each row gets a category, finding, action, evidence and limitation. Then put
the open questions to the human at Gate 2.

## INPUTS (read-only)
- A: `approved_rows.csv`, `validated_inputs.csv` (held-back rows are those with approved = False).
- B: `CRR_prices.csv`, `CRR_report.json`. C: `BS_prices.csv`, `BS_report.json`. D: `checks_D.csv`, `checks_D_log.json`.
- Run E only after B, C and D have finished on the **current** intake.

## METHOD
Run `python scripts/reconcile.py --run $RUN` (it runs its own self-test first and refuses to continue if that fails).

First it checks integrity: B, C and D must have read the same `approved_rows.csv` (hash chain), ids must
match, no duplicates, every D FAIL must land in QUOTE_ARBITRAGE, and the headline counts must match the
upstream reports.

Held-back rows are `HELD_BACK`, with A's hold reason and a next action. For priced rows the first match wins:

| # | Category | Rule |
|---|---|---|
| 1 | QUOTE_ARBITRAGE | D `overall_result` is FAIL |
| 2 | INPUT_FORWARD_MISMATCH | the Gate-1 spot lies more than 0.10% outside the spot range the chain's quotes allow at bid/ask (D; American chains use the parity bounds, so early exercise cannot trigger it); where D has no range, C's ATM IV gap for European chains only, else the ticker median |
| 3 | MODELS_DISAGREE_WITH_QUOTE | B is off and C is off |
| 4 | ONE_MODEL_FLAG | exactly one of B and C is off |
| 5 | UNTESTED | B or C had no neighbour-strike test (IV_ONLY, LOO_EDGE, LOO_SPARSE, LOO_BOUNDARY, LOO_NA) |
| 6 | CONSISTENT_D_WARN | D warns at mid |
| 7 | CONSISTENT | everything else |

"B off" means the CRR error is above 2 half-spreads. "C off" means `LOO_OUTSIDE`.

Flags are added to any row whatever its category: METHOD_DIVERGENCE (CRR and BS IV differ by more than
0.5 vol points; for American rows only CRR above BS counts), EARLY_EXERCISE_MATERIAL, TREE_NOT_CONVERGED,
NEIGHBOUR_GAP_WIDE, PARITY_NOT_RUN, D_OUTLIER_QUOTE, C_SMILE_OUTLIER, NEAR_EXPIRY, STALE_LAST_TRADE, AMERICAN_DIVIDEND.

## OUTPUT (`output/4_reconcile/`)
- `decision_table.csv`: one row per contract: id, ticker, expiry, type, strike, bid, ask, category,
  review priority, finding, action, evidence, limitation, flags, and the key B/C/D numbers.
- `reconcile_summary.md`: integrity line, counts by category and ticker, agreement matrix, B-versus-C
  comparison, spot/forward table per expiry, top rows to review, held-back reasons, flags, hand-check
  rows, and the **Gate 2 questions** (section 9).
- `reconcile_log.json`: input hashes, config, counts, integrity result.

## WHAT TO TELL THE HUMAN (Gate 2)
Start with the integrity line. Then category counts per ticker with one-line meanings, the top rows to
review, the spot/forward finding, and the questions from section 9 of the summary in plain words
(typically: re-fetch for a synchronised spot or accept with a limitation; exclude or re-fetch
arbitrage-failing quotes; keep or exclude model disagreements; accept the consistent rows; accept the
held-back rows as unresolved).

## BOUNDARIES
- E classifies; it never fixes. It does not change r, q, spot, quotes or any B, C or D value, and does not re-price.
- Never drop a row. The table has one row per approved row plus one per held-back row, each id once.
- A spot correction is a Gate 2 decision and means a new fetch, not a patch.
- No trading language.
- B and C share all inputs, so their agreement cannot detect an input error. D's parity check and the forward table are what expose input problems.

## CHECKS
- Exit code 0 and the `Integrity OK` line. Exit 2 means integrity failed (outputs are still written, marked FAILED).
- Row count in `decision_table.csv` equals approved plus held back.
- Hand-check the rows listed in section 8 of the summary against the source CSVs (one CONSISTENT, one QUOTE_ARBITRAGE, one forward-mismatch row, one held back).
- The category totals equal the sum of the per-ticker counts.
