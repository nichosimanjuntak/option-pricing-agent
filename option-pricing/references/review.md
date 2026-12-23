# Reviewer - brief

Script: `scripts/review.py`. Reads `<run>/raw/` and `<run>/output/1_intake` to `4_reconcile`; writes `<run>/output/5_review/`.

## GOAL
Tell the human, before Gate 2, whether the pipeline's outputs can be trusted: recompute a sample of rows from
the raw files with independent code, and check that every handoff and count across the run agrees.
D checks the market quotes; the Reviewer checks the pipeline itself.

## INPUTS (read-only)
- `<run>/raw/`: the chain files, spot files and `pricing_params.json` exactly as fetched.
- `<run>/output/1_intake/`, `2_pricing/`, `3_check/`, `4_reconcile/`: every earlier output.
- Run only after Agent E has finished and its summary says `Integrity: OK`.

## METHOD
Run `python scripts/review.py --run $RUN` (optional: `--per-category N`, default 2; `--seed S`).
The script imports nothing from the other scripts. It has its own Black-Scholes formula, implied-vol solver
(safeguarded Newton, not bisection), CRR tree, parity-forward estimator and hold-reason rules.

| Check | What it tests |
|---|---|
| R1-R3 | every raw contract is in the decision table once; approved + held back = raw; B, C, D cover every approved row |
| R4 | hash chain: B, C, D and E recorded the same `approved_rows.csv` |
| R5-R9 | category counts, D FAIL = QUOTE_ARBITRAGE, every category re-derived with E's rules, hold reasons present, summary numbers match the table |
| R10 | rate and dividend yield re-derived from `pricing_params.json` |
| R11 | mid-implied parity spot per chain re-estimated from the raw chains vs D's (diagnostic) |
| R15 | every value copied into the decision table (prices, IVs, errors, statuses, D verdicts, quotes) equals the upstream file, for all priced rows |
| R16 | required numerical results exist and are valid: finite, non-negative prices and positive IVs wherever a row's status says they were computed |
| R17 | bid-ask feasible spot range per chain re-derived with the Reviewer's own code vs D's (decides INPUT_FORWARD_MISMATCH) |
| R18 | B and C applied the row rules the user approved at Gate 1 (minimum days to expiry, out-of-the-money only), and every approved row meets them (moneyness recomputed by the Reviewer) |
| R12 | spot age per ticker (INFO; WARN above 5 minutes) |
| R13 | spot read before and after each chain: midpoint rule holds; size of the move (WARN above 0.05%) |
| R14 | Gate 1 binding: the `approved_rows.csv` sha256 recorded in `gate1_decision.md` equals the file B, C and D priced (FAIL if not; WARN if no fingerprint was recorded) |
| S1-S7 | sampled rows: quotes vs raw, time to expiry, BS IV, C's price, B's CRR price, strike checks and parity (bid-ask feasibility rule) vs D |
| H1 | sampled held-back rows: first hold reason reproduced from the raw quote |

Results: **FAIL** = the Reviewer's own calculation contradicts the pipeline. **WARN** = a difference with a known
innocent cause (D isolates outlier quotes first; a stale spot). **INFO** = context.
A PASS means the pipeline did what it says with its inputs: counts conserved, copied values equal to their
sources, required results valid, sampled rows recomputed independently. It does not show that the inputs are
right, that a quote is tradable, or that a model price is a fair value.

## OUTPUT (`output/5_review/`)
`review_checks.csv` (one row per check: expected, Reviewer value, difference, tolerance, result),
`review_summary.md` (verdict and tables), `review_log.json` (seed, sample ids, tolerances, input hashes).

## WHAT TO REPORT
The verdict line and the counts; every FAIL with its expected and actual value; every WARN with its explanation;
the spot age per ticker. Put this before the Gate 2 questions.

## BOUNDARIES
- Never edit any input or output of the earlier steps. Never re-run them to "fix" a FAIL.
- A FAIL is reported to the human at Gate 2 as a reason not to accept the run yet. It is not corrected here.
- PASS means the pipeline did what it says with its inputs. It does not mean the inputs (spot, r, q) are right
  or that a quote is a fair price.

## CHECKS
- Exit code 0 (no FAIL) or 2 (at least one FAIL); exit 1 is a missing file.
- `python scripts/review.py --selftest` passes (Lecture 15 values, CRR vs BS, parity forward, butterfly detection,
  category rule, hold reasons).

## Limitations to state
Recalculation uses a sample of rows, though R1-R18 cover every row. Same raw snapshot as the pipeline, so a wrong Yahoo quote cannot
be detected, only a wrong calculation or a broken handoff. S6/S7 use raw neighbours without outlier isolation.
