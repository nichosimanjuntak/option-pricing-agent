# Reviewer - independent review of SPY_SPX_20261214T171237Z (review.py v1.1.0)

- Verdict: **PASS with warnings** (185 PASS, 3 WARN, 0 FAIL, 22 INFO)
- Sample: 24 rows (2 per category and per hold reason), seed 556577009
- The Reviewer re-reads the raw chain files and uses its own code (Black-Scholes, implied-vol solver, CRR tree, parity forward, hold-reason rules). It imports nothing from the other scripts and changes nothing.

## 1. Run-level checks

| Check | Scope | Result | Detail |
|---|---|---|---|
| R1 | run | PASS | raw contracts 13291, decision table rows 13291, missing 0, extra 0, duplicate ids 0 |
| R2 | run | PASS | approved 4902 + held back 8389 = 13291 vs raw 13291; overlap 0 |
| R3 | run | PASS | B CRR_prices: 4902 ids vs 4902 approved; missing 0, extra 0 |
| R3 | run | PASS | C BS_prices: 4902 ids vs 4902 approved; missing 0, extra 0 |
| R3 | run | PASS | D checks_D: 4902 ids vs 4902 approved; missing 0, extra 0 |
| R4 | run | PASS | B recorded approved_rows.csv sha256 |
| R4 | run | PASS | C recorded approved_rows.csv sha256 |
| R4 | run | PASS | D recorded approved_rows.csv sha256 |
| R4 | run | PASS | E recorded approved_rows.csv sha256 |
| R14 | run | PASS | approved_rows.csv the human approved at Gate 1 (gate1_decision.md) vs the file B, C and D priced |
| R5 | run | PASS | category counts: decision_table.csv vs reconcile_log.json |
| R6 | run | PASS | D FAIL rows 67 vs QUOTE_ARBITRAGE rows 67; D FAIL not QA 0, QA not D FAIL 0 |
| R7 | run | PASS | 4232 priced rows re-derived with E's rules, 0 disagree; 670 rows have no chain parity estimate (E used a C/B fallback) and were not re-derived |
| R8 | run | PASS | held-back rows 8389 (intake 8389), 0 without a hold reason |
| R9 | run | PASS | integrity line in reconcile_summary.md vs reconcile_log.json |
| R9 | run | PASS | summary 'Rows:' line vs decision table |
| R9 | run | PASS | Gate 2 acceptance count in the summary vs table |
| R10 | run:SPY | PASS | SPY continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:SPY | PASS | SPY continuous dividend yield = ln(1 + 7.583/702.90) |
| R10 | run:^SPX | PASS | ^SPX continuous rate = ln(1 + ^IRX 4.2630%/100) |
| R10 | run:^SPX | PASS | ^SPX continuous dividend yield = ln(1 + 7.583/702.90) |
| R17 | chain:SPY|2026-12-14|SPY | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:SPY|2026-12-15|SPY | INFO | feasible spot range not comparable (Reviewer group (np.float64(703.2182303670187), np.float64(703.2339377649258), np.int64(29)), D nan) |
| R17 | chain:SPY|2026-12-16|SPY | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:SPY|2026-12-17|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-18|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-21|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-22|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-23|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-24|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2026-12-31|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2027-01-08|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:SPY|2027-01-15|SPY | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-14|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2026-12-15|SPXW | INFO | feasible spot range not comparable (Reviewer group (np.float64(7041.002126456388), np.float64(7041.010734120289), np.int64(62)), D nan) |
| R17 | chain:^SPX|2026-12-16|SPXO | INFO | feasible spot range not comparable (Reviewer group None, D 0.0) |
| R17 | chain:^SPX|2026-12-16|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-17|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-18|SPX | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-18|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-21|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-22|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-23|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-24|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-28|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2026-12-29|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-30|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2026-12-31|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D 0.05017468913485519) |
| R17 | chain:^SPX|2027-01-04|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2027-01-05|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-06|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-07|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D 0.01243116209040788) |
| R17 | chain:^SPX|2027-01-08|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2027-01-11|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-12|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-13|SPXW | INFO | feasible spot range not comparable (Reviewer group None, D nan) |
| R17 | chain:^SPX|2027-01-14|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-15|SPX | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R17 | chain:^SPX|2027-01-15|SPXW | PASS | Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above 0.1%) |
| R12 | run:SPY | INFO | SPY oldest spot timestamp is 1.3 min before its chain's retrieval time (median 1.3 min over 12 chains; Yahoo quotes carry no timestamp) |
| R13 | run:SPY | PASS | SPY spot used = midpoint of the readings before and after each chain (12 chains) |
| R13 | run:SPY | INFO | SPY spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 12 chains above 0.05% |
| R12 | run:^SPX | WARN | ^SPX oldest spot timestamp is 16.3 min before its chain's retrieval time (median 16.3 min over 23 chains; Yahoo quotes carry no timestamp) |
| R13 | run:^SPX | PASS | ^SPX spot used = midpoint of the readings before and after each chain (23 chains) |
| R13 | run:^SPX | INFO | ^SPX spot move while a chain downloaded: median /move/ 0.0000%, max 0.0000%; 0 of 23 chains above 0.05% |
| R15 | run | PASS | 17 copied columns x 4902 priced rows compared with A/B/C/D outputs: 0 differences |
| R16 | run | PASS | required numerical results present and valid in B, C, D and the decision table: 0 problems |

R11 parity-implied spot, Reviewer vs D: 37 of 37 chains within 0.05 percentage points; largest difference 0.0070 pp.

## 2. Sampled rows (recomputed from the raw files)

| Check | Row | Result | Expected (pipeline) | Reviewer | Detail |
|---|---|---|---|---|---|
| S1 | `SPXW261218P06900000` | PASS | 30.5/30.9/6900/7039.9300 | 30.5/30.9/6900/7039.9300 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261218P06900000` | PASS | 0.01139140522 | 0.01139140522 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPXW261218P06900000` | PASS | 0.2805028392 | 0.2805028392 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 30.7000 |
| S4 | `SPXW261218P06900000` | PASS | 29.99435675 | 29.99435675 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.2775 |
| S5 | `SPXW261218P06900000` | PASS | 30.03819727 | 30.03819727 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.2776 |
| S6 | `SPXW261218P06900000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: butterfly 6895/6900/6915 credit 0.2500 / D strike verdict: FAIL |
| S7 | `SPXW261218P06900000` | INFO | NA | NA | [QUOTE_ARBITRAGE] no two-sided raw parity partner; D parity NA |
| S1 | `SPXW261217P06935000` | PASS | 30.3/30.7/6935/7039.9300 | 30.3/30.7/6935/7039.9300 | [QUOTE_ARBITRAGE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217P06935000` | PASS | 0.008651688478 | 0.008651688478 | [QUOTE_ARBITRAGE] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217P06935000` | PASS | 0.2761202683 | 0.2761202683 | [QUOTE_ARBITRAGE] Black-Scholes IV of mid 30.5000 |
| S4 | `SPXW261217P06935000` | PASS | 29.82770102 | 29.82770102 | [QUOTE_ARBITRAGE] BS price at C's neighbour vol 0.2730 |
| S5 | `SPXW261217P06935000` | PASS | 29.8393866 | 29.8393866 | [QUOTE_ARBITRAGE] CRR (European, n=200) at B's vol 0.2731 |
| S6 | `SPXW261217P06935000` | PASS | FAIL | FAIL | [QUOTE_ARBITRAGE] raw-neighbour strike checks: butterfly 6930/6935/6940 credit 0.2500 / D strike verdict: FAIL |
| S7 | `SPXW261217P06935000` | INFO | NA | NA | [QUOTE_ARBITRAGE] no two-sided raw parity partner; D parity NA |
| S1 | `SPY261218P00645000` | PASS | 0.3/0.32/645/702.8500 | 0.3/0.32/645/702.8500 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261218P00645000` | PASS | 0.01139147689 | 0.01139147689 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-18 |
| S3 | `SPY261218P00645000` | PASS | 0.4192734032 | 0.4192734032 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 0.3100 |
| S4 | `SPY261218P00645000` | PASS | 0.295383255 | 0.295383255 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.4160 |
| S5 | `SPY261218P00645000` | PASS | 0.2977832556 | 0.2977832556 | [INPUT_FORWARD_MISMATCH] CRR (American, n=200) at B's vol 0.4167 |
| S6 | `SPY261218P00645000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261218P00645000` | PASS | PASS | PASS | [INPUT_FORWARD_MISMATCH] American bounds parity: bid/ask allow spot [701.76, 704.36], Gate-1 spot 702.85: Reviewer PASS, D PASS |
| S1 | `SPY261221P00665000` | PASS | 1.08/1.12/665/702.8500 | 1.08/1.12/665/702.8500 | [INPUT_FORWARD_MISMATCH] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261221P00665000` | PASS | 0.01961065052 | 0.01961065052 | [INPUT_FORWARD_MISMATCH] years to 16:00 NY fixing on 2026-12-21 |
| S3 | `SPY261221P00665000` | PASS | 0.2921820002 | 0.2921820002 | [INPUT_FORWARD_MISMATCH] Black-Scholes IV of mid 1.1000 |
| S4 | `SPY261221P00665000` | PASS | 1.114630008 | 1.114630008 | [INPUT_FORWARD_MISMATCH] BS price at C's neighbour vol 0.2932 |
| S5 | `SPY261221P00665000` | PASS | 1.114707241 | 1.114707241 | [INPUT_FORWARD_MISMATCH] CRR (American, n=200) at B's vol 0.2929 |
| S6 | `SPY261221P00665000` | PASS | no FAIL | no FAIL | [INPUT_FORWARD_MISMATCH] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261221P00665000` | PASS | PASS | PASS | [INPUT_FORWARD_MISMATCH] American bounds parity: bid/ask allow spot [701.08, 704.36], Gate-1 spot 702.85: Reviewer PASS, D PASS |
| S1 | `SPXW261217P06975000` | PASS | 39.7/40.0/6975/7039.9300 | 39.7/40.0/6975/7039.9300 | [MODELS_DISAGREE_WITH_QUOTE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261217P06975000` | PASS | 0.008651688478 | 0.008651688478 | [MODELS_DISAGREE_WITH_QUOTE] years to 16:00 NY fixing on 2026-12-17 |
| S3 | `SPXW261217P06975000` | PASS | 0.2619600711 | 0.2619600711 | [MODELS_DISAGREE_WITH_QUOTE] Black-Scholes IV of mid 39.8500 |
| S4 | `SPXW261217P06975000` | PASS | 40.29424708 | 40.29424708 | [MODELS_DISAGREE_WITH_QUOTE] BS price at C's neighbour vol 0.2638 |
| S5 | `SPXW261217P06975000` | PASS | 40.32467482 | 40.32467482 | [MODELS_DISAGREE_WITH_QUOTE] CRR (European, n=200) at B's vol 0.2637 |
| S6 | `SPXW261217P06975000` | WARN | no FAIL | FAIL | [MODELS_DISAGREE_WITH_QUOTE] raw-neighbour strike checks: butterfly 6975/6980/6985 credit 0.7000 / D strike verdict: no strike FAIL (D isolates outlier quotes first; look at this row) |
| S7 | `SPXW261217P06975000` | PASS | PASS | PASS | [MODELS_DISAGREE_WITH_QUOTE] European parity: bid/ask allow spot [7040.23, 7040.93], Gate-1 spot 7039.93: Reviewer PASS, D PASS |
| S1 | `SPXW261222P06980000` | PASS | 64.6/65.4/6980/7039.9300 | 64.6/65.4/6980/7039.9300 | [MODELS_DISAGREE_WITH_QUOTE] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261222P06980000` | PASS | 0.02235029548 | 0.02235029548 | [MODELS_DISAGREE_WITH_QUOTE] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPXW261222P06980000` | PASS | 0.2246001199 | 0.2246001199 | [MODELS_DISAGREE_WITH_QUOTE] Black-Scholes IV of mid 65.0000 |
| S4 | `SPXW261222P06980000` | PASS | 66.0313127 | 66.0313127 | [MODELS_DISAGREE_WITH_QUOTE] BS price at C's neighbour vol 0.2272 |
| S5 | `SPXW261222P06980000` | PASS | 66.05031054 | 66.05031054 | [MODELS_DISAGREE_WITH_QUOTE] CRR (European, n=200) at B's vol 0.2271 |
| S6 | `SPXW261222P06980000` | WARN | no FAIL | FAIL | [MODELS_DISAGREE_WITH_QUOTE] raw-neighbour strike checks: butterfly 6970/6975/6980 credit 0.4500; butterfly 6980/6985/6990 credit 0.4000 / D strike verdict: no strike FAIL (D isolates outlier quotes first; look at this row) |
| S7 | `SPXW261222P06980000` | INFO | NA | NA | [MODELS_DISAGREE_WITH_QUOTE] no two-sided raw parity partner; D parity NA |
| S1 | `SPY261224C00726000` | PASS | 1.19/1.21/726/702.8500 | 1.19/1.21/726/702.8500 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261224C00726000` | PASS | 0.0278298185 | 0.0278298185 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2026-12-24 |
| S3 | `SPY261224C00726000` | PASS | 0.1637717593 | 0.1637717593 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 1.2000 |
| S4 | `SPY261224C00726000` | PASS | 1.172281111 | 1.172281111 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.1626 |
| S5 | `SPY261224C00726000` | PASS | 1.179660806 | 1.179660806 | [ONE_MODEL_FLAG] CRR (American, n=200) at B's vol 0.1628 |
| S6 | `SPY261224C00726000` | PASS | no FAIL | no FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261224C00726000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] American bounds parity: bid/ask allow spot [698.96, 703.71], Gate-1 spot 702.85: Reviewer PASS, D PASS |
| S1 | `SPY270115P00700000` | PASS | 15.0/15.18/700/702.8500 | 15.0/15.18/700/702.8500 | [ONE_MODEL_FLAG] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY270115P00700000` | PASS | 0.08810377623 | 0.08810377623 | [ONE_MODEL_FLAG] years to 16:00 NY fixing on 2027-01-15 |
| S3 | `SPY270115P00700000` | PASS | 0.2095767963 | 0.2095767963 | [ONE_MODEL_FLAG] Black-Scholes IV of mid 15.0900 |
| S4 | `SPY270115P00700000` | PASS | 14.55848389 | 14.55848389 | [ONE_MODEL_FLAG] BS price at C's neighbour vol 0.2031 |
| S6 | `SPY270115P00700000` | PASS | no FAIL | no FAIL | [ONE_MODEL_FLAG] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY270115P00700000` | PASS | PASS | PASS | [ONE_MODEL_FLAG] American bounds parity: bid/ask allow spot [700.94, 704.66], Gate-1 spot 702.85: Reviewer PASS, D PASS |
| S1 | `SPY261223C00705000` | PASS | 7.83/8.17/705/702.8500 | 7.83/8.17/705/702.8500 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261223C00705000` | PASS | 0.02509009571 | 0.02509009571 | [UNTESTED] years to 16:00 NY fixing on 2026-12-23 |
| S3 | `SPY261223C00705000` | PASS | 0.1974601999 | 0.1974601999 | [UNTESTED] Black-Scholes IV of mid 8.0000 |
| S4 | `SPY261223C00705000` | PASS | 8.379136976 | 8.379136976 | [UNTESTED] BS price at C's neighbour vol 0.2060 |
| S6 | `SPY261223C00705000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261223C00705000` | PASS | PASS | PASS | [UNTESTED] American bounds parity: bid/ask allow spot [700.95, 702.57], Gate-1 spot 702.85: Reviewer PASS, D PASS |
| S1 | `SPXW270114P06300000` | PASS | 27.0/27.9/6300/7039.9300 | 27.0/27.9/6300/7039.9300 | [UNTESTED] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270114P06300000` | PASS | 0.08536391531 | 0.08536391531 | [UNTESTED] years to 16:00 NY fixing on 2027-01-14 |
| S3 | `SPXW270114P06300000` | PASS | 0.3023512261 | 0.3023512261 | [UNTESTED] Black-Scholes IV of mid 27.4500 |
| S4 | `SPXW270114P06300000` | PASS | 27.23464546 | 27.23464546 | [UNTESTED] BS price at C's neighbour vol 0.3017 |
| S5 | `SPXW270114P06300000` | PASS | 27.07651488 | 27.07651488 | [UNTESTED] CRR (European, n=200) at B's vol 0.3016 |
| S6 | `SPXW270114P06300000` | PASS | no FAIL | no FAIL | [UNTESTED] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270114P06300000` | INFO | NA | NA | [UNTESTED] no two-sided raw parity partner; D parity NA |
| S1 | `SPY261222C00720000` | PASS | 1.69/1.76/720/702.8500 | 1.69/1.76/720/702.8500 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPY261222C00720000` | PASS | 0.02235037294 | 0.02235037294 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPY261222C00720000` | PASS | 0.169281251 | 0.169281251 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 1.7250 |
| S4 | `SPY261222C00720000` | PASS | 1.742566062 | 1.742566062 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.1699 |
| S5 | `SPY261222C00720000` | PASS | 1.744770635 | 1.744770635 | [CONSISTENT_D_WARN] CRR (American, n=200) at B's vol 0.1699 |
| S6 | `SPY261222C00720000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPY261222C00720000` | PASS | WARN | WARN | [CONSISTENT_D_WARN] American bounds parity: bid/ask allow spot [700.63, 702.15], Gate-1 spot 702.85: Reviewer WARN, D WARN |
| S1 | `SPXW261231P05350000` | PASS | 2.05/2.2/5350/7039.9300 | 2.05/2.2/5350/7039.9300 | [CONSISTENT_D_WARN] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261231P05350000` | PASS | 0.04700779773 | 0.04700779773 | [CONSISTENT_D_WARN] years to 16:00 NY fixing on 2026-12-31 |
| S3 | `SPXW261231P05350000` | PASS | 0.5371552233 | 0.5371552233 | [CONSISTENT_D_WARN] Black-Scholes IV of mid 2.1250 |
| S4 | `SPXW261231P05350000` | PASS | 1.985121382 | 1.985121382 | [CONSISTENT_D_WARN] BS price at C's neighbour vol 0.5327 |
| S5 | `SPXW261231P05350000` | PASS | 1.987549868 | 1.987549868 | [CONSISTENT_D_WARN] CRR (European, n=200) at B's vol 0.5337 |
| S6 | `SPXW261231P05350000` | PASS | no FAIL | no FAIL | [CONSISTENT_D_WARN] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261231P05350000` | INFO | NA | WARN | [CONSISTENT_D_WARN] European parity: bid/ask allow spot [7097.19, 7112.35], Gate-1 spot 7039.93: Reviewer WARN, D NA |
| S1 | `SPXW261222P05950000` | PASS | 1.7/1.9/5950/7039.9300 | 1.7/1.9/5950/7039.9300 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW261222P05950000` | PASS | 0.02235029548 | 0.02235029548 | [CONSISTENT] years to 16:00 NY fixing on 2026-12-22 |
| S3 | `SPXW261222P05950000` | PASS | 0.4934304519 | 0.4934304519 | [CONSISTENT] Black-Scholes IV of mid 1.8000 |
| S4 | `SPXW261222P05950000` | PASS | 1.753859436 | 1.753859436 | [CONSISTENT] BS price at C's neighbour vol 0.4918 |
| S5 | `SPXW261222P05950000` | PASS | 1.756789458 | 1.756789458 | [CONSISTENT] CRR (European, n=200) at B's vol 0.4930 |
| S6 | `SPXW261222P05950000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW261222P05950000` | INFO | NA | NA | [CONSISTENT] no two-sided raw parity partner; D parity NA |
| S1 | `SPXW270112P06900000` | PASS | 101.1/102.2/6900/7039.9300 | 101.1/102.2/6900/7039.9300 | [CONSISTENT] bid/ask/strike/spot in table equal raw chain files |
| S2 | `SPXW270112P06900000` | PASS | 0.07988447068 | 0.07988447068 | [CONSISTENT] years to 16:00 NY fixing on 2027-01-12 |
| S3 | `SPXW270112P06900000` | PASS | 0.2150209087 | 0.2150209087 | [CONSISTENT] Black-Scholes IV of mid 101.6500 |
| S4 | `SPXW270112P06900000` | PASS | 101.5736565 | 101.5736565 | [CONSISTENT] BS price at C's neighbour vol 0.2149 |
| S5 | `SPXW270112P06900000` | PASS | 101.7225363 | 101.7225363 | [CONSISTENT] CRR (European, n=200) at B's vol 0.2149 |
| S6 | `SPXW270112P06900000` | PASS | no FAIL | no FAIL | [CONSISTENT] raw-neighbour strike checks: no executable violation / D strike verdict: no strike FAIL |
| S7 | `SPXW270112P06900000` | INFO | NA | NA | [CONSISTENT] no two-sided raw parity partner; D parity NA |
| H1 | `SPXW261222P07295000` | PASS | RULE_IN_THE_MONEY | put K=7295, S=7039.93 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: put K=7295, S=7039.93 |
| H1 | `SPY261218C00545000` | PASS | RULE_IN_THE_MONEY | call K=545, S=702.85 | [HELD_BACK] hold reason 'RULE_IN_THE_MONEY' reproduced from raw quote: call K=545, S=702.85 |
| H1 | `SPXW261215C07185000` | PASS | RULE_NEAR_EXPIRY(<2d) | 1.16 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 1.16 days to expiry |
| H1 | `SPXW261215P07560000` | PASS | RULE_NEAR_EXPIRY(<2d) | 1.16 days to expiry | [HELD_BACK] hold reason 'RULE_NEAR_EXPIRY(<2d)' reproduced from raw quote: 1.16 days to expiry |
| H1 | `SPXO261216C07070000` | PASS | STATUS_ASK | UNKNOWN_ROOT (root SPXO) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: UNKNOWN_ROOT (root SPXO) |
| H1 | `SPXW261214P06510000` | PASS | STATUS_ASK | QUOTE_MISSING (bid=nan, ask=0.05) | [HELD_BACK] hold reason 'STATUS_ASK' reproduced from raw quote: QUOTE_MISSING (bid=nan, ask=0.05) |
| H1 | `SPY261216C00745000` | PASS | STATUS_EXCLUDE | WIDE_SPREAD (rel spread 0.667 vs limit 0.5) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: WIDE_SPREAD (rel spread 0.667 vs limit 0.5) |
| H1 | `SPY270115C00950000` | PASS | STATUS_EXCLUDE | ZERO_BID (bid=0.0, ask=0.02) | [HELD_BACK] hold reason 'STATUS_EXCLUDE' reproduced from raw quote: ZERO_BID (bid=0.0, ask=0.02) |
| H1 | `SPY270115P00870000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 133.06 vs lower bound 167.1500 (tol 0.3514)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 133.06 vs lower bound 167.1500 (tol 0.3514)) |
| H1 | `SPXW261231P08105000` | PASS | STATUS_FLAG | BELOW_LOWER_BOUND (ask 789.1 vs lower bound 1052.7304 (tol 3.5200)) | [HELD_BACK] hold reason 'STATUS_FLAG' reproduced from raw quote: BELOW_LOWER_BOUND (ask 789.1 vs lower bound 1052.7304 (tol 3.5200)) |

## How to read this
- **FAIL**: the Reviewer's own calculation contradicts a number or count the pipeline reported. Do not accept the run at Gate 2 until it is explained.
- **WARN**: a difference that has a known innocent cause (D's outlier isolation, a stale spot). Look at it.
- **INFO**: context only.
- PASS shows the pipeline did what it says with the inputs it was given: counts conserved, every copied value equal to its source, required results present and valid, and the sampled rows recomputed with independent code. It does not show that the inputs (spot, rate, dividend) are right, that a quote is tradable, or that a model price is a fair value.

## Limitations
- Recalculation (S3-S7) uses a sample; the run-level checks R1-R17 cover all rows.
- Same raw snapshot as the pipeline: the Reviewer cannot detect a wrong Yahoo quote, only a wrong calculation or a broken handoff.
- S6/S7 use raw neighbours without outlier isolation, so they can differ from D for legitimate reasons.
