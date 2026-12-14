# Agent C - Black-Scholes pricing of SPY_SPX_20261211T084423Z (pricing_2.py)

- Input: `approved_rows.csv` sha256 `96a0f1c29b625530...`, 4208 approved rows (all kept)
- Gate 1: --gate1-approved passed by agent after human approval (log says 'pending')
- Model: Black-Scholes-Merton, European exercise, continuous r and q from Agent A (r=4.1526%, q=1.0721%).

## 1. Calibration: implied volatility from each quote
```
iv_status  IV_SOLVED
ticker              
SPY               89
^SPX            4119
```
Calibration reproduces each quote by construction; it describes the smile, it is not evidence.
```
                                 n  iv_min  iv_median  iv_max  median_iv_width
ticker expiry     side                                                        
SPY    2026-12-14 call (K>=S)    2  0.3864     0.4663  0.5461           0.0133
       2026-12-15 call (K>=S)    4  0.3810     0.4387  0.4818           0.0129
       2026-12-16 call (K>=S)    3  0.4167     0.4339  0.4429           0.0141
       2026-12-17 call (K>=S)    6  0.3269     0.3940  0.4379           0.0135
       2026-12-18 put (K<=S)     2  0.1803     0.1824  0.1845           0.0096
       2026-12-21 call (K>=S)   24  0.2024     0.2546  0.3748           0.0145
                  put (K<=S)    10  0.1335     0.1775  0.2455           0.0084
       2026-12-22 call (K>=S)   17  0.2079     0.2601  0.3366           0.0145
                  put (K<=S)    11  0.1360     0.1698  0.3922           0.0087
       2026-12-23 call (K>=S)    2  0.2218     0.2801  0.3384           0.0320
                  put (K<=S)     8  0.1299     0.2134  0.2808           0.0090
^SPX   2026-12-14 call (K>=S)   79  0.1533     0.1738  0.2160           0.0024
                  put (K<=S)   102  0.3435     0.3555  0.6763           0.0022
       2026-12-15 call (K>=S)   91  0.1782     0.1840  0.2746           0.0024
                  put (K<=S)   103  0.3558     0.3671  0.8251           0.0019
       2026-12-16 call (K>=S)   60  0.1808     0.1903  0.2052           0.0025
                  put (K<=S)    72  0.3543     0.3762  0.9291           0.0020
       2026-12-17 call (K>=S)  103  0.1838     0.1913  0.2066           0.0019
                  put (K<=S)    98  0.3539     0.3811  1.0468           0.0019
       2026-12-18 call (K>=S)   98  0.1829     0.1913  0.2094           0.0023
                  put (K<=S)   261  0.3464     0.4457  1.0153           0.0037
       2026-12-21 call (K>=S)   98  0.1652     0.1735  0.1920           0.0023
                  put (K<=S)    87  0.3127     0.3373  0.8763           0.0025
       2026-12-22 call (K>=S)   99  0.1646     0.1744  0.1947           0.0023
                  put (K<=S)    83  0.3106     0.3381  0.8585           0.0025
       2026-12-23 call (K>=S)  100  0.1640     0.1757  0.1973           0.0022
                  put (K<=S)    87  0.3082     0.3396  0.9525           0.0025
       2026-12-24 call (K>=S)  105  0.1620     0.1750  0.1983           0.0023
                  put (K<=S)   117  0.3025     0.3467  0.9254           0.0024
       2026-12-28 call (K>=S)   84  0.1477     0.1658  0.1841           0.0019
                  put (K<=S)    63  0.2786     0.3192  0.8764           0.0021
       2026-12-29 call (K>=S)   83  0.1488     0.1670  0.1863           0.0019
                  put (K<=S)    61  0.2786     0.3260  0.9153           0.0023
       2026-12-30 call (K>=S)   79  0.1507     0.1698  0.1899           0.0018
                  put (K<=S)    60  0.2786     0.3293  0.8556           0.0022
       2026-12-31 call (K>=S)  141  0.1523     0.1636  0.1957           0.0023
                  put (K<=S)   296  0.2782     0.3710  0.8907           0.0027
       2027-01-04 call (K>=S)   65  0.1445     0.1615  0.1849           0.0018
                  put (K<=S)    57  0.2614     0.3153  0.8282           0.0022
       2027-01-05 call (K>=S)   61  0.1452     0.1625  0.1870           0.0019
                  put (K<=S)    55  0.2633     0.3172  0.8232           0.0021
       2027-01-06 call (K>=S)   64  0.1457     0.1641  0.1880           0.0018
                  put (K<=S)    54  0.2633     0.3189  0.8617           0.0021
       2027-01-07 call (K>=S)   58  0.1462     0.1638  0.1894           0.0019
                  put (K<=S)    48  0.2635     0.3325  0.8576           0.0022
       2027-01-08 call (K>=S)  105  0.1480     0.1680  0.1929           0.0017
                  put (K<=S)    94  0.2632     0.3044  0.8974           0.0020
       2027-01-11 call (K>=S)   48  0.1441     0.1670  0.1874           0.0017
                  put (K<=S)    49  0.2575     0.3254  0.8225           0.0020
       2027-01-12 call (K>=S)   46  0.1442     0.1668  0.1890           0.0017
                  put (K<=S)    49  0.2575     0.3253  0.9065           0.0020
       2027-01-13 call (K>=S)   39  0.1456     0.1690  0.1903           0.0017
                  put (K<=S)    40  0.2581     0.3203  0.8589           0.0022
       2027-01-14 call (K>=S)   22  0.1453     0.1655  0.1915           0.0018
                  put (K<=S)    30  0.2580     0.3221  0.7705           0.0021
       2027-01-15 call (K>=S)  180  0.1469     0.1549  0.1935           0.0023
                  put (K<=S)   245  0.2531     0.3387  0.8899           0.0023
```

## 2. Forward consistency (ATM put IV vs ATM call IV, per expiry)
Put-call parity implies equal call and put IVs at the same strike. A jump at the money means spot, rate or dividend do not match the quotes. Reported only: inputs are never changed here.
```
forward_check  FORWARD_MISMATCH  NOT_TESTABLE
ticker                                       
SPY                           1             7
^SPX                         25             0
```
```
ticker     expiry series  atm_put_strike  atm_call_strike  atm_put_iv  atm_call_iv  atm_iv_gap
   SPY 2026-12-21     PM           702.0            706.0      0.1335       0.3748     -0.2414
  ^SPX 2026-12-14     PM          7045.0           7050.0      0.3593       0.1533      0.2060
  ^SPX 2026-12-15     PM          7045.0           7050.0      0.3624       0.1782      0.1843
  ^SPX 2026-12-16     PM          7045.0           7055.0      0.3604       0.1906      0.1698
  ^SPX 2026-12-17     PM          7045.0           7050.0      0.3581       0.2005      0.1575
  ^SPX 2026-12-18     AM          7045.0           7055.0      0.3481       0.2023      0.1458
  ^SPX 2026-12-18     PM          7035.0           7050.0      0.3498       0.2093      0.1405
  ^SPX 2026-12-21     PM          7045.0           7050.0      0.3157       0.1912      0.1245
  ^SPX 2026-12-22     PM          7045.0           7050.0      0.3106       0.1947      0.1160
  ^SPX 2026-12-23     PM          7045.0           7050.0      0.3109       0.1969      0.1140
  ^SPX 2026-12-24     PM          7045.0           7050.0      0.3027       0.1983      0.1043
  ^SPX 2026-12-28     PM          7040.0           7050.0      0.2786       0.1841      0.0945
  ^SPX 2026-12-29     PM          7040.0           7050.0      0.2786       0.1863      0.0923
  ^SPX 2026-12-30     PM          7040.0           7050.0      0.2786       0.1899      0.0886
  ^SPX 2026-12-31     PM          7045.0           7050.0      0.2782       0.1957      0.0826
  ^SPX 2027-01-04     PM          7040.0           7050.0      0.2614       0.1849      0.0765
  ^SPX 2027-01-05     PM          7040.0           7050.0      0.2633       0.1870      0.0763
  ^SPX 2027-01-06     PM          7040.0           7050.0      0.2633       0.1880      0.0754
  ^SPX 2027-01-07     PM          7025.0           7050.0      0.2635       0.1894      0.0741
  ^SPX 2027-01-08     PM          7040.0           7050.0      0.2632       0.1929      0.0703
  ^SPX 2027-01-11     PM          7025.0           7050.0      0.2575       0.1874      0.0701
  ^SPX 2027-01-12     PM          7025.0           7050.0      0.2575       0.1890      0.0685
  ^SPX 2027-01-13     PM          7025.0           7050.0      0.2581       0.1903      0.0679
  ^SPX 2027-01-14     PM          7025.0           7050.0      0.2580       0.1915      0.0665
  ^SPX 2027-01-15     AM          7045.0           7065.0      0.2531       0.1914      0.0618
  ^SPX 2027-01-15     PM          7040.0           7050.0      0.2551       0.1935      0.0616
```
**Finding:** 26 expiries (SPY, ^SPX) fail. Their IVs and Greeks are biased; send back to Agent A / Gate 1 (spot timing or discrete dividend).

## 3. Out-of-sample: price from neighbouring strikes' volatility (own quote unused)
```
loo_status  LOO_BOUNDARY  LOO_EDGE  LOO_INSIDE  LOO_OUTSIDE  LOO_SPARSE  LOO_WITHIN_QUOTE_NOISE
ticker                                                                                         
SPY                    4        16          50            1          16                       2
^SPX                 139        50        3261           82         281                     306
```
```
        tested  inside_bidask  consistent_incl_noise  median_abs_err_half_spreads  median_abs_vol_err
ticker                                                                                               
SPY         53         0.9434                 0.9811                       0.1718              0.0012
^SPX      3649         0.8937                 0.9775                       0.2267              0.0003
```
inside_bidask: model price inside this contract's own bid/ask (strict). consistent_incl_noise: also counts IV gaps within the combined IV half-widths of the contract and its two neighbours, since the neighbours' mids are themselves uncertain by their spreads.

Smile outliers (IV > 1 vol point beyond tolerance away from both neighbours; removed from the neighbour pool so they do not fail their neighbours too): 103 rows, by ticker {'SPY': 5, '^SPX': 98}.

Largest out-of-sample misses (for Agent D / E):
```
     contractSymbol  strike_num  bid_num  ask_num  model_price_per_share  model_err_in_half_spreads  iv_mid  loo_vol  loo_vol_tolerance
SPXW261215P07025000      7025.0    101.4    101.8               100.5319                    -5.3407  0.3633   0.3598             0.0016
SPXW261217P06985000      6985.0    101.8    102.4               103.5101                     4.7003  0.3539   0.3578             0.0017
SPXW261215P06995000      6995.0     87.0     87.5                86.0818                    -4.6728  0.3608   0.3569             0.0018
SPXW261216P06960000      6960.0     81.6     82.2                83.2095                     4.3651  0.3543   0.3582             0.0018
SPXW261215P06935000      6935.0     62.2     62.7                63.5351                     4.3403  0.3558   0.3596             0.0018
SPXW261217P07010000      7010.0    113.0    113.6               114.5853                     4.2843  0.3541   0.3576             0.0017
SPXW261216P07010000      7010.0    104.4    105.0               103.5010                    -3.9967  0.3589   0.3554             0.0018
SPXW261215P07020000      7020.0     97.6     98.2                99.0821                     3.9405  0.3589   0.3627             0.0018
SPXW261214P06815000      6815.0     20.6     20.9                20.1892                    -3.7385  0.3515   0.3482             0.0021
SPXW261216P06840000      6840.0     46.3     46.7                45.7592                    -3.7039  0.3651   0.3624             0.0017
```

## Limitations
- 89 rows are American priced as European: BS is a lower bound. Approved rows are OTM, where the early-exercise premium is small; compare with Agent B's CRR price.
- Constant volatility per contract; flat 3M T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividend dates ignored.
- Out-of-sample test is local (nearest strikes only) and uses one untimestamped Yahoo snapshot; a pass means the quote fits its neighbours, not that it is a fair or tradable price.
- LOO_EDGE / LOO_SPARSE / LOO_BOUNDARY rows are untested, not failed.
- Yahoo quotes across strikes are not synchronised; part of LOO_OUTSIDE can be quote timing noise.

## Status meanings
- **IV_SOLVED**: IV found at bid, mid and ask (IV interval).
- **IV_PARTIAL**: IV found at mid; bid or ask is outside the European price range.
- **NO_IV**: Mid is outside the European price range for any volatility; no IV forced.
- **INPUT_ERROR**: A numeric input (S, K, T, r, q, quote) is missing or invalid.
- **LOO_INSIDE**: Price from neighbouring strikes' volatility lies inside this contract's bid/ask.
- **LOO_WITHIN_QUOTE_NOISE**: Outside this contract's bid/ask, but the IV gap is within the combined IV half-widths of this quote and its neighbours: consistent given spreads.
- **LOO_OUTSIDE**: Price from neighbouring strikes' volatility is outside bid/ask by more than quote noise: smile kink, stale/odd quote, or model limit. Agent D/E should look.
- **LOO_BOUNDARY**: Neighbours are a put and a call in an expiry whose ATM put/call IVs disagree (FORWARD_MISMATCH); interpolating across that jump is not evidence.
- **LOO_SPARSE**: Neighbouring strikes too far apart for a fair interpolation; not used as evidence.
- **LOO_EDGE**: No usable neighbour on one side (edge of strike grid); not extrapolated.
- **LOO_NA**: No own IV, so no out-of-sample test.
