# Agent B - CRR binomial pricing of SPY_SPX_20261214T161558Z

Input: `approved_rows.csv` (5237 rows, sha256 22ebf2dd3cd6...). Gate 1: passed (log state: pending, --gate1-approved: True).

Model: CRR tree, n=200 (check n=400), continuous dividend yield, exercise style per row (from Agent A). IV search [0.01, 5.0].

## Status counts
```
b_status  IV_ONLY  PRICED
ticker                   
SPY            40    1059
^SPX           92    4046
```
- **PRICED**: IV found and model price computed from neighbouring-strike vol (or approved vol).
- **IV_ONLY**: IV found, but no strike on one side in the same series: no neighbour vol, no model price.

## Headline: does each quote agree with its neighbours' vols?
Model price = CRR at the vol interpolated from the neighbouring strikes (own strike left out).
```
                    rows within_spread within_2_half_spreads  median_abs_err_half_spreads  median_abs_err_usd
ticker option_type                                                                                           
SPY    call          480         72.5%                 94.6%                         0.57              0.0050
       put           579         64.6%                 91.5%                         0.75              0.0058
^SPX   call         1726         83.5%                 97.1%                         0.37              0.0506
       put          2320         81.9%                 96.6%                         0.45              0.0626
```

Largest disagreements (error in half-spreads; candidates for Agent D / E):
```
                 id  strike   bid   ask  model_price  iv_mid  vol_neighbour  error_half_spreads
 SPY261218C00721000   721.0  1.41  1.41       1.4216  0.1790         0.1795                 inf
 SPY261216C00713000   713.0  2.70  2.71       2.6308  0.2061         0.2026            -14.8426
SPXW261218P07035000  7035.0 46.90 47.10      46.1236  0.2415         0.2384             -8.7640
SPXW261216C07215000  7215.0  6.80  6.90       6.4198  0.1931         0.1891             -8.6044
 SPY261216C00719000   719.0  0.94  0.95       0.9043  0.1926         0.1898             -8.1313
SPXW261217C07235000  7235.0  8.50  8.60       8.9546  0.1897         0.1923              8.0912
 SPY261216P00707000   707.0  4.25  4.26       4.2950  0.2306         0.2324              8.0064
SPXW261217C07110000  7110.0 50.20 50.40      49.6001  0.2185         0.2158             -6.9990
 SPY261216P00697000   697.0  1.64  1.65       1.6124  0.2607         0.2587             -6.5134
 SPY261216P00706000   706.0  3.94  3.96       3.8859  0.2364         0.2334             -6.4122
```

## Put/call IV gap at spot (data-consistency diagnostic)
OTM call IV minus OTM put IV at the strikes nearest spot. 8 of 33 expiry/series groups exceed 2 vol points. A large gap usually means the spot (or r, q) does not match the option quotes; Agent A's parity timing check covers European-style tickers only.
```
        count  mean   min   max
ticker                         
SPY      10.0 -3.99 -6.70 -1.31
^SPX     23.0 -0.13 -1.09  0.42
```
Flagged groups:
```
ticker     expiry series  put_strike  put_iv  call_strike  call_iv  gap_vol_pts
   SPY 2026-12-18     PM       708.0  0.2649        709.0   0.1980        -6.70
   SPY 2026-12-21     PM       708.0  0.2210        709.0   0.1660        -5.50
   SPY 2026-12-22     PM       708.0  0.2241        709.0   0.1677        -5.64
   SPY 2026-12-23     PM       705.0  0.2281        710.0   0.1694        -5.87
   SPY 2026-12-24     PM       708.0  0.2169        709.0   0.1703        -4.66
   SPY 2026-12-31     PM       708.0  0.2061        709.0   0.1703        -3.58
   SPY 2027-01-08     PM       708.0  0.1979        709.0   0.1725        -2.55
   SPY 2027-01-15     PM       705.0  0.2010        710.0   0.1767        -2.43
```

## Implied-vol snapshot (mid IV of the strike nearest spot, per expiry and series)
```
ticker     expiry series  rows  atm_strike  atm_iv  iv_min  iv_max  median_iv_band
   SPY 2026-12-16     PM    65       709.0  0.2154  0.1804  0.6190          0.0014
   SPY 2026-12-17     PM    78       709.0  0.2132  0.1774  0.7433          0.0022
   SPY 2026-12-18     PM    99       709.0  0.1980  0.1687  0.9152          0.0022
   SPY 2026-12-21     PM    96       709.0  0.1660  0.1413  0.6499          0.0028
   SPY 2026-12-22     PM    99       709.0  0.1677  0.1415  0.6326          0.0026
   SPY 2026-12-23     PM    24       710.0  0.1694  0.1434  0.3216          0.0023
   SPY 2026-12-24     PM   123       709.0  0.1703  0.1397  0.7338          0.0040
   SPY 2026-12-31     PM   234       709.0  0.1703  0.1344  0.6887          0.0017
   SPY 2027-01-08     PM   170       709.0  0.1725  0.1337  0.7528          0.0015
   SPY 2027-01-15     PM   111       710.0  0.1767  0.1356  0.9689          0.0017
  ^SPX 2026-12-16     PM   144      7090.0  0.2268  0.1815  0.7476          0.0027
  ^SPX 2026-12-17     PM   221      7090.0  0.2276  0.1804  0.8392          0.0020
  ^SPX 2026-12-18     AM   171      7090.0  0.2194  0.1779  0.8883          0.0041
  ^SPX 2026-12-18     PM   167      7075.0  0.2304  0.1833  0.9985          0.0034
  ^SPX 2026-12-21     PM   209      7090.0  0.1983  0.1525  0.8693          0.0013
  ^SPX 2026-12-22     PM   191      7090.0  0.1994  0.1514  0.8981          0.0015
  ^SPX 2026-12-23     PM   195      7090.0  0.2022  0.1511  0.8806          0.0014
  ^SPX 2026-12-24     PM   255      7090.0  0.1962  0.1489  0.8365          0.0014
  ^SPX 2026-12-28     PM   164      7090.0  0.1820  0.1344  0.6785          0.0011
  ^SPX 2026-12-29     PM   155      7090.0  0.1837  0.1355  0.8200          0.0012
  ^SPX 2026-12-30     PM   156      7090.0  0.1869  0.1373  0.7035          0.0011
  ^SPX 2026-12-31     PM   493      7090.0  0.1901  0.1408  0.8287          0.0019
  ^SPX 2027-01-04     PM   137      7090.0  0.1806  0.1334  0.7225          0.0011
  ^SPX 2027-01-05     PM   123      7090.0  0.1832  0.1345  0.7226          0.0011
  ^SPX 2027-01-06     PM   136      7090.0  0.1851  0.1359  0.7608          0.0011
  ^SPX 2027-01-07     PM   128      7090.0  0.1860  0.1368  0.7965          0.0011
  ^SPX 2027-01-08     PM   236      7090.0  0.1881  0.1388  0.8770          0.0010
  ^SPX 2027-01-11     PM   111      7090.0  0.1840  0.1346  0.7631          0.0010
  ^SPX 2027-01-12     PM   114      7090.0  0.1859  0.1358  0.7991          0.0011
  ^SPX 2027-01-13     PM    98      7090.0  0.1879  0.1378  0.7526          0.0011
  ^SPX 2027-01-14     PM    68      7100.0  0.1893  0.1382  0.7495          0.0011
  ^SPX 2027-01-15     AM   239      7105.0  0.1894  0.1390  0.8294          0.0016
  ^SPX 2027-01-15     PM   227      7090.0  0.1886  0.1394  0.8654          0.0010
```

## Early-exercise premium (American minus European at the same vol)
```
             count     mean      50%      max
option_type                                  
call         500.0  0.00000  0.00000  0.00000
put          599.0  0.00819  0.00119  0.11653
```

## Notes (information only)
- OUTSIDE_SPREAD: 1043 rows. model price at neighbour vol is outside bid-ask (candidate for Agent D/E).
- PUT_CALL_IV_GAP: 956 rows. this expiry's OTM put and call IVs nearest spot differ by more than put_call_gap_tol: quotes and spot/forward disagree (stale spot, r or q).
- TREE_NOT_CONVERGED: 39 rows. n vs 2n prices differ by more than half the bid-ask spread.
- EARLY_EXERCISE_MATERIAL: 22 rows. American minus European value (same vol) exceeds half the spread.
- NEIGHBOUR_GAP_WIDE: 8 rows. nearest neighbour strike is more than 5% of spot away; neighbour vol is weak.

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
