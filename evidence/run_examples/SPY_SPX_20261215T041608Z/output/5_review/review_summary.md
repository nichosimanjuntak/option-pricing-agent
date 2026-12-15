# Reviewer - independent review of SPY_SPX_20261215T041608Z (review.py v1.1.0)

- Verdict: **PASS with warnings** (181 PASS, 2 WARN, 0 FAIL, 6 INFO)
- Sample: 22 rows (2 per category and per hold reason), seed 3206273537
- The Reviewer re-reads the raw chain files and uses its own code (Black-Scholes, implied-vol solver, CRR tree, parity forward, hold-reason rules). It imports nothing from the other scripts and changes nothing.

## 1. Run-level checks

| Check | Scope | Result | Detail |
|---|---|---|---|
| R1 | run | PASS | raw contracts 12539, decision table rows 12539, missing 0, extra 0, duplicate ids 0 |
| R2 | run | PASS | approved 4513 + held back 8026 = 12539 vs raw 12539; overlap 0 |
| R3 | run | PASS | B CRR_prices: 4513 ids vs 4513 approved; missing 0, extra 0 |
| R3 | run | PASS | C BS_prices: 4513 ids vs 4513 approved; missing 0, extra 0 |
| R3 | run | PASS | D checks_D: 4513 ids vs 4513 approved; missing 0, extra 0 |
| R4 | run | PASS | B recorded approved_rows.csv sha256 |
| R4 | run | PASS | C recorded approved_rows.csv sha256 |
| R4 | run | PASS | D recorded approved_rows.csv sha256 |
| R4 | run | PASS | E recorded approved_rows.csv sha256 |
| R14 | run | PASS | approved_rows.csv the human approved at Gate 1 (gate1_decision.md) vs the file B, C and D priced |
| R5 | run | PASS | category counts: decision_table.csv vs reconcile_log.json |
| R6 | run | PASS | D FAIL rows 4 vs QUOTE_ARBITRAGE rows 4; D FAIL not QA 0, QA not D FAIL 0 |
| R7 | run | PASS | 4513 priced rows re-derived with E's rules, 0 disagree; 0 rows have no chain parity estimate (E used a C/B fallback) and were not re-derived |
| R8 | run | PASS | held-back rows 8026 (intake 8026), 0 without a hold reason |
| R9 | run | PASS | integrity line in reconcile_summary.md vs reconcile_log.json |
| R9 | run | PASS | summary 'Rows:' line vs decision table |
| R9 | run | PASS | Gate 2 acceptance count in the summary vs table |
| R10 | run:SPY | PASS | SPY continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:SPY | PASS | SPY continuous dividend yield = ln(1 + 7.583/697.43) |
| R10 | run:^SPX | PASS | ^SPX continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:^SPX | PASS | ^SPX continuous dividend yield = ln(1 + 7.583/697.43) |
| R17 | chain:SPY|2026-12-15|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-16|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-17|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-18|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-21|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-22|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-23|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-24|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-31|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2027-01-08|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2027-01-15|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-15|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2026-12-16|SPXO | INFO | feasible spot range not comparable (Reviewer group None, D 0.6802973054585082) |
| R17 | chain:^SPX|2026-12-16|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-17|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-18|SPX | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-18|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-21|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-22|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-23|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-24|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-28|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-29|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-30|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-31|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-04|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-05|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-06|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-07|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-08|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-11|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-12|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-13|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-14|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-15|SPX | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-15|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R12 | run:SPY | WARN | SPY oldest spot timestamp is 436.2 min before its chain's retrieval time (median 436.2 min over 11 chains; Yahoo quotes carry no timestamp) |
| R13 | run:SPY | PASS | SPY spot used = midpoint of the readings before and after each chain (11 chains) |
| R13 | run:SPY | INFO | SPY spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 11 chains above 0.05% |
| R12 | run:^SPX | WARN | ^SPX oldest spot timestamp is 436.3 min before its chain's retrieval time (median 436.2 min over 22 chains; Yahoo quotes carry no timestamp) |
| R13 | run:^SPX | PASS | ^SPX spot used = midpoint of the readings before and after each chain (22 chains) |
| R13 | run:^SPX | INFO | ^SPX spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 22 chains above 0.05% |
| R15 | run | PASS | 17 copied columns x 4513 priced rows compared with A/B/C/D outputs: 0 differences |
| R16 | run | PASS | required numerical results present and valid in B, C, D and the decision table: 0 problems |

R11 parity-implied spot, Reviewer vs D: 35 of 35 chains within 0.05 percentage points; largest difference 0.0057 pp.

## 2. Sampled rows (recomputed from the raw files)

| Check | Row | Result | Expected (pipeline) | Reviewer | Detail |
|---|---|---|---|---|---|
| S1 | `SPXW261231P05720000` | PASS | 3.3/3.6/5720/6984.5800 | 3.3/3.6/5720/6984.5800 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261231P05720000` | PASS | 0.04574536648 | 0.04574536648 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-31 |
| S3 | `SPXW261231P05720000` | PASS | 0.439813003 | 0.439813003 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 3.4500 |
| S4 | `SPXW261231P05720000` | PASS | 3.433160967 | 3.433160967 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.4395 |
| S5 | `SPXW261231P05720000` | PASS | 3.430271569 | 3.430271569 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.4407 |
| S6 | `SPXW261231P05720000` | PASS | no FAIL | no FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261231P05720000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] European parity: bid/ask allow spot [7106.20, 7121.51], Gate-1 spot 6984.58: Reviewer FAIL, D FAIL |
| S1 | `SPXW261231P05730000` | PASS | 3.4/3.7/5730/6984.5800 | 3.4/3.7/5730/6984.5800 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261231P05730000` | PASS | 0.04574536648 | 0.04574536648 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-31 |
| S3 | `SPXW261231P05730000` | PASS | 0.4382847504 | 0.4382847504 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 3.5500 |
| S4 | `SPXW261231P05730000` | PASS | 3.499244766 | 3.499244766 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.4374 |
| S5 | `SPXW261231P05730000` | PASS | 3.499873492 | 3.499873492 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.4384 |
| S6 | `SPXW261231P05730000` | PASS | no FAIL | no FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261231P05730000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] European parity: bid/ask allow spot [7106.48, 7121.79], Gate-1 spot 6984.58: Reviewer FAIL, D FAIL |
| S1 | `SPXW261218P06700000` | PASS | 8.0/8.3/6700/6984.5800 | 8.0/8.3/6700/6984.5800 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261218P06700000` | PASS | 0.01012897379 | 0.01012897379 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPXW261218P06700000` | PASS | 0.3035711528 | 0.3035711528 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 8.1500 |
| S4 | `SPXW261218P06700000` | PASS | 8.198632503 | 8.198632503 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.3040 |
| S5 | `SPXW261218P06700000` | PASS | 8.213020399 | 8.213020399 | [INPUT_FORWARD_MISMATCH] CRR (European, n=200) at B's vol 0.3040 |
| S6 | `SPXW261218P06700000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261218P06700000` | PASS | WARN | WARN | [INPUT_FORWARD_MISMATCH] European parity: bid/ask allow spot [7026.14, 7043.74], Gate-1 spot 6984.58: Reviewer WARN, D WARN |
| S1 | `SPX270115P06595000` | PASS | 51.8/53.3/6595/6984.5800 | 51.8/53.3/6595/6984.5800 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPX270115P06595000` | PASS | 0.08609919699 | 0.08609919699 | [INPUT_FORWARD_MISMATCH] years to 09:30 NY fixing on 2027-01-15 |
| S3 | `SPX270115P06595000` | PASS | 0.2407076732 | 0.2407076732 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 52.5500 |
| S4 | `SPX270115P06595000` | PASS | 52.59545319 | 52.59545319 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.2408 |
| S5 | `SPX270115P06595000` | PASS | 52.60211564 | 52.60211564 | [INPUT_FORWARD_MISMATCH] CRR (European, n=200) at B's vol 0.2407 |
| S6 | `SPX270115P06595000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPX270115P06595000` | INFO | NA | NA | [INPUT_FORWARD_MISMATCH] no two-sided raw parity partner; D parity NA |
| S1 | `SPY270115P00695000` | PASS | 15.07/15.23/695/697.4300 | 15.07/15.23/695/697.4300 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY270115P00695000` | PASS | 0.08684134292 | 0.08684134292 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2027-01-15 |
| S3 | `SPY270115P00695000` | PASS | 0.2107796705 | 0.2107796705 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 15.1500 |
| S4 | `SPY270115P00695000` | PASS | 15.32104574 | 15.32104574 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.2129 |
| S6 | `SPY270115P00695000` | PASS | no FAIL | no FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY270115P00695000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] American bounds parity: bid/ask allow spot [696.89, 700.55], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| S1 | `SPY270115C00700000` | PASS | 16.66/16.84/700/697.4300 | 16.66/16.84/700/697.4300 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY270115C00700000` | PASS | 0.08684134292 | 0.08684134292 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2027-01-15 |
| S3 | `SPY270115C00700000` | PASS | 0.2086021928 | 0.2086021928 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 16.7500 |
| S4 | `SPY270115C00700000` | PASS | 16.54783373 | 16.54783373 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.2061 |
| S6 | `SPY270115C00700000` | PASS | no FAIL | no FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY270115C00700000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] American bounds parity: bid/ask allow spot [696.91, 700.49], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| S1 | `SPY261223P00695000` | PASS | 8.79/8.98/695/697.4300 | 8.79/8.98/695/697.4300 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261223P00695000` | PASS | 0.02382766357 | 0.02382766357 | [UNTESTED] years to 16:00 NY fixing on 2026-12-23 |
| S3 | `SPY261223P00695000` | PASS | 0.2401420029 | 0.2401420029 | [UNTESTED] Black-Scholes IV of mid 8.8850 |
| S4 | `SPY261223P00695000` | PASS | 8.797819598 | 8.797819598 | [UNTESTED] BS price at C's neighbour vol 0.2381 |
| S6 | `SPY261223P00695000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261223P00695000` | PASS | PASS | PASS | [UNTESTED] American bounds parity: bid/ask allow spot [696.34, 698.91], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| S1 | `SPY261222P00550000` | PASS | 0.1/0.11/550/697.4300 | 0.1/0.11/550/697.4300 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261222P00550000` | PASS | 0.02108794303 | 0.02108794303 | [UNTESTED] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPY261222P00550000` | PASS | 0.647298443 | 0.647298443 | [UNTESTED] Black-Scholes IV of mid 0.1050 |
| S6 | `SPY261222P00550000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261222P00550000` | INFO | NA | NA | [UNTESTED] no two-sided raw parity partner; D parity NA |
| S1 | `SPY261218P00575000` | PASS | 0.07/0.08/575/697.4300 | 0.07/0.08/575/697.4300 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261218P00575000` | PASS | 0.01012904865 | 0.01012904865 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPY261218P00575000` | PASS | 0.7457443497 | 0.7457443497 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 0.0750 |
| S4 | `SPY261218P00575000` | PASS | 0.07417612816 | 0.07417612816 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.7448 |
| S5 | `SPY261218P00575000` | PASS | 0.07365409283 | 0.07365409283 | [CONSISTENT_D_WARN] CRR (American, n=200) at B's vol 0.7463 |
| S6 | `SPY261218P00575000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261218P00575000` | PASS | WARN | WARN | [CONSISTENT_D_WARN] American bounds parity: bid/ask allow spot [697.81, 700.83], Gate-1 spot 697.43: Reviewer WARN, D WARN |
| S1 | `SPY261231C00710000` | PASS | 6.88/7.02/710/697.4300 | 6.88/7.02/710/697.4300 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261231C00710000` | PASS | 0.04574546209 | 0.04574546209 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-31 |
| S3 | `SPY261231C00710000` | PASS | 0.197497632 | 0.197497632 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 6.9500 |
| S4 | `SPY261231C00710000` | PASS | 6.862525242 | 6.862525242 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.1959 |
| S5 | `SPY261231C00710000` | PASS | 6.84324774 | 6.84324774 | [CONSISTENT_D_WARN] CRR (American, n=200) at B's vol 0.1958 |
| S6 | `SPY261231C00710000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261231C00710000` | PASS | PASS | PASS | [CONSISTENT_D_WARN] American bounds parity: bid/ask allow spot [695.14, 700.73], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| S1 | `SPY261224P00640000` | PASS | 0.88/0.91/640/697.4300 | 0.88/0.91/640/697.4300 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261224P00640000` | PASS | 0.02656738494 | 0.02656738494 | [CONSISTENT] years to 16:00 NY fixing on 2026-12-24 |
| S3 | `SPY261224P00640000` | PASS | 0.3370520042 | 0.3370520042 | [CONSISTENT] Black-Scholes IV of mid 0.8950 |
| S4 | `SPY261224P00640000` | PASS | 0.9013370406 | 0.9013370406 | [CONSISTENT] BS price at C's neighbour vol 0.3376 |
| S5 | `SPY261224P00640000` | PASS | 0.8931277089 | 0.8931277089 | [CONSISTENT] CRR (American, n=200) at B's vol 0.3374 |
| S6 | `SPY261224P00640000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261224P00640000` | PASS | PASS | PASS | [CONSISTENT] American bounds parity: bid/ask allow spot [696.39, 701.11], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| S1 | `SPY261221C00710000` | PASS | 3.19/3.29/710/697.4300 | 3.19/3.29/710/697.4300 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261221C00710000` | PASS | 0.01834822164 | 0.01834822164 | [CONSISTENT] years to 16:00 NY fixing on 2026-12-21 |
| S3 | `SPY261221C00710000` | PASS | 0.2071200114 | 0.2071200114 | [CONSISTENT] Black-Scholes IV of mid 3.2400 |
| S4 | `SPY261221C00710000` | PASS | 3.239803932 | 3.239803932 | [CONSISTENT] BS price at C's neighbour vol 0.2071 |
| S5 | `SPY261221C00710000` | PASS | 3.250088628 | 3.250088628 | [CONSISTENT] CRR (American, n=200) at B's vol 0.2072 |
| S6 | `SPY261221C00710000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261221C00710000` | PASS | PASS | PASS | [CONSISTENT] American bounds parity: bid/ask allow spot [695.79, 699.09], Gate-1 spot 697.43: Reviewer PASS, D PASS |
| H1 | `SPY270108P00744000` | PASS | RULE_IN_THE_MONEY | put K=744, S=697.43 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: put K=744, S=697.43 |
| H1 | `SPX270115C00400000` | PASS | RULE_IN_THE_MONEY | call K=400, S=6984.58 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: call K=400, S=6984.58 |
| H1 | `SPY261216P00705000` | PASS | RULE_NEAR_EXPIRY(<2d) | 1.70 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 1.70 days to expiry |
| H1 | `SPXW261215P08200000` | PASS | RULE_NEAR_EXPIRY(<2d) | 0.70 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 0.70 days to expiry |
| H1 | `SPXO261216C07115000` | PASS | STATUS_ASK | UNKNOWN_ROOT (root SPXO) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: UNKNOWN_ROOT (root SPXO) |
| H1 | `SPXO261216P06715000` | PASS | STATUS_ASK | UNKNOWN_ROOT (root SPXO); WIDE_SPREAD (rel spread 0.625 vs limit 0.5) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: UNKNOWN_ROOT (root SPXO); WIDE_SPREAD (rel spread 0.625 vs limit 0.5) |
| H1 | `SPXW261228C07700000` | PASS | STATUS_EXCLUDE | WIDE_SPREAD (rel spread 1.111 vs limit 0.5) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: WIDE_SPREAD (rel spread 1.111 vs limit 0.5) |
| H1 | `SPY261218P00310000` | PASS | STATUS_EXCLUDE | ZERO_BID (bid=0.0, ask=0.01) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: ZERO_BID (bid=0.0, ask=0.01) |
| H1 | `SPX261218P07190000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 164.9 vs lower bound 203.3120 (tol 3.4923)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 164.9 vs lower bound 203.3120 (tol 3.4923)) |
| H1 | `SPXW261222P07205000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 204.2 vs lower bound 215.6726 (tol 3.4923)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 204.2 vs lower bound 215.6726 (tol 3.4923)) |

## How to read this
- **FAIL**: the Reviewer's own calculation contradicts a number or count the pipeline reported. Do not accept the run at Gate 2 until it is explained.
- **WARN**: a difference that has a known innocent cause (D's outlier isolation, a stale spot). Look at it.
- **INFO**: context only.
- PASS shows the pipeline did what it says with the inputs it was given: counts conserved, every copied value equal to its source, required results present and valid, and the sampled rows recomputed with independent code. It does not show that the inputs (spot, rate, dividend) are right, that a quote is tradable, or that a model price is a fair value.

## Limitations
- Recalculation (S3-S7) uses a sample; the run-level checks R1-R17 cover all rows.
- Same raw snapshot as the pipeline: the Reviewer cannot detect a wrong Yahoo quote, only a wrong calculation or a broken handoff.
- S6/S7 use raw neighbours without outlier isolation, so they can differ from D for legitimate reasons.
