# Agent E - reconciliation of SPY_SPX_20261214T161558Z (reconcile.py v1.1.0)

- Integrity: **OK**
- Rows: 13291 = 5237 priced (approved at Gate 1) + 8054 held back
- approved_rows.csv sha256 `22ebf2dd3cd642d5...` (checked against the hashes B, C and D recorded)
- E classifies only: no inputs, quotes or B/C/D values were changed and no row was dropped.

- NOTE: validation_log.json still records Gate 1 as 'pending'; B and C ran with --gate1-approved. Record the human Gate 1 approval in the log for the audit trail.

## 1. Decision categories by ticker
Rules applied in order, first match wins: D FAIL -> spot/forward mismatch -> both pricers off -> one pricer off -> untested -> D WARN -> consistent. 'Off' = B error > 2.0 half-spreads, C = LOO_OUTSIDE (beyond quote noise).

```
ticker                       SPY  ^SPX    All
category                                     
QUOTE_ARBITRAGE               27    41     68
INPUT_FORWARD_MISMATCH       934     0    934
MODELS_DISAGREE_WITH_QUOTE    14    61     75
ONE_MODEL_FLAG                13    69     82
UNTESTED                       8   285    293
CONSISTENT_D_WARN              1   454    455
CONSISTENT                   102  3228   3330
HELD_BACK                   2587  5467   8054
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
SPY    FAIL          21     0          0      1     5          0          0     0          0
       PASS         533    11         12     21    27          0          0     3         21
       WARN         393     3         11     10    10          1          0     1         15
^SPX   FAIL           5     1          0      0    32          0          1     2          0
       PASS        3228     2        216     12    13          2         15    12         46
       WARN         454    11          0     22    48          0          8     8          0
```

Of 68 D FAIL rows, 37 (54%) are also off for both pricers.

## 3. B (CRR) vs C (Black-Scholes)
Same quote, same inputs: European IVs should match; for American CRR IV <= BS IV by the early-exercise value. Agreement verifies the implementations, not the inputs.

```
                    rows  iv_gap_median_volpts  iv_gap_max_abs_volpts  price_gap_within_1hs  early_ex_mean  early_ex_max
ticker option_type                                                                                                      
SPY    call          500                0.0152                 0.0838                0.9380         0.0000        0.0000
       put           599                0.0137                 0.3750                0.9316         0.0082        0.1165
^SPX   call         1772                0.0089                 0.1246                0.9723         0.0000        0.0000
       put          2366                0.0115                 0.4239                0.9772         0.0000        0.0000
```

METHOD_DIVERGENCE (IV gap > 0.5 vol pts, wrong sign for American): 0 rows.

## 4. Spot / forward consistency per expiry
D: spot implied by put-call parity vs file spot. C: ATM put IV minus call IV. B: OTM call minus put IV at spot. Mismatch if |D gap| > 0.1% (C/B used where D has no estimate).

```
                          D_gap_pct  C_atm_gap_volpts  B_gap_volpts           C_check  fwd_mismatch       fwd_basis
ticker expiry     series                                                                                           
SPY    2026-12-14 PM         -0.054               NaN           NaN               NaN         False  D chain parity
       2026-12-15 PM         -0.055               NaN           NaN               NaN         False  D chain parity
       2026-12-16 PM         -0.042             1.346           NaN                OK         False  D chain parity
       2026-12-17 PM         -0.052             1.685           NaN                OK         False  D chain parity
       2026-12-18 PM         -0.284             6.740         -6.70  FORWARD_MISMATCH          True  D chain parity
       2026-12-21 PM         -0.310             5.561         -5.50  FORWARD_MISMATCH          True  D chain parity
       2026-12-22 PM         -0.327             5.708         -5.64  FORWARD_MISMATCH          True  D chain parity
       2026-12-23 PM         -0.324             5.886         -5.87  FORWARD_MISMATCH          True  D chain parity
       2026-12-24 PM         -0.327             4.737         -4.66  FORWARD_MISMATCH          True  D chain parity
       2026-12-31 PM         -0.307             3.684         -3.58  FORWARD_MISMATCH          True  D chain parity
       2027-01-08 PM         -0.300             2.681         -2.55  FORWARD_MISMATCH          True  D chain parity
       2027-01-15 PM         -0.269             2.584         -2.43  FORWARD_MISMATCH          True  D chain parity
^SPX   2026-12-14 PM         -0.003               NaN           NaN               NaN         False  D chain parity
       2026-12-15 PM         -0.016               NaN           NaN               NaN         False  D chain parity
       2026-12-16 PM         -0.013             1.084           NaN                OK         False  D chain parity
       2026-12-17 PM         -0.010             0.881           NaN                OK         False  D chain parity
       2026-12-18 AM         -0.000             0.058           NaN                OK         False  D chain parity
                  PM          0.005             0.766           NaN                OK         False  D chain parity
       2026-12-21 PM         -0.013             0.336           NaN                OK         False  D chain parity
       2026-12-22 PM         -0.009             0.245           NaN                OK         False  D chain parity
       2026-12-23 PM         -0.008             0.399           NaN                OK         False  D chain parity
       2026-12-24 PM          0.026            -0.372           NaN                OK         False  D chain parity
       2026-12-28 PM          0.002             0.106           NaN                OK         False  D chain parity
       2026-12-29 PM          0.003             0.103           NaN                OK         False  D chain parity
       2026-12-30 PM          0.008             0.052           NaN                OK         False  D chain parity
       2026-12-31 PM          0.039            -0.317           NaN                OK         False  D chain parity
       2027-01-04 PM          0.020            -0.065           NaN                OK         False  D chain parity
       2027-01-05 PM          0.023             0.037           NaN                OK         False  D chain parity
       2027-01-06 PM          0.017             0.030           NaN                OK         False  D chain parity
       2027-01-07 PM          0.011             0.002           NaN                OK         False  D chain parity
       2027-01-08 PM          0.034            -0.234           NaN                OK         False  D chain parity
       2027-01-11 PM          0.015            -0.037           NaN                OK         False  D chain parity
       2027-01-12 PM          0.022            -0.023           NaN                OK         False  D chain parity
       2027-01-13 PM          0.024             0.014           NaN                OK         False  D chain parity
       2027-01-14 PM          0.024             0.061           NaN                OK         False  D chain parity
       2027-01-15 AM          0.063             0.052           NaN                OK         False  D chain parity
                  PM          0.059            -0.427           NaN                OK         False  D chain parity
```

- **SPY**: D gap median -0.292% (range -0.327% to -0.042%), 8/12 chains flagged.
- **^SPX**: D gap median +0.011% (range -0.016% to +0.063%), 0/25 chains flagged.

Reading: a steady gap across all expiries points to a spot taken at a different moment from the quotes; a further step after an ex-dividend date points to the discrete dividend that the continuous yield does not model.

## 5. Top 20 priced rows to review (QUOTE_ARBITRAGE / MODELS_DISAGREE_WITH_QUOTE, largest model error)

```
                                       category  strike    bid    ask  crr_model_price  bs_model_price  crr_err_hs  bs_err_hs d_overall d_failed_checks
id                                                                                                                                                     
SPY261216C00713000              QUOTE_ARBITRAGE   713.0   2.70   2.71            2.631           2.632     -14.843    -14.556      FAIL          convex
SPY261216P00707000              QUOTE_ARBITRAGE   707.0   4.25   4.26            4.295           4.300       8.006      9.078      FAIL          convex
SPXW261216C07215000             QUOTE_ARBITRAGE  7215.0   6.80   6.90            6.420           6.406      -8.604     -8.880      FAIL          convex
SPXW261218P07035000             QUOTE_ARBITRAGE  7035.0  46.90  47.10           46.124          46.164      -8.764     -8.359      FAIL          convex
SPXW261217C07095000             QUOTE_ARBITRAGE  7095.0  57.30  57.60              NaN          58.757         NaN      8.711      FAIL          convex
SPXW261217C07235000             QUOTE_ARBITRAGE  7235.0   8.50   8.60            8.955           8.969       8.091      8.374      FAIL          convex
SPY261216C00719000   MODELS_DISAGREE_WITH_QUOTE   719.0   0.94   0.95            0.904           0.909      -8.131     -7.207      WARN             NaN
SPY261216P00706000   MODELS_DISAGREE_WITH_QUOTE   706.0   3.94   3.96            3.886           3.878      -6.412     -7.184      PASS             NaN
SPXW261217C07110000             QUOTE_ARBITRAGE  7110.0  50.20  50.40           49.600          49.639      -6.999     -6.609      FAIL          convex
SPXW261224P07060000             QUOTE_ARBITRAGE  7060.0  76.00  76.40           77.439          77.506       6.193      6.531      FAIL          convex
SPY261216P00697000   MODELS_DISAGREE_WITH_QUOTE   697.0   1.64   1.65            1.612           1.613      -6.513     -6.326      PASS             NaN
SPXW261217C07140000             QUOTE_ARBITRAGE  7140.0  36.40  36.70           35.625          35.588      -6.170     -6.410      FAIL          convex
SPXW261216C07260000             QUOTE_ARBITRAGE  7260.0   2.10   2.15            2.275           2.261       6.007      5.437      FAIL          convex
SPY261216C00714000   MODELS_DISAGREE_WITH_QUOTE   714.0   2.26   2.27            2.294           2.291       5.804      5.111      PASS             NaN
SPY261216P00698000              QUOTE_ARBITRAGE   698.0   1.75   1.77            1.816           1.814       5.635      5.424      FAIL          convex
SPY261216P00705000              QUOTE_ARBITRAGE   705.0   3.52   3.54            3.578           3.586       4.770      5.621      FAIL          convex
SPY261216C00718000   MODELS_DISAGREE_WITH_QUOTE   718.0   1.10   1.11            1.132           1.132       5.444      5.318      WARN             NaN
SPXW261218C07205000  MODELS_DISAGREE_WITH_QUOTE  7205.0  21.90  22.00           22.178          22.222       4.555      5.435      WARN             NaN
SPY261217C00721000   MODELS_DISAGREE_WITH_QUOTE   721.0   1.17   1.19            1.127           1.132      -5.290     -4.789      PASS             NaN
SPXW261217P07030000             QUOTE_ARBITRAGE  7030.0  36.60  36.80           36.200          36.175      -4.997     -5.246      FAIL          convex
```

## 6. Held back at Gate 1 (unresolved, not priced)

```
ticker                  SPY  ^SPX   All
reason                                 
RULE_IN_THE_MONEY      1310  3310  4620
RULE_NEAR_EXPIRY(<2d)   280   632   912
STATUS_ASK               27   155   182
STATUS_EXCLUDE          925  1279  2204
STATUS_FLAG              45    91   136
All                    2587  5467  8054
```

## 7. Flags (on top of the category)

```
                         rows
flags                        
PARITY_NOT_RUN           1971
AMERICAN_DIVIDEND        1099
STALE_LAST_TRADE          100
D_OUTLIER_QUOTE            43
TREE_NOT_CONVERGED         39
EARLY_EXERCISE_MATERIAL    22
C_SMILE_OUTLIER            13
NEIGHBOUR_GAP_WIDE          8
```

## 8. Hand-check rows (verify against the source CSVs)

- **CONSISTENT** `SPXW261231C07210000`: Consistent: D passes and both pricers fit the neighbouring strikes
  - evidence: D PASS | B CRR PRICED, err -1.1 half-spreads | C BS LOO_INSIDE, err -0.9 half-spreads | IV CRR 0.1757 / BS 0.1755
  - action: Accept: arbitrage-consistent (D) and both pricers fit the neighbouring strikes.
- **QUOTE_ARBITRAGE** `SPXW261216P07040000`: Quote breaks no-arbitrage at bid/ask (convex); both pricers also find it off its neighbours
  - evidence: D FAIL [convex] | B CRR PRICED, err +3.2 half-spreads | C BS LOO_OUTSIDE, err +3.1 half-spreads | IV CRR 0.2376 / BS 0.2376 | D: monotone and slope-bounded vs 2 neighbour(s) ; middle: convex (K 7035/7040/7045, w=0.500, mid slack -0.5000); wing: mid convexity breach 0.3000, not executable (K 7030/7035/7040, w=0.500); wing: butterfly credit 0.1500 a
  - action: Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: re-fetch it in a second snapshot or exclude it.
- **INPUT_FORWARD_MISMATCH** `SPY261231C00757000`: SPY option quotes imply a spot -0.31% from the file spot: spot/forward input disagrees with the quotes, so IVs (put up, call down) and Greeks are biased
  - evidence: D WARN (warn: parity) | B CRR PRICED, err -0.0 half-spreads | C BS LOO_INSIDE, err -0.1 half-spreads | IV CRR 0.1373 / BS 0.1371 | chain spot gap -0.31% (D chain parity)
  - action: Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or parity-implied as a declared rule), or accept with IV/Greeks marked biased. Do not use IV/Greeks as-is.
- **HELD_BACK** `SPXW261217P07150000`: Not priced: RULE_IN_THE_MONEY
  - evidence: A status INFER_IV; codes 
  - action: Out of scope by Gate 1 rule (OTM/ATM only). Re-run A with --include-itm if ITM coverage (and parity partners for D) is needed.

## 9. Questions for the human (Gate 2)

1. **Spot/forward**: the option quotes imply a different spot from the file spot (SPY median -0.29%, 8/12 chains flagged, 934 rows; 934 priced rows in total). Re-run Agent A with a re-fetched (or parity-implied, as a declared rule) spot and re-price, or accept these rows with 'IV/Greeks biased' as a limitation?
2. **Arbitrage-failing quotes** (68 rows): exclude them, or re-fetch a second snapshot and re-check with Agent D?
3. **Model-vs-quote disagreements** (157 rows, no arbitrage): keep them as 'use with caution' or exclude them from the reviewed set?
4. **Acceptance**: accept the 4078 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the limitations listed in each row?
5. **Held back** (8054 rows): accept them as unresolved, or change Gate 1 rules (e.g. --include-itm, which would also give D parity partners) and re-run?

## Limitations
- E combines evidence; it adds no new pricing or market data. Its categories are only as good as B, C and D.
- B and C share all inputs (spot, r, q, quotes), so their agreement cannot detect an input error; D's parity checks and the forward diagnostics are what expose input problems.
- Thresholds are judgement calls: model_tol_hs=2.0, fwd_gap_pct=0.1, iv_gap_volpts=0.5.
- Flat 13-week T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividends not modelled; one untimestamped Yahoo snapshot.

## Output files
- decision_table.csv: every contract (priced and held back) with category, finding, action, evidence, limitation, flags and the key B/C/D numbers
- reconcile_log.json: input paths and hashes, config, counts, integrity results
