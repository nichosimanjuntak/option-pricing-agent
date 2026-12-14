# Agent D (Independent no-arbitrage checker) - brief

Script: `scripts/checks.py`. Reads `<run>/output/1_intake/`, writes `<run>/output/3_check/`.

## GOAL
Check every approved row against model-free no-arbitrage rules using market quotes only. D's verdict
must not depend on either pricer, which is why it is independent.

## INPUTS (read-only)
- `output/1_intake/approved_rows.csv`: the rows being judged.
- `output/1_intake/validated_inputs.csv`: its usable rows (status INFER_IV/READY) are used only as reference
  legs (the in-the-money partner for parity, the neighbouring strikes for monotonicity and convexity).
- **Never `CRR_*` or `BS_*` files.** The script refuses them. Do not open them before D has finished.

## METHOD
Run `python scripts/checks.py --run $RUN`. Four checks per row (same ticker, expiry, series, option type):

| Check | What it tests |
|---|---|
| C1 bounds | Quote sanity and price bounds (European and American forms) |
| C2 monotone | Calls fall and puts rise with strike; price change is at most (K_hi - K_lo) times the discount factor |
| C3 convex | Butterfly: the middle strike is not priced above the weighted average of its neighbours |
| C4 parity | European: C - P = S e^-qT - K e^-rT. American: the bounds S e^-qT - K <= C - P <= S - K e^-rT. Judged by bid-ask feasibility (v1.1): each call/put pair gives the spot range for which some prices inside its bid/ask satisfy parity |

Outlier isolation first: in each strike chain the quote involved in the most executable violations is
removed repeatedly until the chain is arbitrage-free, then any removed quote that fits back is
re-admitted. Removed quotes are flagged `outlier_quote` and FAIL. Other rows are checked against the
nearest clean strikes, so a good quote is not failed because its neighbour is bad.

Verdicts: **FAIL** = the violation is executable at bid/ask by more than the tolerance (a real
arbitrage signal or a bad quote). For parity this means the pair's bid-ask spot range cannot meet the
range shared by the largest consistent group of other liquid pairs in the chain, so a box spread is
executable at bid/ask; a mid-implied forward never produces a FAIL. **WARN** = only mid prices break the
rule, or the Gate-1 spot lies outside the pair's bid-ask range (an input/timing diagnostic, not a quote
failure).
**PASS** = every check that could be run passed. **NA** = a check could not run. `overall_result` is
FAIL, then WARN, then PASS; `NOT_TESTED` if every check is NA.

## OUTPUT (`output/3_check/`)
`checks_D.csv` (one row per approved contract: each check's status, numbers and evidence),
`checks_D_summary.md`, `checks_D_log.json` (config, input hashes, integrity findings, and per chain the
bid-ask feasible spot range and how far the Gate-1 spot lies outside it, plus the mid-implied spot as a
diagnostic).

## WHAT TO REPORT
Counts per ticker and check; the worst failures with their evidence; outlier count; per ticker, how far
the Gate-1 spot lies outside the spot range the quotes allow at bid/ask (a steady gap means the spot or
dividend input does not match the quotes, not that quotes are bad); coverage gaps (parity is NA when the in-the-money partner was held back at Gate 1).

## BOUNDARIES
- Read market quotes only. Do not use B or C outputs to explain or soften a verdict.
- FAIL means "quote unreliable or inconsistent". It never means "trade this".

## CHECKS
- Exit code 0. Exit 2 is a fatal input problem (missing file or column, duplicates, non-numeric values).
- Rows in `checks_D.csv` equal rows in `approved_rows.csv`.
- Overall counts in the summary match `checks_D_log.json`.
- `python scripts/checks.py --self-test` passes (note the hyphen).

## Limitations to state
One untimestamped Yahoo snapshot, so legs may be quoted at slightly different moments. Continuous
dividend yield only. American parity is tested only through its bounds, so early exercise never causes
a FAIL or a spot mismatch, but the test is weaker for American chains. No calendar (across-expiry) checks.
All results are consistency diagnostics under the stated inputs and tolerances, not proof of a tradable
arbitrage.
