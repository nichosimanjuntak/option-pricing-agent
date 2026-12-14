# Reviewer - independent review of SPY_SPX_20261214T161558Z (review.py v1.0.0)

- Verdict: **PASS with warnings** (158 PASS, 3 WARN, 0 FAIL, 6 INFO)
- Sample: 24 rows (2 per category and per hold reason), seed 4034629010
- The Reviewer re-reads the raw chain files and uses its own code (Black-Scholes, implied-vol solver, CRR tree, parity forward, hold-reason rules). It imports nothing from the other scripts and changes nothing.

## 1. Run-level checks

| Check | Scope | Result | Detail |
|---|---|---|---|
| R1 | run | PASS | raw contracts 13291, decision table rows 13291, missing 0, extra 0, duplicate ids 0 |
| R2 | run | PASS | approved 5237 + held back 8054 = 13291 vs raw 13291; overlap 0 |
| R3 | run | PASS | B CRR_prices: 5237 ids vs 5237 approved; missing 0, extra 0 |
| R3 | run | PASS | C BS_prices: 5237 ids vs 5237 approved; missing 0, extra 0 |
| R3 | run | PASS | D checks_D: 5237 ids vs 5237 approved; missing 0, extra 0 |
| R4 | run | PASS | B recorded approved_rows.csv sha256 |
| R4 | run | PASS | C recorded approved_rows.csv sha256 |
| R4 | run | PASS | D recorded approved_rows.csv sha256 |
| R4 | run | PASS | E recorded approved_rows.csv sha256 |
| R14 | run | PASS | approved_rows.csv the human approved at Gate 1 (gate1_decision.md) vs the file B, C and D priced |
| R5 | run | PASS | category counts: decision_table.csv vs reconcile_log.json |
| R6 | run | PASS | D FAIL rows 68 vs QUOTE_ARBITRAGE rows 68; D FAIL not QA 0, QA not D FAIL 0 |
| R7 | run | PASS | 5237 priced rows re-derived with E's rules, 0 disagree; 0 rows have no chain parity estimate (E used a C/B fallback) and were not re-derived |
| R8 | run | PASS | held-back rows 8054 (intake 8054), 0 without a hold reason |
| R9 | run | PASS | integrity line in reconcile_summary.md vs reconcile_log.json |
| R9 | run | PASS | summary 'Rows:' line vs decision table |
| R9 | run | PASS | Gate 2 acceptance count in the summary vs table |
| R10 | run:SPY | PASS | SPY continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:SPY | PASS | SPY continuous dividend yield = ln(1 + 7.583/708.64) |
| R10 | run:^SPX | PASS | ^SPX continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:^SPX | PASS | ^SPX continuous dividend yield = ln(1 + 7.583/708.64) |
| R12 | run:SPY | INFO | SPY oldest spot timestamp is 1.3 min before its chain's retrieval time (median 1.3 min over 12 chains; Yahoo quotes carry no timestamp) |
| R13 | run:SPY | PASS | SPY spot used = midpoint of the readings before and after each chain (12 chains) |
| R13 | run:SPY | INFO | SPY spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 12 chains above 0.05% |
| R12 | run:^SPX | WARN | ^SPX oldest spot timestamp is 16.3 min before its chain's retrieval time (median 16.3 min over 23 chains; Yahoo quotes carry no timestamp) |
| R13 | run:^SPX | PASS | ^SPX spot used = midpoint of the readings before and after each chain (23 chains) |
| R13 | run:^SPX | INFO | ^SPX spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 23 chains above 0.05% |

R11 parity-implied spot, Reviewer vs D: 38 of 38 chains within 0.05 percentage points; largest difference 0.0019 pp.

## 2. Sampled rows (recomputed from the raw files)

| Check | Row | Result | Expected (pipeline) | Reviewer | Detail |
|---|---|---|---|---|---|
| S1 | `SPY261221P00693000` | PASS | 3.47/3.56/693/708.5600 | 3.47/3.56/693/708.5600 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261221P00693000` | PASS | 0.01971842411 | 0.01971842411 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-21 |
| S3 | `SPY261221P00693000` | PASS | 0.2403167015 | 0.2403167015 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 3.5150 |
| S4 | `SPY261221P00693000` | PASS | 3.521682853 | 3.521682853 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.2405 |
| S5 | `SPY261221P00693000` | PASS | 3.527486626 | 3.527486626 | [QUOTE_ARBITRAGE] CRR (American, n=200) at B's vol 0.2403 |
| S6 | `SPY261221P00693000` | PASS | no FAIL | no FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S1 | `SPXW261222P06975000` | PASS | 43.2/43.6/6975/7092.1500 | 43.2/43.6/6975/7092.1500 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261222P06975000` | PASS | 0.02245806074 | 0.02245806074 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPXW261222P06975000` | PASS | 0.2184213289 | 0.2184213289 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 43.4000 |
| S4 | `SPXW261222P06975000` | PASS | 44.20659884 | 44.20659884 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.2206 |
| S5 | `SPXW261222P06975000` | PASS | 44.22484017 | 44.22484017 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.2204 |
| S6 | `SPXW261222P06975000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: butterfly 6975/6980/6985 credit 0.1000 / D strike verdict: FAIL |
| S7 | `SPXW261222P06975000` | PASS | PASS | PASS | [QUOTE_ARBITRAGE] parity band [119.8000, 125.0000], theory 121.9912 (input S), chain-implied S 7091.49: Reviewer PASS, D PASS |
| S1 | `SPY270108P00550000` | PASS | 0.42/0.43/550/708.5600 | 0.42/0.43/550/708.5600 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY270108P00550000` | PASS | 0.06903347079 | 0.06903347079 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2027-01-08 |
| S3 | `SPY270108P00550000` | PASS | 0.4535941028 | 0.4535941028 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 0.4250 |
| S4 | `SPY270108P00550000` | PASS | 0.4235630638 | 0.4235630638 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.4534 |
| S5 | `SPY270108P00550000` | PASS | 0.4189389178 | 0.4189389178 | [INPUT_FORWARD_MISMATCH] CRR (American, n=200) at B's vol 0.4539 |
| S6 | `SPY270108P00550000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S1 | `SPY261223P00650000` | PASS | 0.61/0.63/650/708.5600 | 0.61/0.63/650/708.5600 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261223P00650000` | PASS | 0.02519786925 | 0.02519786925 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-23 |
| S3 | `SPY261223P00650000` | PASS | 0.3210828435 | 0.3210828435 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 0.6200 |
| S6 | `SPY261223P00650000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S1 | `SPXW261217C07255000` | PASS | 6.0/6.1/7255/7092.1500 | 6.0/6.1/7255/7092.1500 | [MODELS_DISAGREE_WITH_QUOTE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217C07255000` | PASS | 0.008759453126 | 0.008759453126 | [MODELS_DISAGREE_WITH_QUOTE] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217C07255000` | PASS | 0.1879166424 | 0.1879166424 | [MODELS_DISAGREE_WITH_QUOTE] Black-Scholes IV of mid 6.0500 |
| S4 | `SPXW261217C07255000` | PASS | 5.856040619 | 5.856040619 | [MODELS_DISAGREE_WITH_QUOTE] BS price at C's neighbour vol 0.1863 |
| S5 | `SPXW261217C07255000` | PASS | 5.853000355 | 5.853000355 | [MODELS_DISAGREE_WITH_QUOTE] CRR (European, n=200) at B's vol 0.1863 |
| S6 | `SPXW261217C07255000` | WARN | no FAIL | FAIL | [MODELS_DISAGREE_WITH_QUOTE] raw-neighbour strike checks: butterfly 7250/7255/7260 credit 0.0500 / D strike verdict: no strike FAIL (D isolates outlier quotes first; look at this row) |
| S7 | `SPXW261217C07255000` | PASS | PASS | PASS | [MODELS_DISAGREE_WITH_QUOTE] parity band [-168.1000, -153.2000], theory -160.8587 (input S), chain-implied S 7091.34: Reviewer PASS, D PASS |
| S1 | `SPXW261218P07025000` | PASS | 42.6/42.9/7025/7092.1500 | 42.6/42.9/7025/7092.1500 | [MODELS_DISAGREE_WITH_QUOTE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261218P07025000` | PASS | 0.01149917019 | 0.01149917019 | [MODELS_DISAGREE_WITH_QUOTE] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPXW261218P07025000` | PASS | 0.2395157455 | 0.2395157455 | [MODELS_DISAGREE_WITH_QUOTE] Black-Scholes IV of mid 42.7500 |
| S4 | `SPXW261218P07025000` | PASS | 43.12329243 | 43.12329243 | [MODELS_DISAGREE_WITH_QUOTE] BS price at C's neighbour vol 0.2408 |
| S5 | `SPXW261218P07025000` | PASS | 43.16660694 | 43.16660694 | [MODELS_DISAGREE_WITH_QUOTE] CRR (European, n=200) at B's vol 0.2407 |
| S6 | `SPXW261218P07025000` | PASS | no FAIL | no FAIL | [MODELS_DISAGREE_WITH_QUOTE] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261218P07025000` | INFO | NA | PASS | [MODELS_DISAGREE_WITH_QUOTE] parity band [69.4000, 70.0000], theory 69.6535 (input S), chain-implied S 7092.38: Reviewer PASS, D NA |
| S1 | `SPXW261217C07260000` | PASS | 5.3/5.4/7260/7092.1500 | 5.3/5.4/7260/7092.1500 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217C07260000` | PASS | 0.008759453126 | 0.008759453126 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217C07260000` | PASS | 0.1859565834 | 0.1859565834 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 5.3500 |
| S4 | `SPXW261217C07260000` | PASS | 5.425504766 | 5.425504766 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.1866 |
| S5 | `SPXW261217C07260000` | PASS | 5.450247285 | 5.450247285 | [ONE_MODEL_FLAG] CRR (European, n=200) at B's vol 0.1868 |
| S6 | `SPXW261217C07260000` | WARN | no FAIL | FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: butterfly 7250/7255/7260 credit 0.0500 / D strike verdict: no strike FAIL (D isolates outlier quotes first; look at this row) |
| S7 | `SPXW261217C07260000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] parity band [-173.3000, -158.3000], theory -165.8569 (input S), chain-implied S 7091.34: Reviewer PASS, D PASS |
| S1 | `SPXW261217P07090000` | PASS | 58.0/58.4/7090/7092.1500 | 58.0/58.4/7090/7092.1500 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217P07090000` | PASS | 0.008759453126 | 0.008759453126 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217P07090000` | PASS | 0.2274976665 | 0.2274976665 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 58.2000 |
| S4 | `SPXW261217P07090000` | PASS | 56.92584998 | 56.92584998 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.2227 |
| S6 | `SPXW261217P07090000` | PASS | no FAIL | no FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261217P07090000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] parity band [2.1000, 2.8000], theory 4.0810 (input S), chain-implied S 7091.34: Reviewer PASS, D PASS |
| S1 | `SPXW270113P05900000` | PASS | 9.8/10.1/5900/7092.1500 | 9.8/10.1/5900/7092.1500 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270113P05900000` | PASS | 0.0827319667 | 0.0827319667 | [UNTESTED] years to 16:00 NY fixing on 2027-01-13 |
| S3 | `SPXW270113P05900000` | PASS | 0.363179553 | 0.363179553 | [UNTESTED] Black-Scholes IV of mid 9.9500 |
| S4 | `SPXW270113P05900000` | PASS | 10.02247157 | 10.02247157 | [UNTESTED] BS price at C's neighbour vol 0.3637 |
| S5 | `SPXW270113P05900000` | PASS | 10.10328226 | 10.10328226 | [UNTESTED] CRR (European, n=200) at B's vol 0.3642 |
| S6 | `SPXW270113P05900000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270113P05900000` | INFO | NA | NA | [UNTESTED] no two-sided raw parity partner; D parity NA |
| S1 | `SPXW270107P04400000` | PASS | 0.7/0.85/4400/7092.1500 | 0.7/0.85/4400/7092.1500 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270107P04400000` | PASS | 0.06629362587 | 0.06629362587 | [UNTESTED] years to 16:00 NY fixing on 2027-01-07 |
| S3 | `SPXW270107P04400000` | PASS | 0.6693868783 | 0.6693868783 | [UNTESTED] Black-Scholes IV of mid 0.7750 |
| S4 | `SPXW270107P04400000` | PASS | 0.7623479641 | 0.7623479641 | [UNTESTED] BS price at C's neighbour vol 0.6683 |
| S5 | `SPXW270107P04400000` | PASS | 0.7701257521 | 0.7701257521 | [UNTESTED] CRR (European, n=200) at B's vol 0.6703 |
| S6 | `SPXW270107P04400000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270107P04400000` | INFO | NA | NA | [UNTESTED] no two-sided raw parity partner; D parity NA |
| S1 | `SPXW261223C07120000` | PASS | 76.6/77.0/7120/7092.1500 | 76.6/77.0/7120/7092.1500 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261223C07120000` | PASS | 0.02519778159 | 0.02519778159 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-23 |
| S3 | `SPXW261223C07120000` | PASS | 0.1945381237 | 0.1945381237 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 76.8000 |
| S4 | `SPXW261223C07120000` | PASS | 76.75211446 | 76.75211446 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.1944 |
| S5 | `SPXW261223C07120000` | PASS | 76.72354175 | 76.72354175 | [CONSISTENT_D_WARN] CRR (European, n=200) at B's vol 0.1944 |
| S6 | `SPXW261223C07120000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261223C07120000` | PASS | PASS | PASS | [CONSISTENT_D_WARN] parity band [-23.6000, -22.6000], theory -22.2662 (input S), chain-implied S 7091.60: Reviewer PASS, D PASS |
| S1 | `SPXW261218C07300000` | PASS | 5.1/5.2/7300/7092.1500 | 5.1/5.2/7300/7092.1500 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261218C07300000` | PASS | 0.01149917019 | 0.01149917019 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPXW261218C07300000` | PASS | 0.1880618166 | 0.1880618166 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 5.1500 |
| S4 | `SPXW261218C07300000` | PASS | 5.284081894 | 5.284081894 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.1892 |
| S5 | `SPXW261218C07300000` | PASS | 5.246743708 | 5.246743708 | [CONSISTENT_D_WARN] CRR (European, n=200) at B's vol 0.1892 |
| S6 | `SPXW261218C07300000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261218C07300000` | PASS | PASS | PASS | [CONSISTENT_D_WARN] parity band [-209.1000, -202.9000], theory -205.2145 (input S), chain-implied S 7092.38: Reviewer PASS, D PASS |
| S1 | `SPXW270108C07520000` | PASS | 7.5/7.9/7520/7092.1500 | 7.5/7.9/7520/7092.1500 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270108C07520000` | PASS | 0.06903334755 | 0.06903334755 | [CONSISTENT] years to 16:00 NY fixing on 2027-01-08 |
| S3 | `SPXW270108C07520000` | PASS | 0.1418134698 | 0.1418134698 | [CONSISTENT] Black-Scholes IV of mid 7.7000 |
| S4 | `SPXW270108C07520000` | PASS | 7.749854912 | 7.749854912 | [CONSISTENT] BS price at C's neighbour vol 0.1420 |
| S5 | `SPXW270108C07520000` | PASS | 7.715215444 | 7.715215444 | [CONSISTENT] CRR (European, n=200) at B's vol 0.1421 |
| S6 | `SPXW270108C07520000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270108C07520000` | PASS | PASS | PASS | [CONSISTENT] parity band [-414.1000, -402.2000], theory -411.4187 (input S), chain-implied S 7094.55: Reviewer PASS, D PASS |
| S1 | `SPXW270105C07230000` | PASS | 63.7/64.2/7230/7092.1500 | 63.7/64.2/7230/7092.1500 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270105C07230000` | PASS | 0.06081418188 | 0.06081418188 | [CONSISTENT] years to 16:00 NY fixing on 2027-01-05 |
| S3 | `SPXW270105C07230000` | PASS | 0.1643001281 | 0.1643001281 | [CONSISTENT] Black-Scholes IV of mid 63.9500 |
| S4 | `SPXW270105C07230000` | PASS | 64.21426537 | 64.21426537 | [CONSISTENT] BS price at C's neighbour vol 0.1647 |
| S5 | `SPXW270105C07230000` | PASS | 64.25233857 | 64.25233857 | [CONSISTENT] CRR (European, n=200) at B's vol 0.1646 |
| S6 | `SPXW270105C07230000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270105C07230000` | PASS | PASS | PASS | [CONSISTENT] parity band [-124.1000, -123.0000], theory -124.1072 (input S), chain-implied S 7093.82: Reviewer PASS, D PASS |
| H1 | `SPXW261221C06920000` | PASS | RULE_IN_THE_MONEY | call K=6920, S=7092.15 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: call K=6920, S=7092.15 |
| H1 | `SPY261216P00712000` | PASS | RULE_IN_THE_MONEY | put K=712, S=708.56 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: put K=712, S=708.56 |
| H1 | `SPY261214P00795000` | PASS | RULE_NEAR_EXPIRY(<2d) | 0.20 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 0.20 days to expiry |
| H1 | `SPXW261215P07560000` | PASS | RULE_NEAR_EXPIRY(<2d) | 1.20 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 1.20 days to expiry |
| H1 | `SPXO261216P06500000` | PASS | STATUS_ASK | UNKNOWN_ROOT (root SPXO); WIDE_SPREAD (rel spread 1.200 vs limit 0.5) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: UNKNOWN_ROOT (root SPXO); WIDE_SPREAD (rel spread 1.200 vs limit 0.5) |
| H1 | `SPXO261216C07220000` | PASS | STATUS_ASK | UNKNOWN_ROOT (root SPXO) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: UNKNOWN_ROOT (root SPXO) |
| H1 | `SPY261215C00760000` | PASS | STATUS_EXCLUDE | ZERO_BID (bid=0.0, ask=0.01) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: ZERO_BID (bid=0.0, ask=0.01) |
| H1 | `SPXW270108P03200000` | PASS | STATUS_EXCLUDE | WIDE_SPREAD (rel spread 0.667 vs limit 0.5) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: WIDE_SPREAD (rel spread 0.667 vs limit 0.5) |
| H1 | `SPX261218C04225000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 2482.1 vs lower bound 2868.2349 (tol 3.5461)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 2482.1 vs lower bound 2868.2349 (tol 3.5461)) |
| H1 | `SPXW261231C06470000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 620.9 vs lower bound 631.3076 (tol 3.5461)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 620.9 vs lower bound 631.3076 (tol 3.5461)) |

## How to read this
- **FAIL**: the Reviewer's own calculation contradicts a number or count the pipeline reported. Do not accept the run at Gate 2 until it is explained.
- **WARN**: a difference that has a known innocent cause (D's outlier isolation, a stale spot). Look at it.
- **INFO**: context only.
- PASS shows the pipeline did what it says with the inputs it was given. It does not show the inputs (spot, rate, dividend) are right, or that a quote is a fair price.

## Limitations
- A sample, not every row. The run-level checks R1-R11 cover all rows.
- Same raw snapshot as the pipeline: the Reviewer cannot detect a wrong Yahoo quote, only a wrong calculation or a broken handoff.
- S6/S7 use raw neighbours without outlier isolation, so they can differ from D for legitimate reasons.
