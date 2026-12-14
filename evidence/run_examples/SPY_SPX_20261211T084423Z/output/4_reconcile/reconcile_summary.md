# Agent E - reconciliation of SPY_SPX_20261211T084423Z (reconcile.py v1.1.0)

- Integrity: **OK**
- Rows: 12695 = 4208 priced (approved at Gate 1) + 8487 held back
- approved_rows.csv sha256 `96a0f1c29b625530...` (checked against the hashes B, C and D recorded)
- E classifies only: no inputs, quotes or B/C/D values were changed and no row was dropped.

- NOTE: validation_log.json still records Gate 1 as 'pending'; B and C ran with --gate1-approved. Record the human Gate 1 approval in the log for the audit trail.

## 1. Decision categories by ticker
Rules applied in order, first match wins: D FAIL -> spot/forward mismatch -> both pricers off -> one pricer off -> untested -> D WARN -> consistent. 'Off' = B error > 2.0 half-spreads, C = LOO_OUTSIDE (beyond quote noise).

```
ticker                   SPY  ^SPX    All
category                                 
QUOTE_ARBITRAGE            6   141    147
INPUT_FORWARD_MISMATCH    83  3978   4061
HELD_BACK               3553  4934   8487
All                     3642  9053  12695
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
C                C fits C off C untested C fits C off C untested      C off C untested
ticker d_overall                                                                      
SPY    FAIL           0     0          3      0     0          0          1          2
       PASS          46     0          9      0     0          0          0         16
       WARN           5     0          2      1     0          1          0          3
^SPX   FAIL          94     1         11      1    28          1          0          5
       PASS        1492     1        286      4     3          0          0         44
       WARN        1956     8         70     20    41          2          0         51
```

Of 147 D FAIL rows, 28 (19%) are also off for both pricers.

## 3. B (CRR) vs C (Black-Scholes)
Same quote, same inputs: European IVs should match; for American CRR IV <= BS IV by the early-exercise value. Agreement verifies the implementations, not the inputs.

```
                    rows  iv_gap_median_volpts  iv_gap_max_abs_volpts  price_gap_within_1hs  early_ex_mean  early_ex_max
ticker option_type                                                                                                      
SPY    call           58               -0.0043                 0.0674                0.7414          0.000        0.0000
       put            31               -0.0367                 0.0918                0.6129          0.014        0.0381
^SPX   call         1908                0.0054                 0.0843                0.9371          0.000        0.0000
       put          2211                0.0067                 0.4388                0.9643          0.000        0.0000
```

METHOD_DIVERGENCE (IV gap > 0.5 vol pts, wrong sign for American): 0 rows.

## 4. Spot / forward consistency per expiry
D: spot implied by put-call parity vs file spot. C: ATM put IV minus call IV. B: OTM call minus put IV at spot. Mismatch if |D gap| > 0.1% (C/B used where D has no estimate).

```
                          D_gap_pct  C_atm_gap_volpts  B_gap_volpts           C_check  fwd_mismatch        fwd_basis
ticker expiry     series                                                                                            
SPY    2026-12-14 PM            NaN               NaN           NaN      NOT_TESTABLE          True  D ticker median
       2026-12-15 PM            NaN               NaN           NaN      NOT_TESTABLE          True  D ticker median
       2026-12-16 PM            NaN               NaN           NaN      NOT_TESTABLE          True  D ticker median
       2026-12-17 PM            NaN               NaN           NaN      NOT_TESTABLE          True  D ticker median
       2026-12-18 PM            NaN               NaN           NaN      NOT_TESTABLE          True  D ticker median
       2026-12-21 PM          1.824           -24.135         24.18  FORWARD_MISMATCH          True   D chain parity
       2026-12-22 PM            NaN           -20.057         20.17      NOT_TESTABLE          True  D ticker median
       2026-12-23 PM          1.840           -20.848         20.96      NOT_TESTABLE          True   D chain parity
^SPX   2026-12-14 PM         -0.826            20.598        -20.64  FORWARD_MISMATCH          True   D chain parity
       2026-12-15 PM         -0.833            18.429        -18.46  FORWARD_MISMATCH          True   D chain parity
       2026-12-16 PM         -0.831            16.979        -17.03  FORWARD_MISMATCH          True   D chain parity
       2026-12-17 PM         -0.792            15.753        -15.78  FORWARD_MISMATCH          True   D chain parity
       2026-12-18 AM         -0.818            14.580        -14.63  FORWARD_MISMATCH          True   D chain parity
                  PM         -0.817            14.052        -14.03  FORWARD_MISMATCH          True   D chain parity
       2026-12-21 PM         -0.814            12.449        -12.47  FORWARD_MISMATCH          True   D chain parity
       2026-12-22 PM         -0.798            11.596        -11.62  FORWARD_MISMATCH          True   D chain parity
       2026-12-23 PM         -0.808            11.402        -11.43  FORWARD_MISMATCH          True   D chain parity
       2026-12-24 PM         -0.766            10.434        -10.46  FORWARD_MISMATCH          True   D chain parity
       2026-12-28 PM         -0.802             9.447         -9.45  FORWARD_MISMATCH          True   D chain parity
       2026-12-29 PM         -0.792             9.228         -9.23  FORWARD_MISMATCH          True   D chain parity
       2026-12-30 PM         -0.787             8.865         -8.86  FORWARD_MISMATCH          True   D chain parity
       2026-12-31 PM         -0.764             8.257         -8.27  FORWARD_MISMATCH          True   D chain parity
       2027-01-04 PM         -0.759             7.652         -7.65  FORWARD_MISMATCH          True   D chain parity
       2027-01-05 PM         -0.746             7.629         -7.63  FORWARD_MISMATCH          True   D chain parity
       2027-01-06 PM         -0.778             7.537         -7.54  FORWARD_MISMATCH          True   D chain parity
       2027-01-07 PM         -0.772             7.410         -7.38  FORWARD_MISMATCH          True   D chain parity
       2027-01-08 PM         -0.761             7.031         -7.03  FORWARD_MISMATCH          True   D chain parity
       2027-01-11 PM         -0.790             7.013         -6.98  FORWARD_MISMATCH          True   D chain parity
       2027-01-12 PM         -0.782             6.850         -6.82  FORWARD_MISMATCH          True   D chain parity
       2027-01-13 PM         -0.769             6.789         -6.76  FORWARD_MISMATCH          True   D chain parity
       2027-01-14 PM         -0.786             6.649         -6.62  FORWARD_MISMATCH          True   D chain parity
       2027-01-15 AM         -0.748             6.175         -6.22  FORWARD_MISMATCH          True   D chain parity
                  PM         -0.743             6.161         -6.16  FORWARD_MISMATCH          True   D chain parity
```

- **SPY**: D gap median +1.832% (range +1.824% to +1.840%), 8/8 chains flagged.
- **^SPX**: D gap median -0.787% (range -0.833% to -0.743%), 25/25 chains flagged.

Reading: a steady gap across all expiries points to a spot taken at a different moment from the quotes; a further step after an ex-dividend date points to the discrete dividend that the continuous yield does not model.

## 5. Top 20 priced rows to review (QUOTE_ARBITRAGE / MODELS_DISAGREE_WITH_QUOTE, largest model error)

```
                            category  strike     bid     ask  crr_model_price  bs_model_price  crr_err_hs  bs_err_hs d_overall d_failed_checks
id                                                                                                                                            
SPXW261217C07050000  QUOTE_ARBITRAGE  7050.0   75.20   75.80              NaN         105.186         NaN     98.953      FAIL          parity
SPXW270105C07050000  QUOTE_ARBITRAGE  7050.0  144.00  145.40              NaN         191.296         NaN     66.566      FAIL          parity
SPXW261217C07055000  QUOTE_ARBITRAGE  7055.0   72.80   73.40           73.200          93.017       0.334     66.392      FAIL          parity
SPXW270105C07060000  QUOTE_ARBITRAGE  7060.0  138.60  139.90          139.309         176.423       0.091     57.189      FAIL          parity
SPXW261224C07055000  QUOTE_ARBITRAGE  7055.0  106.30  107.30          106.950         134.956       0.299     56.311      FAIL          parity
SPXW261217P07045000  QUOTE_ARBITRAGE  7045.0  131.30  132.00              NaN         111.952         NaN    -56.279      FAIL          parity
SPXW261217C07060000  QUOTE_ARBITRAGE  7060.0   70.70   71.10           70.975          80.899       0.377     49.996      FAIL          parity
SPXW261222C07070000  QUOTE_ARBITRAGE  7070.0   88.50   89.40           89.026         105.602       0.169     37.004      FAIL          parity
SPXW261217C07065000  QUOTE_ARBITRAGE  7065.0   68.60   69.10           68.575          76.891      -1.098     32.165      FAIL          parity
SPY261223P00700000   QUOTE_ARBITRAGE   700.0    4.67    4.97              NaN           9.593         NaN     31.823      FAIL          convex
SPXW261217P07040000  QUOTE_ARBITRAGE  7040.0  128.70  129.40          129.049         119.190      -0.002    -28.171      FAIL          parity
SPXW261217P07035000  QUOTE_ARBITRAGE  7035.0  126.10  126.80          126.500         118.064       0.142    -23.960      FAIL          parity
SPXW270105C07100000  QUOTE_ARBITRAGE  7100.0  117.40  118.60          118.013         126.107       0.022     13.512      FAIL          parity
SPXW261221P07040000  QUOTE_ARBITRAGE  7040.0  142.00  143.30          144.225         136.867       2.423     -8.897      FAIL          convex
SPXW261218P07035000  QUOTE_ARBITRAGE  7035.0  132.70  133.30              NaN         130.834         NaN     -7.221      FAIL          convex
SPXW261215P07025000  QUOTE_ARBITRAGE  7025.0  101.40  101.80          100.550         100.532      -5.250     -5.341      FAIL          convex
SPXW261217P06985000  QUOTE_ARBITRAGE  6985.0  101.80  102.40          103.525         103.510       4.749      4.700      FAIL          convex
SPXW261215P06995000  QUOTE_ARBITRAGE  6995.0   87.00   87.50           86.099          86.082      -4.603     -4.673      FAIL          convex
SPXW261215P06935000  QUOTE_ARBITRAGE  6935.0   62.20   62.70           63.550          63.535       4.399      4.340      FAIL          convex
SPXW261216P06960000  QUOTE_ARBITRAGE  6960.0   81.60   82.20           83.109          83.210       4.030      4.365      FAIL          convex
```

## 6. Held back at Gate 1 (unresolved, not priced)

```
ticker              SPY  ^SPX   All
reason                             
RULE_IN_THE_MONEY   119  3131  3250
STATUS_ASK          589   155   744
STATUS_EXCLUDE     2774  1160  3934
STATUS_FLAG          71   488   559
All                3553  4934  8487
```

## 7. Flags (on top of the category)

```
                    rows
flags                   
PARITY_NOT_RUN      2072
C_SMILE_OUTLIER      103
AMERICAN_DIVIDEND     89
STALE_LAST_TRADE      68
D_OUTLIER_QUOTE       27
NEIGHBOUR_GAP_WIDE     7
```

## 8. Hand-check rows (verify against the source CSVs)

- **QUOTE_ARBITRAGE** `SPX261218P05325000`: Quote breaks no-arbitrage at bid/ask (parity)
  - evidence: D FAIL [parity] | B CRR PRICED, err +0.4 half-spreads | C BS LOO_INSIDE, err +0.4 half-spreads | IV CRR 0.7920 / BS 0.7905 | chain spot gap -0.82% (D chain parity) | D: monotone and slope-bounded vs 2 neighbour(s) ; middle: convex (K 5300/5325/5375, w=0.667, mid slack -0.0500) ; C-P band [1764.3000, 1773.9500] inconsistent with chain forward (theory 1666.8497, tol 1.4193) ; 0.0000 <= qu
  - action: Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: re-fetch it in a second snapshot or exclude it.
- **INPUT_FORWARD_MISMATCH** `SPXW261229C07390000`: ^SPX option quotes imply a spot -0.79% from the file spot: spot/forward input disagrees with the quotes, so IVs (put up, call down) and Greeks are biased
  - evidence: D WARN (warn: parity) | B CRR PRICED, err +0.2 half-spreads | C BS LOO_INSIDE, err +0.0 half-spreads | IV CRR 0.1567 / BS 0.1568 | chain spot gap -0.79% (D chain parity)
  - action: Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or parity-implied as a declared rule), or accept with IV/Greeks marked biased. Do not use IV/Greeks as-is.
- **HELD_BACK** `SPXO261216P06825000`: Not priced: STATUS_ASK: UNKNOWN_ROOT
  - evidence: A status ASK; codes UNKNOWN_ROOT | UNKNOWN_ROOT: root 'SPXO' of ticker '^SPX' has no product spec (not in the spec table, not a plain ticker's own root)
  - action: Human must supply/confirm the missing item (quote, contract root/series) before it can be priced.

## 9. Questions for the human (Gate 2)

1. **Spot/forward**: the option quotes imply a different spot from the file spot (SPY median +1.83%, 8/8 chains flagged, 83 rows; ^SPX median -0.79%, 25/25 chains flagged, 3978 rows; 4061 priced rows in total). Re-run Agent A with a re-fetched (or parity-implied, as a declared rule) spot and re-price, or accept these rows with 'IV/Greeks biased' as a limitation?
2. **Arbitrage-failing quotes** (147 rows): exclude them, or re-fetch a second snapshot and re-check with Agent D?
3. **Acceptance**: accept the 0 CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed output, with the limitations listed in each row?
4. **Held back** (8487 rows): accept them as unresolved, or change Gate 1 rules (e.g. --include-itm, which would also give D parity partners) and re-run?

## Limitations
- E combines evidence; it adds no new pricing or market data. Its categories are only as good as B, C and D.
- B and C share all inputs (spot, r, q, quotes), so their agreement cannot detect an input error; D's parity checks and the forward diagnostics are what expose input problems.
- Thresholds are judgement calls: model_tol_hs=2.0, fwd_gap_pct=0.1, iv_gap_volpts=0.5.
- Flat 13-week T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividends not modelled; one untimestamped Yahoo snapshot.

## Output files
- decision_table.csv: every contract (priced and held back) with category, finding, action, evidence, limitation, flags and the key B/C/D numbers
- reconcile_log.json: input paths and hashes, config, counts, integrity results
