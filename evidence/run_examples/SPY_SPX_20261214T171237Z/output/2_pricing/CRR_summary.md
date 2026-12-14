# Agent B - CRR binomial pricing of SPY_SPX_20261214T171237Z

Input: `approved_rows.csv` (4902 rows, sha256 8320f99e0be3...). Gate 1: passed (log state: pending, --gate1-approved: True).

Model: CRR tree, n=200 (check n=400), continuous dividend yield, exercise style per row (from Agent A). IV search [0.01, 5.0].

## Status counts
```
b_status  IV_ONLY  PRICED
ticker                   
SPY            40     961
^SPX           92    3809
```
- **PRICED**: IV found and model price computed from neighbouring-strike vol (or approved vol).
- **IV_ONLY**: IV found, but no strike on one side in the same series: no neighbour vol, no model price.

## Headline: does each quote agree with its neighbours' vols?
Model price = CRR at the vol interpolated from the neighbouring strikes (own strike left out).
```
                    rows within_spread within_2_half_spreads  median_abs_err_half_spreads  median_abs_err_usd
ticker option_type                                                                                           
SPY    call          430         82.6%                 96.5%                         0.41              0.0062
       put           531         76.5%                 94.7%                         0.49              0.0075
^SPX   call         1683         91.4%                 98.8%                         0.28              0.0626
       put          2126         81.9%                 94.8%                         0.37              0.0760
```

Largest disagreements (error in half-spreads; candidates for Agent D / E):
```
                 id  strike   bid   ask  model_price  iv_mid  vol_neighbour  error_half_spreads
 SPY261216P00690000   690.0  1.73  1.74       1.6336  0.2889         0.2824            -20.2766
 SPY261216P00691000   691.0  1.79  1.80       1.8575  0.2788         0.2828             12.5062
 SPY261216P00693000   693.0  2.25  2.27       2.1797  0.2785         0.2739             -8.0276
SPXW261216P06970000  6970.0 29.40 29.70      28.5753  0.2714         0.2663             -6.4979
SPXW261221P06995000  6995.0 64.40 64.80      63.3509  0.2217         0.2185             -6.2453
SPXW261216P06965000  6965.0 27.20 27.50      28.2750  0.2680         0.2729              6.1669
 SPY261218P00700000   700.0  6.84  6.88       6.7367  0.2785         0.2743             -6.1649
 SPY270115C00750000   750.0  1.05  1.06       1.0833  0.1457         0.1466              5.6507
SPXW261216C07100000  7100.0 25.90 26.10      26.5509  0.2303         0.2331              5.5090
SPXW261217P06980000  6980.0 42.20 42.60      41.2998  0.2648         0.2603             -5.5011
```

## Put/call IV gap at spot (data-consistency diagnostic)
OTM call IV minus OTM put IV at the strikes nearest spot. 6 of 33 expiry/series groups exceed 2 vol points. A large gap usually means the spot (or r, q) does not match the option quotes; Agent A's parity timing check covers European-style tickers only.
```
        count  mean   min   max
ticker                         
SPY      10.0 -2.23 -4.06  1.36
^SPX     23.0  0.27 -0.79  0.92
```
Flagged groups:
```
ticker     expiry series  put_strike  put_iv  call_strike  call_iv  gap_vol_pts
   SPY 2026-12-18     PM       702.0  0.2739        703.0   0.2333        -4.06
   SPY 2026-12-21     PM       702.0  0.2311        703.0   0.1921        -3.90
   SPY 2026-12-22     PM       702.0  0.2327        703.0   0.1950        -3.76
   SPY 2026-12-23     PM       700.0  0.2371        705.0   0.1973        -3.98
   SPY 2026-12-24     PM       702.0  0.2289        703.0   0.1956        -3.33
   SPY 2026-12-31     PM       702.0  0.2152        703.0   0.1897        -2.55
```

## Implied-vol snapshot (mid IV of the strike nearest spot, per expiry and series)
```
ticker     expiry series  rows  atm_strike  atm_iv  iv_min  iv_max  median_iv_band
   SPY 2026-12-16     PM    60       703.0  0.2548  0.1947  0.6600          0.0019
   SPY 2026-12-17     PM    70       703.0  0.2544  0.1891  0.7802          0.0030
   SPY 2026-12-18     PM    95       703.0  0.2333  0.1818  0.9525          0.0035
   SPY 2026-12-21     PM    86       703.0  0.1921  0.1510  0.6619          0.0056
   SPY 2026-12-22     PM    88       703.0  0.1950  0.1496  0.6331          0.0057
   SPY 2026-12-23     PM    22       705.0  0.1973  0.1524  0.3237          0.0047
   SPY 2026-12-24     PM   108       703.0  0.1956  0.1487  0.7327          0.0065
   SPY 2026-12-31     PM   213       703.0  0.1897  0.1419  0.7017          0.0031
   SPY 2027-01-08     PM   155       703.0  0.1908  0.1404  0.7619          0.0027
   SPY 2027-01-15     PM   104       705.0  0.1907  0.1424  0.9798          0.0024
  ^SPX 2026-12-16     PM   135      7035.0  0.2542  0.1913  0.7257          0.0027
  ^SPX 2026-12-17     PM   205      7040.0  0.2489  0.1871  0.9166          0.0023
  ^SPX 2026-12-18     AM   163      7040.0  0.2457  0.1869  0.8110          0.0061
  ^SPX 2026-12-18     PM   154      7035.0  0.2465  0.1914  0.9203          0.0037
  ^SPX 2026-12-21     PM   193      7040.0  0.2144  0.1580  0.8566          0.0016
  ^SPX 2026-12-22     PM   182      7040.0  0.2177  0.1578  0.8862          0.0023
  ^SPX 2026-12-23     PM   183      7035.0  0.2147  0.1572  0.8201          0.0022
  ^SPX 2026-12-24     PM   233      7040.0  0.2190  0.1543  0.7879          0.0021
  ^SPX 2026-12-28     PM   159      7040.0  0.1955  0.1386  0.6390          0.0018
  ^SPX 2026-12-29     PM   148      7040.0  0.1999  0.1407  0.6769          0.0018
  ^SPX 2026-12-30     PM   149      7045.0  0.2029  0.1424  0.7122          0.0019
  ^SPX 2026-12-31     PM   453      7040.0  0.2100  0.1466  0.8292          0.0026
  ^SPX 2027-01-04     PM   130      7040.0  0.1972  0.1379  0.7341          0.0017
  ^SPX 2027-01-05     PM   116      7030.0  0.1953  0.1402  0.7274          0.0019
  ^SPX 2027-01-06     PM   129      7030.0  0.1980  0.1405  0.7247          0.0019
  ^SPX 2027-01-07     PM   122      7040.0  0.2004  0.1421  0.7644          0.0018
  ^SPX 2027-01-08     PM   229      7040.0  0.2034  0.1441  0.8471          0.0016
  ^SPX 2027-01-11     PM   110      7040.0  0.1977  0.1404  0.7680          0.0018
  ^SPX 2027-01-12     PM   110      7030.0  0.1968  0.1414  0.8071          0.0018
  ^SPX 2027-01-13     PM    92      7040.0  0.2010  0.1428  0.7237          0.0017
  ^SPX 2027-01-14     PM    66      7030.0  0.1994  0.1432  0.7575          0.0016
  ^SPX 2027-01-15     AM   226      7045.0  0.2040  0.1446  0.8374          0.0024
  ^SPX 2027-01-15     PM   214      7040.0  0.2050  0.1452  0.8782          0.0018
```

## Early-exercise premium (American minus European at the same vol)
```
             count     mean      50%      max
option_type                                  
call         450.0  0.00000  0.00000  0.00000
put          551.0  0.00825  0.00121  0.11784
```

## Notes (information only)
- OUTSIDE_SPREAD: 728 rows. model price at neighbour vol is outside bid-ask (candidate for Agent D/E).
- PUT_CALL_IV_GAP: 612 rows. this expiry's OTM put and call IVs nearest spot differ by more than put_call_gap_tol: quotes and spot/forward disagree (stale spot, r or q).
- TREE_NOT_CONVERGED: 10 rows. n vs 2n prices differ by more than half the bid-ask spread.
- NEIGHBOUR_GAP_WIDE: 6 rows. nearest neighbour strike is more than 5% of spot away; neighbour vol is weak.
- EARLY_EXERCISE_MATERIAL: 3 rows. American minus European value (same vol) exceeds half the spread.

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
