# Agent E - reconciliation of SPY_SPX_20261214T171237Z (reconcile.py v1.1.0)

- Integrity: **OK**
- Rows: 13291 = 4902 priced (approved at Gate 1) + 8389 held back
- approved_rows.csv sha256 `8320f99e0be35638...` (checked against the hashes B, C and D recorded)
- E classifies only: no inputs, quotes or B/C/D values were changed and no row was dropped.

- NOTE: validation_log.json still records Gate 1 as 'pending'; B and C ran with --gate1-approved. Record the human Gate 1 approval in the log for the audit trail.

## 1. Decision categories by ticker
Rules applied in order, first match wins: D FAIL -> spot/forward mismatch -> both pricers off -> one pricer off -> untested -> D WARN -> consistent. 'Off' = B error > 2.0 half-spreads, C = LOO_OUTSIDE (beyond quote noise).

```
ticker                       SPY  ^SPX    All
category                                     
QUOTE_ARBITRAGE               15    52     67
INPUT_FORWARD_MISMATCH       170     0    170
MODELS_DISAGREE_WITH_QUOTE    21    59     80
ONE_MODEL_FLAG                21    70     91
UNTESTED                      42   267    309
CONSISTENT_D_WARN             46   433    479
CONSISTENT                   686  3020   3706
HELD_BACK                   2685  5704   8389
All                         3686  9605  13291
```

| Category | Action |
|---|---|
| QUOTE_ARBITRAGE | Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: re-fetch it in a second snapshot or exclude it. |
| INPUT_FORWARD_MISMATCH | Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or parity-implied as a declared rule), or accept with IV/Greeks marked biased. Do not use IV/Greeks as-is. |
| MODELS_DISAGREE_WITH_QUOTE | Review: the quote is arbitrage-free (D) but both pricers say it does not fit its neighbours' volatility (smile kink or stale quote). Use with caution. |
| ONE_MODEL_FLAG | Low-priority review: only one pricer finds the quote off its neighbours; the other and D do not. |
| UNTESTED | Accept with limited evidence: IV is calibrated to the quote, but no neighbour-strike (out-of-sample) test was possible. |
| CONSISTENT_D_WARN | Accept with limitation: both pricers fit the neighbours, D passes at bid/ask but warns at mid. |
| CONSISTENT | Accept: arbitrage-consistent (D) and both pricers fit the neighbouring strikes. |
| HELD_BACK | Per hold reason (see section 6). |

## 2. Agreement matrix (priced rows): D result x B off x C off
Rows where the three independent signals agree are the strongest evidence in the run.

```
B                B fits                   B off                  B untested                 
C                C fits C off C untested C fits C off C untested     C fits C off C untested
ticker d_overall                                                                            
SPY    FAIL           9     0          0      0     5          0          0     0          1
       PASS         789     4         17     10    11          1          0     6         24
       WARN          95     1          3      3    13          0          0     2          7
^SPX   FAIL           2     0          0      0    47          0          1     2          0
       PASS        3020     3        203      5    24          0         10    13         46
       WARN         433    13          3     21    35          0          5    15          0
```

Of 67 D FAIL rows, 52 (78%) are also off for both pricers.

## 3. B (CRR) vs C (Black-Scholes)
Same quote, same inputs: European IVs should match; for American CRR IV <= BS IV by the early-exercise value. Agreement verifies the implementations, not the inputs.

```
                    rows  iv_gap_median_volpts  iv_gap_max_abs_volpts  price_gap_within_1hs  early_ex_mean  early_ex_max
ticker option_type                                                                                                      
SPY    call          450                0.0138                 0.0742                0.9467         0.0000        0.0000
       put           551                0.0127                 0.4259                0.9492         0.0083        0.1178
^SPX   call         1729                0.0073                 0.1523                0.9734         0.0000        0.0000
       put          2172                0.0104                 0.4859                0.9784         0.0000        0.0000
```

METHOD_DIVERGENCE (IV gap > 0.5 vol pts, wrong sign for American): 0 rows.

## 4. Spot / forward consistency per expiry
D: how far the Gate-1 spot lies outside the spot range the quotes allow at bid/ask (0 = inside; European parity equality, American parity bounds). D_mid_gap: mid-implied spot gap, diagnostic only. C: ATM put IV minus call IV. B: OTM call minus put IV at spot. Mismatch if |D gap| > 0.1% (C used only for European chains where D has no range).

```
                          D_gap_pct  D_mid_gap_pct  C_atm_gap_volpts  B_gap_volpts           C_check  fwd_mismatch               fwd_basis
ticker expiry     series                                                                                                                  
SPY    2026-12-14 PM            NaN          0.024               NaN           NaN               NaN         False         D ticker median
       2026-12-15 PM            NaN          0.049               NaN           NaN               NaN         False         D ticker median
       2026-12-16 PM            NaN          0.047            -1.286           NaN                OK         False         D ticker median
       2026-12-17 PM          0.019          0.053            -1.172           NaN                OK         False  D bid/ask parity range
       2026-12-18 PM         -0.114         -0.191             4.136         -4.06  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-21 PM         -0.108         -0.235             3.988         -3.90  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-22 PM         -0.094         -0.238             3.855         -3.76  FORWARD_MISMATCH         False  D bid/ask parity range
       2026-12-23 PM         -0.083         -0.207             4.039         -3.98  FORWARD_MISMATCH         False  D bid/ask parity range
       2026-12-24 PM         -0.070         -0.229             3.433         -3.33  FORWARD_MISMATCH         False  D bid/ask parity range
       2026-12-31 PM         -0.000         -0.202             2.679         -2.55  FORWARD_MISMATCH         False  D bid/ask parity range
       2027-01-08 PM         -0.000         -0.199             1.758           NaN                OK         False  D bid/ask parity range
       2027-01-15 PM         -0.000         -0.153             1.869           NaN                OK         False  D bid/ask parity range
^SPX   2026-12-14 PM            NaN          0.011               NaN           NaN               NaN         False         D ticker median
       2026-12-15 PM            NaN          0.018               NaN           NaN               NaN         False         D ticker median
       2026-12-16 PM          0.000          0.014             0.799           NaN                OK         False  D bid/ask parity range
       2026-12-17 PM          0.000          0.016             0.130           NaN                OK         False  D bid/ask parity range
       2026-12-18 AM          0.009          0.037            -0.452           NaN                OK         False  D bid/ask parity range
                  PM          0.006          0.032            -0.161           NaN                OK         False  D bid/ask parity range
       2026-12-21 PM          0.000          0.021            -0.185           NaN                OK         False  D bid/ask parity range
       2026-12-22 PM          0.000          0.025            -0.376           NaN                OK         False  D bid/ask parity range
       2026-12-23 PM          0.002          0.027            -0.228           NaN                OK         False  D bid/ask parity range
       2026-12-24 PM          0.039          0.062            -0.894           NaN                OK         False  D bid/ask parity range
       2026-12-28 PM            NaN          0.036            -0.246           NaN                OK         False         D ticker median
       2026-12-29 PM          0.011          0.039            -0.278           NaN                OK         False  D bid/ask parity range
       2026-12-30 PM          0.014          0.042            -0.277           NaN                OK         False  D bid/ask parity range
       2026-12-31 PM          0.050          0.071            -0.816           NaN                OK         False  D bid/ask parity range
       2027-01-04 PM            NaN          0.043            -0.380           NaN                OK         False         D ticker median
       2027-01-05 PM          0.023          0.047            -0.145           NaN                OK         False  D bid/ask parity range
       2027-01-06 PM          0.014          0.043            -0.050           NaN                OK         False  D bid/ask parity range
       2027-01-07 PM          0.012          0.038            -0.169           NaN                OK         False  D bid/ask parity range
       2027-01-08 PM            NaN          0.063            -0.414           NaN                OK         False         D ticker median
       2027-01-11 PM          0.020          0.043            -0.103           NaN                OK         False  D bid/ask parity range
       2027-01-12 PM          0.023          0.048            -0.182           NaN                OK         False  D bid/ask parity range
       2027-01-13 PM            NaN          0.049            -0.055           NaN                OK         False         D ticker median
       2027-01-14 PM          0.024          0.051            -0.226           NaN                OK         False  D bid/ask parity range
       2027-01-15 AM          0.053          0.087            -0.566           NaN                OK         False  D bid/ask parity range
                  PM          0.062          0.087            -0.588           NaN                OK         False  D bid/ask parity range
```

- **SPY**: D gap median -0.070% (range -0.114% to +0.019%), 2/12 chains flagged.
- **^SPX**: D gap median +0.014% (range +0.000% to +0.062%), 0/25 chains flagged.

Reading: a steady gap across all expiries points to a spot taken at a different moment from the quotes; a further step after an ex-dividend date points to the discrete dividend that the continuous yield does not model.

## 5. Top 20 priced rows to review (QUOTE_ARBITRAGE / MODELS_DISAGREE_WITH_QUOTE, largest model error)

```
                                       category  strike    bid    ask  crr_model_price  bs_model_price  crr_err_hs  bs_err_hs d_overall d_failed_checks
id                                                                                                                                                     
SPY261216P00690000   MODELS_DISAGREE_WITH_QUOTE   690.0   1.73   1.74            1.634           1.642     -20.277    -18.527      PASS             NaN
SPY261216P00691000   MODELS_DISAGREE_WITH_QUOTE   691.0   1.79   1.80            1.858           1.852      12.506     11.416      PASS             NaN
SPY261216P00693000              QUOTE_ARBITRAGE   693.0   2.25   2.27            2.180           2.179      -8.028     -8.145      FAIL          convex
SPXW261216P07035000             QUOTE_ARBITRAGE  7035.0  51.70  52.00              NaN          50.817         NaN     -6.884      FAIL          convex
SPXW261216P06970000             QUOTE_ARBITRAGE  6970.0  29.40  29.70           28.575          28.550      -6.498     -6.669      FAIL          convex
SPXW261221P06995000             QUOTE_ARBITRAGE  6995.0  64.40  64.80           63.351          63.329      -6.245     -6.354      FAIL   convex;parity
SPXW261216P06965000             QUOTE_ARBITRAGE  6965.0  27.20  27.50           28.275          28.249       6.167      5.996      FAIL          convex
SPY261218P00700000              QUOTE_ARBITRAGE   700.0   6.84   6.88            6.737           6.753      -6.165     -5.347      FAIL          convex
SPY270115C00750000   MODELS_DISAGREE_WITH_QUOTE   750.0   1.05   1.06            1.083           1.079       5.651      4.804      PASS             NaN
SPXW261217P06980000             QUOTE_ARBITRAGE  6980.0  42.20  42.60           41.300          41.276      -5.501     -5.620      FAIL          convex
SPXW261216C07100000  MODELS_DISAGREE_WITH_QUOTE  7100.0  25.90  26.10           26.551          26.471       5.509      4.706      WARN             NaN
SPXW261217P07030000             QUOTE_ARBITRAGE  7030.0  58.30  58.70           59.550          59.520       5.250      5.098      FAIL          convex
SPXW261217C07050000             QUOTE_ARBITRAGE  7050.0  59.50  59.80           60.425          60.394       5.165      4.958      FAIL          convex
SPXW261221C07080000  MODELS_DISAGREE_WITH_QUOTE  7080.0  64.00  64.30           64.924          64.900       5.159      4.997      WARN             NaN
SPXW261221P06725000  MODELS_DISAGREE_WITH_QUOTE  6725.0  14.30  14.40           14.100          14.094      -4.994     -5.115      WARN             NaN
SPXW261218C07090000             QUOTE_ARBITRAGE  7090.0  50.20  50.50           51.027          51.106       4.513      5.042      FAIL          convex
SPXW261217P06985000  MODELS_DISAGREE_WITH_QUOTE  6985.0  42.50  43.00           43.950          43.925       4.802      4.702      PASS             NaN
SPXW261217P06905000             QUOTE_ARBITRAGE  6905.0  24.10  24.40           23.551          23.536      -4.662     -4.763      FAIL          convex
SPXW261221P06980000             QUOTE_ARBITRAGE  6980.0  59.40  59.80           58.671          58.730      -4.646     -4.350      FAIL   convex;parity
SPXW261222P06975000             QUOTE_ARBITRAGE  6975.0  64.10  64.60           63.219          63.281      -4.526     -4.275      FAIL          convex
```

## 6. Held back at Gate 1 (unresolved, not priced)

```
ticker                  SPY  ^SPX   All
reason                                 
RULE_IN_THE_MONEY      1311  3325  4636
RULE_NEAR_EXPIRY(<2d)   273   623   896
STATUS_ASK               27   155   182
STATUS_EXCLUDE         1027  1506  2533
STATUS_FLAG              47    95   142
All                    2685  5704  8389
```

## 7. Flags (on top of the category)

```
                         rows
flags                        
PARITY_NOT_RUN           1853
AMERICAN_DIVIDEND        1001
STALE_LAST_TRADE           78
D_OUTLIER_QUOTE            57
TREE_NOT_CONVERGED         10
NEIGHBOUR_GAP_WIDE          6
C_SMILE_OUTLIER             4
EARLY_EXERCISE_MATERIAL     3
```

## 8. Hand-check rows (verify against the source CSVs)

- **CONSISTENT** `SPXW261228C07490000`: Consistent: D passes and both pricers fit the neighbouring strikes
  - evidence: D PASS | B CRR PRICED, err +0.0 half-spreads | C BS LOO_INSIDE, err +0.1 half-spreads | IV CRR 0.1396 / BS 0.1392
  - action: Accept: arbitrage-consistent (D) and both pricers fit the neighbouring strikes.
- **QUOTE_ARBITRAGE** `SPXW261218P06940000`: Quote breaks no-arbitrage at bid/ask (convex); both pricers also find it off its neighbours
  - evidence: D FAIL [convex] | B CRR PRICED, err -3.1 half-spreads | C BS LOO_OUTSIDE, err -3.3 half-spreads | IV CRR 0.2704 / BS 0.2707 | D: monotone and slope-bounded vs 2 neighbour(s) ; middle: butterfly credit 0.1800 at bid/ask (K 6935/6940/6960, w=0.800) ; bid/ask allow spot [7035.66, 7049.26], contains Gate-1 spot 7039.93 and meets the range of 26 other 
  - action: Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: re-fetch it in a second snapshot or exclude it.
- **INPUT_FORWARD_MISMATCH** `SPY261221C00704000`: SPY Gate-1 spot lies -0.11% outside the spot range its option quotes allow at bid/ask: under the stated inputs, IVs and Greeks are biased (consistency diagnostic, not a quote failure)
  - evidence: D WARN (warn: convex;parity) | B CRR PRICED, err +0.7 half-spreads | C LOO_BOUNDARY (not tested) | IV CRR 0.1903 / BS 0.1906 | Gate-1 spot -0.11% outside the spot range the quotes allow (D bid/ask parity range)
  - action: Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or parity-implied as a declared rule), or accept with IV/Greeks marked biased. Do not use IV/Greeks as-is.
- **HELD_BACK** `SPXW261217P07370000`: Not priced: RULE_IN_THE_MONEY
  - evidence: A status INFER_IV; codes 
  - action: Out of scope by Gate 1 rule (OTM/ATM only). Re-run A with --include-itm if ITM coverage (and parity partners for D) is needed.

## 9. Questions for the human (Gate 2)

1. **Spot/forward**: the Gate-1 spot lies outside the spot range the option quotes allow (SPY median -0.07%, 2/12 chains flagged, 170 rows; 170 priced rows in total). Re-run Agent A with a re-fetched (or parity-implied, as a declared rule) spot and re-price, or accept these rows with 'IV/Greeks biased' as a limitation?
2. **Arbitrage-failing quotes** (67 rows): exclude them, or re-fetch a second snapshot and re-check with Agent D?
3. **Model-vs-quote disagreements** (171 rows, no arbitrage): keep them as 'use with caution' or exclude them from the reviewed set?
4. **Acceptance**: accept the 4494 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the limitations listed in each row?
5. **Held back** (8389 rows): accept them as unresolved, or change Gate 1 rules (e.g. --include-itm, which would also give D parity partners) and re-run?

## Limitations
- E combines evidence; it adds no new pricing or market data. Its categories are only as good as B, C and D.
- B and C share all inputs (spot, r, q, quotes), so their agreement cannot detect an input error; D's parity checks and the forward diagnostics are what expose input problems.
- Thresholds are judgement calls: model_tol_hs=2.0, fwd_gap_pct=0.1, iv_gap_volpts=0.5.
- Flat 13-week T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividends not modelled; one untimestamped Yahoo snapshot.

## Output files
- decision_table.csv: every contract (priced and held back) with category, finding, action, evidence, limitation, flags and the key B/C/D numbers
- reconcile_log.json: input paths and hashes, config, counts, integrity results
