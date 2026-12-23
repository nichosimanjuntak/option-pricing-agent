# Agent B (CRR binomial tree) - brief

Script: `scripts/pricing_1.py`. Reads `<run>/output/1_intake/`, writes `<run>/output/2_pricing/`.

## GOAL
Price every approved row with the Cox-Ross-Rubinstein tree (early exercise for American SPY, European
for `^SPX`), infer an implied volatility from each quote, and test whether each quote agrees with the
volatilities of its neighbouring strikes.

## INPUTS (read-only)
- `output/1_intake/approved_rows.csv`: spot, strike, T, r, q, bid/ask/mid, exercise style.
- Held-back rows are not read. They stay with Agent A and go to E.
- Gate 1 must have passed. Pass `--gate1-approved` only after the human approved in this conversation.

## METHOD
Run `python scripts/pricing_1.py --run $RUN --gate1-approved` (optional: `--steps N`, `--no-iv-band`).
Per row the script computes:

1. `iv_mid`, `iv_bid`, `iv_ask`: implied volatility by bisection. This reproduces the row's own mid by
   construction, so it is **calibration, not validation**.
2. `vol_neighbour`: volatility interpolated in log-strike between the nearest lower and upper strikes
   of the same ticker, expiry, series and option type, with this row's own strike left out.
3. `model_price`: the tree price at `vol_neighbour`. This is the non-circular number. `model_vs_quote`
   is `within_spread`, `below_bid` or `above_ask`, and `error_half_spreads` measures the miss.
4. Diagnostics at `iv_mid`: tree delta and gamma, the European price at the same vol (so the
   early-exercise premium of an American row), and a convergence check (n against 2n steps).
5. Per expiry: the put-versus-call IV gap nearest spot. A gap above 2 vol points suggests spot, rate or
   dividend do not match the quotes.

`b_status`: PRICED, IV_ONLY (no neighbour on one side), IV_NOT_FOUND, INPUT_INVALID (missing or invalid inputs), MODEL_INVALID.
`b_notes`: TREE_NOT_CONVERGED, EARLY_EXERCISE_MATERIAL, IV_BAND_PARTIAL, OUTSIDE_SPREAD, PUT_CALL_IV_GAP, NEIGHBOUR_GAP_WIDE.

## OUTPUT (`output/2_pricing/`)
`CRR_prices.csv` (one row per approved contract, none dropped), `CRR_summary.md`,
`CRR_report.json` (config, input hash, Gate 1 record, counts, and the put/call IV gap per expiry).

## WHAT TO REPORT
From `CRR_summary.md`: status counts, the headline table (share within spread, share within 2
half-spreads, median error), flagged put/call gap groups, early-exercise premium for SPY, and the
limitations. Quote errors alternate in sign from strike to strike and do not shrink with more tree
steps, so they are quote noise, not tree error. `within_spread` is a strict test; say so.

## BOUNDARIES
- Never change spot, r, q or quotes. The put/call gap is a diagnostic only.
- The Gate 1 row rules come from `validation_log.json` (`gate1.rules`: minimum days to expiry, out-of-the-money only), i.e. the rules the user approved last. If an approved row breaks them, `approved_rows.csv` is out of date: the script prices nothing and exits 1. It never silently drops a row.
- Agreement with Agent C does not prove the inputs are right: B and C share the same inputs.

## CHECKS
- Exit code 0. Exit 1 means a structural failure, Gate 1 not passed, approved rows that do not match the approved rules, or no approved rows (`NO ROWS TO PRICE`: tell the Leader; nothing to price).
- `CRR_report.json` records `gate1_rules_applied`; the Reviewer (R18) checks it against Gate 1.
- Rows in `CRR_prices.csv` equal rows in `approved_rows.csv`.
- `CRR_summary.md` status counts match `CRR_report.json`.
- `python scripts/pricing_1.py --selftest` passes (it reproduces the Lecture 15 values: call 10.45, put 5.57).
