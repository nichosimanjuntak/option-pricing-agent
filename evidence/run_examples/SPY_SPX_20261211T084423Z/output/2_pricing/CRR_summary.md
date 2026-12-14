# Agent B - CRR binomial pricing of SPY_SPX_20261211T084423Z

Input: `approved_rows.csv` (4208 rows, sha256 96a0f1c29b62...). Gate 1: passed (log state: pending, --gate1-approved: True).

Model: CRR tree, n=200 (check n=400), continuous dividend yield, exercise style per row (from Agent A). IV search [0.01, 5.0].

## Status counts
```
b_status  IV_ONLY  PRICED
ticker                   
SPY            22      67
^SPX          100    4019
```
- **PRICED**: IV found and model price computed from neighbouring-strike vol (or approved vol).
- **IV_ONLY**: IV found, but no strike on one side in the same series: no neighbour vol, no model price.

## Headline: does each quote agree with its neighbours' vols?
Model price = CRR at the vol interpolated from the neighbouring strikes (own strike left out).
```
                    rows within_spread within_2_half_spreads  median_abs_err_half_spreads  median_abs_err_usd
ticker option_type                                                                                           
SPY    call           44         95.5%                 97.7%                         0.16              0.0472
       put            23         91.3%                 95.7%                         0.13              0.0214
^SPX   call         1858         97.8%                 99.8%                         0.17              0.0499
       put          2161         81.3%                 95.6%                         0.38              0.1179
```

Largest disagreements (error in half-spreads; candidates for Agent D / E):
```
                 id  strike   bid   ask  model_price  iv_mid  vol_neighbour  error_half_spreads
SPXW261215P07025000  7025.0 101.4 101.8     100.5501  0.3628         0.3594             -5.2496
SPXW261217P06985000  6985.0 101.8 102.4     103.5247  0.3536         0.3575              4.7490
SPXW261215P06995000  6995.0  87.0  87.5      86.0992  0.3605         0.3567             -4.6033
SPXW261215P06935000  6935.0  62.2  62.7      63.5498  0.3558         0.3596              4.3993
SPXW261217P07010000  7010.0 113.0 113.6     114.6004  0.3539         0.3574              4.3346
SPXW261216P07010000  7010.0 104.4 105.0     103.4734  0.3589         0.3553             -4.0887
SPXW261216P06960000  6960.0  81.6  82.2      83.1091  0.3547         0.3583              4.0303
SPXW261215P07020000  7020.0  97.6  98.2      99.0995  0.3586         0.3624              3.9983
SPXW261217P06750000  6750.0  37.3  37.7      36.7234  0.3789         0.3757             -3.8832
SPXW261214P06815000  6815.0  20.6  20.9      20.1730  0.3516         0.3484             -3.8463
```

## Put/call IV gap at spot (data-consistency diagnostic)
OTM call IV minus OTM put IV at the strikes nearest spot. 28 of 28 expiry/series groups exceed 2 vol points. A large gap usually means the spot (or r, q) does not match the option quotes; Agent A's parity timing check covers European-style tickers only.
```
        count   mean    min    max
ticker                            
SPY       3.0  21.77  20.17  24.18
^SPX     25.0 -10.37 -20.64  -6.16
```
Flagged groups:
```
ticker     expiry series  put_strike  put_iv  call_strike  call_iv  gap_vol_pts
   SPY 2026-12-21     PM       702.0  0.1326        706.0   0.3744        24.18
   SPY 2026-12-22     PM       702.0  0.1351        710.0   0.3367        20.17
   SPY 2026-12-23     PM       700.0  0.1291        710.0   0.3387        20.96
  ^SPX 2026-12-14     PM      7045.0  0.3596       7050.0   0.1532       -20.64
  ^SPX 2026-12-15     PM      7045.0  0.3628       7050.0   0.1781       -18.46
  ^SPX 2026-12-16     PM      7045.0  0.3607       7055.0   0.1904       -17.03
  ^SPX 2026-12-17     PM      7045.0  0.3584       7050.0   0.2006       -15.78
  ^SPX 2026-12-18     AM      7045.0  0.3484       7055.0   0.2021       -14.63
  ^SPX 2026-12-18     PM      7035.0  0.3497       7050.0   0.2094       -14.03
  ^SPX 2026-12-21     PM      7045.0  0.3160       7050.0   0.1913       -12.47
  ^SPX 2026-12-22     PM      7045.0  0.3110       7050.0   0.1948       -11.62
  ^SPX 2026-12-23     PM      7045.0  0.3112       7050.0   0.1969       -11.43
  ^SPX 2026-12-24     PM      7045.0  0.3030       7050.0   0.1984       -10.46
  ^SPX 2026-12-28     PM      7040.0  0.2786       7050.0   0.1842        -9.45
  ^SPX 2026-12-29     PM      7040.0  0.2787       7050.0   0.1864        -9.23
  ^SPX 2026-12-30     PM      7040.0  0.2786       7050.0   0.1900        -8.86
  ^SPX 2026-12-31     PM      7045.0  0.2785       7050.0   0.1958        -8.27
  ^SPX 2027-01-04     PM      7040.0  0.2615       7050.0   0.1850        -7.65
  ^SPX 2027-01-05     PM      7040.0  0.2634       7050.0   0.1871        -7.63
  ^SPX 2027-01-06     PM      7040.0  0.2634       7050.0   0.1881        -7.54
  ^SPX 2027-01-07     PM      7025.0  0.2633       7050.0   0.1895        -7.38
  ^SPX 2027-01-08     PM      7040.0  0.2633       7050.0   0.1930        -7.03
  ^SPX 2027-01-11     PM      7025.0  0.2573       7050.0   0.1875        -6.98
  ^SPX 2027-01-12     PM      7025.0  0.2573       7050.0   0.1891        -6.82
  ^SPX 2027-01-13     PM      7025.0  0.2579       7050.0   0.1904        -6.76
  ^SPX 2027-01-14     PM      7025.0  0.2578       7050.0   0.1916        -6.62
  ^SPX 2027-01-15     AM      7045.0  0.2534       7065.0   0.1912        -6.22
  ^SPX 2027-01-15     PM      7040.0  0.2553       7050.0   0.1937        -6.16
```

## Implied-vol snapshot (mid IV of the strike nearest spot, per expiry and series)
```
ticker     expiry series  rows  atm_strike  atm_iv  iv_min  iv_max  median_iv_band
   SPY 2026-12-14     PM     2       706.0  0.5454  0.3865  0.5454          0.0132
   SPY 2026-12-15     PM     4       709.0  0.4823  0.3813  0.4823          0.0130
   SPY 2026-12-16     PM     3       711.0  0.4425  0.4170  0.4425          0.0141
   SPY 2026-12-17     PM     6       709.0  0.4382  0.3267  0.4382          0.0133
   SPY 2026-12-18     PM     2       694.0  0.1799  0.1799  0.1844          0.0096
   SPY 2026-12-21     PM    34       702.0  0.1326  0.1326  0.3744          0.0122
   SPY 2026-12-22     PM    28       702.0  0.1351  0.1351  0.3926          0.0109
   SPY 2026-12-23     PM    10       700.0  0.1291  0.1291  0.3387          0.0094
  ^SPX 2026-12-14     PM   181      7045.0  0.3596  0.1532  0.6781          0.0023
  ^SPX 2026-12-15     PM   194      7045.0  0.3628  0.1781  0.8270          0.0020
  ^SPX 2026-12-16     PM   132      7045.0  0.3607  0.1809  0.9326          0.0020
  ^SPX 2026-12-17     PM   201      7045.0  0.3584  0.1840  1.0496          0.0019
  ^SPX 2026-12-18     AM   197      7045.0  0.3484  0.1831  0.9999          0.0034
  ^SPX 2026-12-18     PM   162      7050.0  0.2094  0.1867  1.0178          0.0026
  ^SPX 2026-12-21     PM   185      7045.0  0.3160  0.1653  0.8791          0.0024
  ^SPX 2026-12-22     PM   182      7045.0  0.3110  0.1647  0.8606          0.0024
  ^SPX 2026-12-23     PM   187      7045.0  0.3112  0.1641  0.9550          0.0024
  ^SPX 2026-12-24     PM   222      7045.0  0.3030  0.1623  0.9275          0.0024
  ^SPX 2026-12-28     PM   147      7050.0  0.1842  0.1478  0.8792          0.0020
  ^SPX 2026-12-29     PM   144      7050.0  0.1864  0.1489  0.9192          0.0021
  ^SPX 2026-12-30     PM   139      7050.0  0.1900  0.1508  0.8584          0.0020
  ^SPX 2026-12-31     PM   437      7045.0  0.2785  0.1525  0.8929          0.0027
  ^SPX 2027-01-04     PM   122      7050.0  0.1850  0.1447  0.8305          0.0020
  ^SPX 2027-01-05     PM   116      7050.0  0.1871  0.1454  0.8268          0.0020
  ^SPX 2027-01-06     PM   118      7050.0  0.1881  0.1459  0.8637          0.0019
  ^SPX 2027-01-07     PM   106      7050.0  0.1895  0.1463  0.8610          0.0021
  ^SPX 2027-01-08     PM   199      7050.0  0.1930  0.1481  0.8994          0.0018
  ^SPX 2027-01-11     PM    97      7050.0  0.1875  0.1443  0.8242          0.0018
  ^SPX 2027-01-12     PM    95      7050.0  0.1891  0.1446  0.9086          0.0019
  ^SPX 2027-01-13     PM    79      7050.0  0.1904  0.1458  0.8611          0.0019
  ^SPX 2027-01-14     PM    52      7050.0  0.1916  0.1457  0.7718          0.0019
  ^SPX 2027-01-15     AM   220      7045.0  0.2534  0.1471  0.8723          0.0024
  ^SPX 2027-01-15     PM   205      7050.0  0.1937  0.1470  0.8939          0.0022
```

## Early-exercise premium (American minus European at the same vol)
```
             count     mean      50%      max
option_type                                  
call          58.0  0.00000  0.00000  0.00000
put           31.0  0.01405  0.01022  0.03809
```

## Notes (information only)
- PUT_CALL_IV_GAP: 4191 rows. this expiry's OTM put and call IVs nearest spot differ by more than put_call_gap_tol: quotes and spot/forward disagree (stale spot, r or q).
- OUTSIDE_SPREAD: 450 rows. model price at neighbour vol is outside bid-ask (candidate for Agent D/E).
- NEIGHBOUR_GAP_WIDE: 7 rows. nearest neighbour strike is more than 5% of spot away; neighbour vol is weak.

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
