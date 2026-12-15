# Agent E - reconciliation of SPY_SPX_20261215T041608Z (reconcile.py v1.1.0)

- Integrity: **OK**
- Rows: 12539 = 4513 priced (approved at Gate 1) + 8026 held back
- approved_rows.csv sha256 `4a9bb994b1a6e10a...` (checked against the hashes B, C and D recorded)
- E classifies only: no inputs, quotes or B/C/D values were changed and no row was dropped.

- NOTE: validation_log.json still records Gate 1 as 'pending'; B and C ran with --gate1-approved. Record the human Gate 1 approval in the log for the audit trail.

## 1. Decision categories by ticker
Rules applied in order, first match wins: D FAIL -> spot/forward mismatch -> both pricers off -> one pricer off -> untested -> D WARN -> consistent. 'Off' = B error > 2.0 half-spreads, C = LOO_OUTSIDE (beyond quote noise).

```
ticker                   SPY  ^SPX    All
category                                 
QUOTE_ARBITRAGE            0     4      4
INPUT_FORWARD_MISMATCH    58  3588   3646
ONE_MODEL_FLAG             3     0      3
UNTESTED                  47     0     47
CONSISTENT_D_WARN         11     0     11
CONSISTENT               802     0    802
HELD_BACK               2504  5522   8026
All                     3425  9114  12539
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
B                B fits                 B off B untested                 
C                C fits C untested C untested     C fits C off C untested
ticker d_overall                                                         
SPY    PASS         815         16          1         14     2         17
       WARN          47          6          0          0     0          3
^SPX   FAIL           4          0          0          0     0          0
       PASS        2155        174          0          0     0         53
       WARN        1089         82          0          0     0         35
```

Of 4 D FAIL rows, 0 (0%) are also off for both pricers.

## 3. B (CRR) vs C (Black-Scholes)
Same quote, same inputs: European IVs should match; for American CRR IV <= BS IV by the early-exercise value. Agreement verifies the implementations, not the inputs.

```
                    rows  iv_gap_median_volpts  iv_gap_max_abs_volpts  price_gap_within_1hs  early_ex_mean  early_ex_max
ticker option_type                                                                                                      
SPY    call          443                0.0133                 0.0934                0.9526         0.0000        0.0000
       put           478                0.0158                 0.3963                0.9540         0.0083        0.1163
^SPX   call         1692                0.0055                 0.0928                0.9527         0.0000        0.0000
       put          1900                0.0098                 0.3697                0.9563         0.0000        0.0000
```

METHOD_DIVERGENCE (IV gap > 0.5 vol pts, wrong sign for American): 0 rows.

## 4. Spot / forward consistency per expiry
D: how far the Gate-1 spot lies outside the spot range the quotes allow at bid/ask (0 = inside; European parity equality, American parity bounds). D_mid_gap: mid-implied spot gap, diagnostic only. C: ATM put IV minus call IV. B: OTM call minus put IV at spot. Mismatch if |D gap| > 0.1% (C used only for European chains where D has no range).

```
                          D_gap_pct  D_mid_gap_pct  C_atm_gap_volpts  B_gap_volpts           C_check  fwd_mismatch               fwd_basis
ticker expiry     series                                                                                                                  
SPY    2026-12-15 PM          0.227          0.257               NaN           NaN               NaN          True  D bid/ask parity range
       2026-12-16 PM          0.226          0.260               NaN           NaN               NaN          True  D bid/ask parity range
       2026-12-17 PM          0.222          0.266            -7.271          7.30  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-18 PM          0.035          0.013            -1.050           NaN                OK         False  D bid/ask parity range
       2026-12-21 PM         -0.000         -0.027             0.295           NaN                OK         False  D bid/ask parity range
       2026-12-22 PM         -0.000         -0.033             0.421           NaN                OK         False  D bid/ask parity range
       2026-12-23 PM         -0.000         -0.009             1.252           NaN                OK         False  D bid/ask parity range
       2026-12-24 PM         -0.000         -0.037             0.348           NaN                OK         False  D bid/ask parity range
       2026-12-31 PM         -0.000          0.026             0.031           NaN                OK         False  D bid/ask parity range
       2027-01-08 PM         -0.000         -0.022            -0.023           NaN                OK         False  D bid/ask parity range
       2027-01-15 PM         -0.000          0.049             0.218           NaN                OK         False  D bid/ask parity range
^SPX   2026-12-15 PM            NaN          0.705               NaN           NaN               NaN          True         D ticker median
       2026-12-16 PM          0.680          0.700               NaN           NaN               NaN          True  D bid/ask parity range
       2026-12-17 PM          0.682          0.702           -20.118         20.18  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-18 AM          0.697          0.722           -17.870         17.89  FORWARD_MISMATCH          True  D bid/ask parity range
                  PM          0.694          0.721           -17.810         17.86  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-21 PM          0.682          0.709           -12.822         12.86  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-22 PM          0.687          0.712           -11.967         11.98  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-23 PM          0.685          0.713           -10.758         10.73  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-24 PM          0.716          0.746           -11.293         11.33  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-28 PM          0.691          0.718            -9.019          9.03  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-29 PM          0.692          0.722            -8.682          8.69  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-30 PM          0.694          0.725            -8.633          8.66  FORWARD_MISMATCH          True  D bid/ask parity range
       2026-12-31 PM          0.724          0.753            -8.751          8.78  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-04 PM          0.700          0.730            -7.453          7.46  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-05 PM          0.700          0.733            -7.318          7.32  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-06 PM          0.696          0.728            -6.861          6.84  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-07 PM          0.690          0.723            -6.575          6.57  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-08 PM          0.711          0.743            -6.941          6.95  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-11 PM          0.695          0.727            -6.099          6.09  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-12 PM          0.694          0.729            -5.974          5.97  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-13 PM          0.701          0.735            -5.988          5.98  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-14 PM          0.701          0.736            -5.898          5.89  FORWARD_MISMATCH          True  D bid/ask parity range
       2027-01-15 AM          0.737          0.767            -6.497          6.52  FORWARD_MISMATCH          True  D bid/ask parity range
                  PM          0.737          0.770            -5.884          5.88  FORWARD_MISMATCH          True  D bid/ask parity range
```

- **SPY**: D gap median +0.000% (range -0.000% to +0.227%), 3/11 chains flagged.
- **^SPX**: D gap median +0.695% (range +0.680% to +0.737%), 24/24 chains flagged.

Reading: a steady gap across all expiries points to a spot taken at a different moment from the quotes; a further step after an ex-dividend date points to the discrete dividend that the continuous yield does not model.

## 5. Top 20 priced rows to review (QUOTE_ARBITRAGE / MODELS_DISAGREE_WITH_QUOTE, largest model error)

```
                            category  strike   bid   ask  crr_model_price  bs_model_price  crr_err_hs  bs_err_hs d_overall d_failed_checks
id                                                                                                                                        
SPXW261231P05730000  QUOTE_ARBITRAGE  5730.0   3.4   3.7             3.50           3.499      -0.334     -0.338      FAIL          parity
SPX270115P04925000   QUOTE_ARBITRAGE  4925.0   3.5   3.9             3.75           3.740       0.252      0.198      FAIL          parity
SPXW261231P05720000  QUOTE_ARBITRAGE  5720.0   3.3   3.6             3.43           3.433      -0.132     -0.112      FAIL          parity
SPXW261231P06385000  QUOTE_ARBITRAGE  6385.0  13.5  13.9            13.70          13.698       0.000     -0.009      FAIL          parity
```

## 6. Held back at Gate 1 (unresolved, not priced)

```
ticker                  SPY  ^SPX   All
reason                                 
RULE_IN_THE_MONEY      1199  1837  3036
RULE_NEAR_EXPIRY(<2d)   240   360   600
STATUS_ASK               27   114   141
STATUS_EXCLUDE          938  1513  2451
STATUS_FLAG             100  1698  1798
All                    2504  5522  8026
```

## 7. Flags (on top of the category)

```
                         rows
flags                        
PARITY_NOT_RUN           2433
AMERICAN_DIVIDEND         921
C_SMILE_OUTLIER            79
STALE_LAST_TRADE           68
EARLY_EXERCISE_MATERIAL     4
NEIGHBOUR_GAP_WIDE          2
TREE_NOT_CONVERGED          1
```

## 8. Hand-check rows (verify against the source CSVs)

- **CONSISTENT** `SPY261231C00753000`: Consistent: D passes and both pricers fit the neighbouring strikes
  - evidence: D PASS | B CRR PRICED, err -0.0 half-spreads | C BS LOO_INSIDE, err -0.0 half-spreads | IV CRR 0.1561 / BS 0.1559
  - action: Accept: arbitrage-consistent (D) and both pricers fit the neighbouring strikes.
- **QUOTE_ARBITRAGE** `SPXW261231P06385000`: Quote breaks no-arbitrage at bid/ask (parity)
  - evidence: D FAIL [parity] | B CRR PRICED, err +0.0 half-spreads | C BS LOO_INSIDE, err -0.0 half-spreads | IV CRR 0.2941 / BS 0.2937 | Gate-1 spot +0.72% outside the spot range the quotes allow (D bid/ask parity range) | D: monotone and slope-bounded vs 2 neighbour(s) ; middle: convex (K 6380/6385/6390, w=0.500, mid slack 0.0000) ; bid/ask allow spot [7028.69, 7032.40] only; 134 of 134 other pairs agree on [7036.58, 7037.79] (tol 1.4069): a
  - action: Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: re-fetch it in a second snapshot or exclude it.
- **INPUT_FORWARD_MISMATCH** `SPXW261231C07425000`: ^SPX Gate-1 spot lies +0.72% outside the spot range its option quotes allow at bid/ask: under the stated inputs, IVs and Greeks are biased (consistency diagnostic, not a quote failure)
  - evidence: D PASS | B CRR PRICED, err +0.0 half-spreads | C BS LOO_INSIDE, err -0.0 half-spreads | IV CRR 0.1749 / BS 0.1749 | Gate-1 spot +0.72% outside the spot range the quotes allow (D bid/ask parity range)
  - action: Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or parity-implied as a declared rule), or accept with IV/Greeks marked biased. Do not use IV/Greeks as-is.
- **HELD_BACK** `SPX261218C07525000`: Not priced: STATUS_EXCLUDE: WIDE_SPREAD
  - evidence: A status EXCLUDE; codes WIDE_SPREAD | WIDE_SPREAD: rel spread 1.20 > 0.5
  - action: No usable two-sided market (zero bid / wide spread): no action; stays unpriced.

## 9. Questions for the human (Gate 2)

1. **Spot/forward**: the Gate-1 spot lies outside the spot range the option quotes allow (SPY median +0.00%, 3/11 chains flagged, 58 rows; ^SPX median +0.69%, 24/24 chains flagged, 3588 rows; 3646 priced rows in total). Re-run Agent A with a re-fetched (or parity-implied, as a declared rule) spot and re-price, or accept these rows with 'IV/Greeks biased' as a limitation?
2. **Arbitrage-failing quotes** (4 rows): exclude them, or re-fetch a second snapshot and re-check with Agent D?
3. **Model-vs-quote disagreements** (3 rows, no arbitrage): keep them as 'use with caution' or exclude them from the reviewed set?
4. **Acceptance**: accept the 860 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the limitations listed in each row?
5. **Held back** (8026 rows): accept them as unresolved, or change Gate 1 rules (e.g. --include-itm, which would also give D parity partners) and re-run?

## Limitations
- E combines evidence; it adds no new pricing or market data. Its categories are only as good as B, C and D.
- B and C share all inputs (spot, r, q, quotes), so their agreement cannot detect an input error; D's parity checks and the forward diagnostics are what expose input problems.
- Thresholds are judgement calls: model_tol_hs=2.0, fwd_gap_pct=0.1, iv_gap_volpts=0.5.
- Flat 13-week T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividends not modelled; one untimestamped Yahoo snapshot.

## Output files
- decision_table.csv: every contract (priced and held back) with category, finding, action, evidence, limitation, flags and the key B/C/D numbers
- reconcile_log.json: input paths and hashes, config, counts, integrity results
