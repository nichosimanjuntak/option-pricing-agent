# Agent B - CRR binomial pricing of SPY_SPX_20261215T041608Z

Input: `approved_rows.csv` (4513 rows, sha256 4a9bb994b1a6...). Gate 1: passed (log state: pending, --gate1-approved: True).

Model: CRR tree, n=200 (check n=400), continuous dividend yield, exercise style per row (from Agent A). IV search [0.01, 5.0].

## Status counts
```
b_status  IV_ONLY  PRICED
ticker                   
SPY            36     885
^SPX           88    3504
```
- **PRICED**: IV found and model price computed from neighbouring-strike vol (or approved vol).
- **IV_ONLY**: IV found, but no strike on one side in the same series: no neighbour vol, no model price.

## Headline: does each quote agree with its neighbours' vols?
Model price = CRR at the vol interpolated from the neighbouring strikes (own strike left out).
```
                    rows within_spread within_2_half_spreads  median_abs_err_half_spreads  median_abs_err_usd
ticker option_type                                                                                           
SPY    call          425         97.4%                 99.8%                         0.19              0.0039
       put           460         96.7%                100.0%                         0.24              0.0033
^SPX   call         1648         98.8%                100.0%                         0.17              0.0489
       put          1856         99.2%                100.0%                         0.21              0.0490
```

Largest disagreements (error in half-spreads; candidates for Agent D / E):
```
                 id  strike   bid   ask  model_price  iv_mid  vol_neighbour  error_half_spreads
 SPY261223C00745000   745.0  0.04  0.05       0.0554  0.1728         0.1776              2.0734
SPXW261230P05000000  5000.0  0.95  1.05       0.9078  0.6163         0.6102             -1.8440
SPXW270114C07700000  7700.0  2.10  2.35       2.4530  0.1571         0.1594              1.8240
SPXW270104P05000000  5000.0  1.40  1.50       1.3611  0.5597         0.5561             -1.7776
 SPY261231C00727000   727.0  1.83  1.86       1.8191  0.1727         0.1720             -1.7288
 SPY261223C00735000   735.0  0.16  0.18       0.1871  0.1700         0.1727              1.7094
 SPY261231C00700000   700.0 11.86 12.00      11.8127  0.2131         0.2111             -1.6750
SPXW261217C07015000  7015.0 73.30 73.70      73.1903  0.3635         0.3622             -1.5486
 SPY261231C00710000   710.0  6.88  7.02       6.8432  0.1977         0.1958             -1.5250
SPXW261218C07085000  7085.0 48.80 49.30      48.6733  0.3178         0.3163             -1.5069
```

## Put/call IV gap at spot (data-consistency diagnostic)
OTM call IV minus OTM put IV at the strikes nearest spot. 23 of 31 expiry/series groups exceed 2 vol points. A large gap usually means the spot (or r, q) does not match the option quotes; Agent A's parity timing check covers European-style tickers only.
```
        count  mean   min    max
ticker                          
SPY       9.0  0.72 -1.18   7.30
^SPX     22.0  9.52  5.88  20.18
```
Flagged groups:
```
ticker     expiry series  put_strike  put_iv  call_strike  call_iv  gap_vol_pts
   SPY 2026-12-17     PM       697.0  0.2472        698.0   0.3202         7.30
  ^SPX 2026-12-17     PM      6980.0  0.1823       6985.0   0.3840        20.18
  ^SPX 2026-12-18     AM      6975.0  0.1834       6990.0   0.3623        17.89
  ^SPX 2026-12-18     PM      6980.0  0.1919       6985.0   0.3705        17.86
  ^SPX 2026-12-21     PM      6980.0  0.1699       6985.0   0.2985        12.86
  ^SPX 2026-12-22     PM      6980.0  0.1759       6990.0   0.2956        11.98
  ^SPX 2026-12-23     PM      6980.0  0.1812       7000.0   0.2885        10.73
  ^SPX 2026-12-24     PM      6980.0  0.1779       6985.0   0.2911        11.33
  ^SPX 2026-12-28     PM      6980.0  0.1655       6990.0   0.2557         9.03
  ^SPX 2026-12-29     PM      6980.0  0.1696       6990.0   0.2565         8.69
  ^SPX 2026-12-30     PM      6980.0  0.1728       6985.0   0.2594         8.66
  ^SPX 2026-12-31     PM      6980.0  0.1766       6985.0   0.2644         8.78
  ^SPX 2027-01-04     PM      6980.0  0.1693       6990.0   0.2439         7.46
  ^SPX 2027-01-05     PM      6980.0  0.1718       6990.0   0.2450         7.32
  ^SPX 2027-01-06     PM      6980.0  0.1741       7000.0   0.2425         6.84
  ^SPX 2027-01-07     PM      6975.0  0.1772       7000.0   0.2429         6.57
  ^SPX 2027-01-08     PM      6980.0  0.1783       6990.0   0.2478         6.95
  ^SPX 2027-01-11     PM      6975.0  0.1759       7000.0   0.2368         6.09
  ^SPX 2027-01-12     PM      6975.0  0.1779       7000.0   0.2376         5.97
  ^SPX 2027-01-13     PM      6975.0  0.1794       7000.0   0.2392         5.98
  ^SPX 2027-01-14     PM      6975.0  0.1810       7000.0   0.2399         5.89
  ^SPX 2027-01-15     AM      6980.0  0.1790       6985.0   0.2441         6.52
  ^SPX 2027-01-15     PM      6970.0  0.1819       7005.0   0.2406         5.88
```

## Implied-vol snapshot (mid IV of the strike nearest spot, per expiry and series)
```
ticker     expiry series  rows  atm_strike  atm_iv  iv_min  iv_max  median_iv_band
   SPY 2026-12-17     PM    58       697.0  0.2472  0.2269  0.7521          0.0051
   SPY 2026-12-18     PM    85       697.0  0.2780  0.2115  0.9561          0.0056
   SPY 2026-12-21     PM    83       697.0  0.2342  0.1711  0.6698          0.0041
   SPY 2026-12-22     PM    84       697.0  0.2353  0.1692  0.6488          0.0036
   SPY 2026-12-23     PM    21       695.0  0.2393  0.1700  0.3239          0.0039
   SPY 2026-12-24     PM   110       697.0  0.2315  0.1668  0.7346          0.0059
   SPY 2026-12-31     PM   220       697.0  0.2154  0.1548  0.6997          0.0028
   SPY 2027-01-08     PM   158       697.0  0.2084  0.1498  0.7595          0.0026
   SPY 2027-01-15     PM   102       695.0  0.2091  0.1494  0.9796          0.0024
  ^SPX 2026-12-17     PM   183      6985.0  0.3840  0.1823  0.6787          0.0026
  ^SPX 2026-12-18     AM   151      6990.0  0.3623  0.1834  0.7775          0.0056
  ^SPX 2026-12-18     PM   143      6985.0  0.3705  0.1919  0.8845          0.0036
  ^SPX 2026-12-21     PM   186      6985.0  0.2985  0.1699  0.7474          0.0019
  ^SPX 2026-12-22     PM   170      6980.0  0.1759  0.1759  0.7174          0.0018
  ^SPX 2026-12-23     PM   174      6980.0  0.1812  0.1812  0.6943          0.0024
  ^SPX 2026-12-24     PM   221      6985.0  0.2911  0.1779  0.7163          0.0023
  ^SPX 2026-12-28     PM   156      6980.0  0.1655  0.1591  0.6705          0.0019
  ^SPX 2026-12-29     PM   147      6980.0  0.1696  0.1603  0.6621          0.0019
  ^SPX 2026-12-30     PM   146      6985.0  0.2594  0.1624  0.6996          0.0019
  ^SPX 2026-12-31     PM   421      6985.0  0.2644  0.1663  0.8653          0.0022
  ^SPX 2027-01-04     PM   131      6980.0  0.1693  0.1554  0.6763          0.0017
  ^SPX 2027-01-05     PM   114      6980.0  0.1718  0.1563  0.7151          0.0017
  ^SPX 2027-01-06     PM   127      6980.0  0.1741  0.1565  0.7551          0.0017
  ^SPX 2027-01-07     PM   122      6975.0  0.1772  0.1572  0.7067          0.0017
  ^SPX 2027-01-08     PM   213      6980.0  0.1783  0.1593  0.7867          0.0017
  ^SPX 2027-01-11     PM   109      6975.0  0.1759  0.1545  0.7149          0.0017
  ^SPX 2027-01-12     PM   103      6975.0  0.1779  0.1549  0.7523          0.0017
  ^SPX 2027-01-13     PM    92      6975.0  0.1794  0.1563  0.7457          0.0016
  ^SPX 2027-01-14     PM    65      6975.0  0.1810  0.1571  0.7445          0.0016
  ^SPX 2027-01-15     AM   215      6985.0  0.2441  0.1569  0.7308          0.0025
  ^SPX 2027-01-15     PM   203      6970.0  0.1819  0.1582  0.7367          0.0016
```

## Early-exercise premium (American minus European at the same vol)
```
             count    mean      50%      max
option_type                                 
call         443.0  0.0000  0.00000  0.00000
put          478.0  0.0083  0.00118  0.11632
```

## Notes (information only)
- PUT_CALL_IV_GAP: 3650 rows. this expiry's OTM put and call IVs nearest spot differ by more than put_call_gap_tol: quotes and spot/forward disagree (stale spot, r or q).
- OUTSIDE_SPREAD: 60 rows. model price at neighbour vol is outside bid-ask (candidate for Agent D/E).
- EARLY_EXERCISE_MATERIAL: 4 rows. American minus European value (same vol) exceeds half the spread.
- NEIGHBOUR_GAP_WIDE: 2 rows. nearest neighbour strike is more than 5% of spot away; neighbour vol is weak.
- TREE_NOT_CONVERGED: 1 rows. n vs 2n prices differ by more than half the bid-ask spread.

## Limitations (carry to Agent E)
- iv_mid reproduces each row's own mid by construction: calibration, not validation (slide limitation 4).
- model_price uses vols from neighbouring strikes of the same snapshot: a consistency check across strikes, not out-of-sample evidence. Agent C (Black-Scholes) and Agent D (parity/convexity) supply the independent checks.
- Exercise style is written down per row from Agent A's product rule (plain equity/ETF tickers american, listed cash-settled indices european); it is an assumption, not retrieved per contract.
- Dividends are a continuous trailing yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX). Discrete ex-dividend dates are not modelled; with out-of-the-money rows only, the effect on early exercise is small but not zero.
- Yahoo quotes across strikes are not simultaneous: errors vs neighbour vol alternate in sign from strike to strike and do not shrink with more tree steps (tested n=200 vs 1000), so they are quote noise, not tree error. within_spread is therefore a strict test; within_2_half_spreads is also reported.
- Flat 13-week T-bill rate for all expiries; constant volatility inside each tree.
- Yahoo bid/ask carry no timestamp; quotes are treated as of retrieval time (Agent A checked European spot alignment with put-call parity; American-style tickers are not covered).

## Output columns (key ones)
- `iv_mid`, `iv_bid`, `iv_ask`: CRR implied vols from the quotes (calibration).
- `vol_neighbour`, `model_price`, `model_vs_quote`, `error_half_spreads`: non-circular check.
- `euro_price_same_vol`, `early_ex_premium`: for comparison with Agent C (Black-Scholes, European).
- `tree_delta`, `tree_gamma`, `conv_diff`: tree diagnostics.
- `b_status`, `b_reason`, `b_notes`: per-row outcome for Agent E.
