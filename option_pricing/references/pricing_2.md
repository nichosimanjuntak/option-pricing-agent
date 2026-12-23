# Agent C (Black-Scholes-Merton) - brief

Script: `scripts/pricing_2.py`. Reads `<run>/output/1_intake/`, writes `<run>/output/2_pricing/`.

## GOAL
Price every approved row with the Black-Scholes-Merton formula (European exercise), give an implied
volatility interval per quote, and test each quote against its neighbouring strikes without using the
quote itself. Runs alongside Agent B on the same rows, with a different method.

## INPUTS (read-only)
- `output/1_intake/approved_rows.csv`. Held-back rows are not read.
- Gate 1 must have passed. Pass `--gate1-approved` only after the human approved in this conversation.

## METHOD
Run `python scripts/pricing_2.py --run $RUN --gate1-approved`.
Three results, kept apart:

1. **Calibration**: `iv_bid`, `iv_mid`, `iv_ask` by bisection, plus Greeks at `iv_mid`. A contract
   priced at its own `iv_mid` returns its mid by construction: not evidence.
2. **Forward check** per expiry: the highest out-of-the-money put and the lowest out-of-the-money call
   should have about the same IV (put-call parity). A gap above 2 vol points is `FORWARD_MISMATCH`: spot
   or dividend do not match the quotes, and IVs and Greeks are biased. Reported only.
3. **Out-of-sample (leave-one-out)**: price each contract at the volatility interpolated from the
   nearest strikes below and above it (its own quote unused). The tolerance is the IV half-widths of the
   contract and its neighbours. Smile outliers are removed from the neighbour pool so one bad quote does
   not fail its neighbours. No extrapolation at the edge of the strike grid.

`loo_status`: LOO_INSIDE, LOO_WITHIN_QUOTE_NOISE, LOO_OUTSIDE (a real miss), and the **untested**
states LOO_EDGE, LOO_SPARSE, LOO_BOUNDARY, LOO_NA. Untested is not failed.
`iv_status`: IV_SOLVED, IV_PARTIAL, NO_IV, INPUT_ERROR.

## OUTPUT (`output/2_pricing/`, next to Agent B's files)
`BS_prices.csv` (one row per approved contract, none dropped), `BS_summary.md`, `BS_report.json`.

## WHAT TO REPORT
From `BS_summary.md`: IV status counts, the forward check table (which expiries fail and by how much),
the out-of-sample table (share inside bid/ask, share consistent including quote noise), smile outlier
count, the largest misses, and the limitations.

## BOUNDARIES
- Never change inputs. `FORWARD_MISMATCH` is reported, not corrected.
- SPY is American but is priced here as European, so the Black-Scholes value is a lower bound. Always say so for SPY rows.
- The out-of-sample test is local (nearest strikes) and uses one untimestamped snapshot. A pass means
  the quote fits its neighbours, not that it is a fair or tradable price.

## CHECKS
- Exit code 0. Exit 1 is a structural failure (including approved rows that do not match the Gate 1 rules in `validation_log.json`, or no approved rows: `NO ROWS TO PRICE`); exit 2 means Gate 1 was not approved.
- `BS_report.json` records `gate1_rules_applied` (the same rules Agent B uses); the Reviewer (R18) checks it.
- Rows in `BS_prices.csv` equal rows in `approved_rows.csv`.
- `BS_summary.md` counts match `BS_report.json`.
- `python scripts/pricing_2.py --selftest` passes (Lecture 15 benchmark: call 10.45, put 5.57).
