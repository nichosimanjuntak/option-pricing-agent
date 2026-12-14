# Reviewer - independent review of SPY_SPX_20261211T084423Z (review.py v1.0.0)

- Verdict: **PASS with warnings** (85 PASS, 3 WARN, 0 FAIL, 3 INFO)
- Sample: 12 rows (2 per category and per hold reason), seed 585292270
- The Reviewer re-reads the raw chain files and uses its own code (Black-Scholes, implied-vol solver, CRR tree, parity forward, hold-reason rules). It imports nothing from the other scripts and changes nothing.

## 1. Run-level checks

| Check | Scope | Result | Detail |
|---|---|---|---|
| R1 | run | PASS | raw contracts 12695, decision table rows 12695, missing 0, extra 0, duplicate ids 0 |
| R2 | run | PASS | approved 4208 + held back 8487 = 12695 vs raw 12695; overlap 0 |
| R3 | run | PASS | B CRR_prices: 4208 ids vs 4208 approved; missing 0, extra 0 |
| R3 | run | PASS | C BS_prices: 4208 ids vs 4208 approved; missing 0, extra 0 |
| R3 | run | PASS | D checks_D: 4208 ids vs 4208 approved; missing 0, extra 0 |
| R4 | run | PASS | B recorded approved_rows.csv sha256 |
| R4 | run | PASS | C recorded approved_rows.csv sha256 |
| R4 | run | PASS | D recorded approved_rows.csv sha256 |
| R4 | run | PASS | E recorded approved_rows.csv sha256 |
| R14 | run | PASS | approved_rows.csv the human approved at Gate 1 (gate1_decision.md) vs the file B, C and D priced |
| R5 | run | PASS | category counts: decision_table.csv vs reconcile_log.json |
| R6 | run | PASS | D FAIL rows 147 vs QUOTE_ARBITRAGE rows 147; D FAIL not QA 0, QA not D FAIL 0 |
| R7 | run | PASS | 4163 priced rows re-derived with E's rules, 0 disagree; 45 rows have no chain parity estimate (E used a C/B fallback) and were not re-derived |
| R8 | run | PASS | held-back rows 8487 (intake 8487), 0 without a hold reason |
| R9 | run | PASS | integrity line in reconcile_summary.md vs reconcile_log.json |
| R9 | run | PASS | summary 'Rows:' line vs decision table |
| R9 | run | PASS | Gate 2 acceptance count in the summary vs table |
| R10 | run:SPY | PASS | SPY continuous rate = ln(1 + ^IRX 4.2400%/100) |
| R10 | run:SPY | PASS | SPY continuous dividend yield = ln(1 + 7.583/703.50) |
| R10 | run:^SPX | PASS | ^SPX continuous rate = ln(1 + ^IRX 4.2400%/100) |
| R10 | run:^SPX | PASS | ^SPX continuous dividend yield = ln(1 + 7.583/703.50) |
| R12 | run:SPY | WARN | SPY oldest spot timestamp is 704.4 min before its chain's retrieval time (median 704.4 min over 12 chains; Yahoo quotes carry no timestamp) |
| R13 | run:SPY | PASS | SPY spot used = midpoint of the readings before and after each chain (12 chains) |
| R13 | run:SPY | INFO | SPY spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 12 chains above 0.05% |
| R12 | run:^SPX | WARN | ^SPX oldest spot timestamp is 684.5 min before its chain's retrieval time (median 684.5 min over 23 chains; Yahoo quotes carry no timestamp) |
| R13 | run:^SPX | PASS | ^SPX spot used = midpoint of the readings before and after each chain (23 chains) |
| R13 | run:^SPX | INFO | ^SPX spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 23 chains above 0.05% |

R11 parity-implied spot, Reviewer vs D: 28 of 28 chains within 0.05 percentage points; largest difference 0.0453 pp.

## 2. Sampled rows (recomputed from the raw files)

| Check | Row | Result | Expected (pipeline) | Reviewer | Detail |
|---|---|---|---|---|---|
| S1 | `SPXW261222P06970000` | PASS | 118.9/120.0/6970/7046.5700 | 118.9/120.0/6970/7046.5700 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261222P06970000` | PASS | 0.03153641907 | 0.03153641907 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPXW261222P06970000` | PASS | 0.3177495093 | 0.3177495093 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 119.4500 |
| S4 | `SPXW261222P06970000` | PASS | 119.3757685 | 119.3757685 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.3176 |
| S5 | `SPXW261222P06970000` | PASS | 119.3997028 | 119.3997028 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.3173 |
| S6 | `SPXW261222P06970000` | PASS | no FAIL | no FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261222P06970000` | WARN | FAIL | WARN | [QUOTE_ARBITRAGE] parity band [23.2000, 25.6000], theory 83.3096 (input S), chain-implied S 6990.16: Reviewer WARN, D FAIL |
| S1 | `SPXW270104P06875000` | PASS | 120.3/121.4/6875/7046.5700 | 120.3/121.4/6875/7046.5700 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270104P06875000` | PASS | 0.06715282512 | 0.06715282512 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2027-01-04 |
| S3 | `SPXW270104P06875000` | PASS | 0.2786570595 | 0.2786570595 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 120.8500 |
| S4 | `SPXW270104P06875000` | PASS | 120.7683918 | 120.7683918 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.2785 |
| S5 | `SPXW270104P06875000` | PASS | 120.9769792 | 120.9769792 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.2785 |
| S6 | `SPXW270104P06875000` | PASS | no FAIL | no FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270104P06875000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] parity band [128.2000, 130.5000], theory 185.6433 (input S), chain-implied S 6993.07: Reviewer FAIL, D FAIL |
| S1 | `SPXW261231C07560000` | PASS | 2.9/3.4/7560/7046.5700 | 2.9/3.4/7560/7046.5700 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261231C07560000` | PASS | 0.05619392679 | 0.05619392679 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-31 |
| S3 | `SPXW261231C07560000` | PASS | 0.1543873614 | 0.1543873614 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 3.1500 |
| S4 | `SPXW261231C07560000` | PASS | 3.059711866 | 3.059711866 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.1536 |
| S5 | `SPXW261231C07560000` | PASS | 3.062782086 | 3.062782086 | [INPUT_FORWARD_MISMATCH] CRR (European, n=200) at B's vol 0.1537 |
| S6 | `SPXW261231C07560000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261231C07560000` | PASS | WARN | WARN | [INPUT_FORWARD_MISMATCH] parity band [-591.4000, -512.1000], theory -500.0534 (input S), chain-implied S 6994.73: Reviewer WARN, D WARN |
| S1 | `SPXW261217P05800000` | PASS | 2.15/2.35/5800/7046.5700 | 2.15/2.35/5800/7046.5700 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217P05800000` | PASS | 0.01783781148 | 0.01783781148 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217P05800000` | PASS | 0.64607702 | 0.64607702 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 2.2500 |
| S4 | `SPXW261217P05800000` | PASS | 2.214274509 | 2.214274509 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.6447 |
| S5 | `SPXW261217P05800000` | PASS | 2.178433775 | 2.178433775 | [INPUT_FORWARD_MISMATCH] CRR (European, n=200) at B's vol 0.6453 |
| S6 | `SPXW261217P05800000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261217P05800000` | INFO | NA | WARN | [INPUT_FORWARD_MISMATCH] parity band [1154.1500, 1227.5500], theory 1249.5171 (input S), chain-implied S 6990.81: Reviewer WARN, D NA |
| H1 | `SPXW261215C06965000` | PASS | RULE_IN_THE_MONEY | call K=6965, S=7046.57 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: call K=6965, S=7046.57 |
| H1 | `SPXW261216P07215000` | PASS | RULE_IN_THE_MONEY | put K=7215, S=7046.57 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: put K=7215, S=7046.57 |
| H1 | `SPY261222C00718000` | PASS | STATUS_ASK | QUOTE_MISSING (bid=nan, ask=9.81) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: QUOTE_MISSING (bid=nan, ask=9.81) |
| H1 | `SPY261221P00605000` | PASS | STATUS_ASK | QUOTE_MISSING (bid=nan, ask=nan) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: QUOTE_MISSING (bid=nan, ask=nan) |
| H1 | `SPY261215C00726000` | PASS | STATUS_EXCLUDE | ZERO_BID (bid=0.0, ask=0.0) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: ZERO_BID (bid=0.0, ask=0.0) |
| H1 | `SPY261231P00763000` | PASS | STATUS_EXCLUDE | ZERO_BID (bid=0.0, ask=0.0) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: ZERO_BID (bid=0.0, ask=0.0) |
| H1 | `SPX261218C06625000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 392.5 vs lower bound 425.5263 (tol 3.5233)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 392.5 vs lower bound 425.5263 (tol 3.5233)) |
| H1 | `SPX270115C06230000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 825.6 vs lower bound 834.2072 (tol 3.5233)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 825.6 vs lower bound 834.2072 (tol 3.5233)) |

## How to read this
- **FAIL**: the Reviewer's own calculation contradicts a number or count the pipeline reported. Do not accept the run at Gate 2 until it is explained.
- **WARN**: a difference that has a known innocent cause (D's outlier isolation, a stale spot). Look at it.
- **INFO**: context only.
- PASS shows the pipeline did what it says with the inputs it was given. It does not show the inputs (spot, rate, dividend) are right, or that a quote is a fair price.

## Limitations
- A sample, not every row. The run-level checks R1-R11 cover all rows.
- Same raw snapshot as the pipeline: the Reviewer cannot detect a wrong Yahoo quote, only a wrong calculation or a broken handoff.
- S6/S7 use raw neighbours without outlier isolation, so they can differ from D for legitimate reasons.
