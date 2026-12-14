# Agent C - Black-Scholes pricing of SPY_SPX_20261214T171237Z (pricing_2.py)

- Input: `approved_rows.csv` sha256 `8320f99e0be35638...`, 4902 approved rows (all kept)
- Gate 1: --gate1-approved passed by agent after human approval (log says 'pending')
- Model: Black-Scholes-Merton, European exercise, continuous r and q from Agent A (r=4.1746%, q=1.0730%).

## 1. Calibration: implied volatility from each quote
```
iv_status  IV_SOLVED
ticker              
SPY             1001
^SPX            3901
```
Calibration reproduces each quote by construction; it describes the smile, it is not evidence.
```
                                 n  iv_min  iv_median  iv_max  median_iv_width
ticker expiry     side                                                        
SPY    2026-12-16 call (K>=S)   31  0.1941     0.2131  0.2547           0.0018
                  put (K<=S)    29  0.2418     0.3159  0.6584           0.0019
       2026-12-17 call (K>=S)   36  0.1890     0.2095  0.2543           0.0025
                  put (K<=S)    34  0.2425     0.3472  0.7783           0.0036
       2026-12-18 call (K>=S)   46  0.1815     0.2002  0.2331           0.0028
                  put (K<=S)    49  0.2742     0.4345  0.9483           0.0048
       2026-12-21 call (K>=S)   45  0.1509     0.1646  0.1931           0.0049
                  put (K<=S)    41  0.2319     0.3284  0.6607           0.0069
       2026-12-22 call (K>=S)   48  0.1495     0.1635  0.1949           0.0053
                  put (K<=S)    40  0.2334     0.3193  0.6319           0.0060
       2026-12-23 call (K>=S)   11  0.1520     0.1643  0.1975           0.0041
                  put (K<=S)    11  0.2378     0.2748  0.3236           0.0054
       2026-12-24 call (K>=S)   55  0.1484     0.1638  0.1970           0.0051
                  put (K<=S)    53  0.2282     0.3618  0.7310           0.0074
       2026-12-31 call (K>=S)   70  0.1416     0.1563  0.1895           0.0030
                  put (K<=S)   143  0.2157     0.3244  0.7002           0.0031
       2027-01-08 call (K>=S)   85  0.1401     0.1517  0.1907           0.0025
                  put (K<=S)    70  0.2082     0.3846  0.7590           0.0030
       2027-01-15 call (K>=S)   23  0.1422     0.1572  0.1976           0.0019
                  put (K<=S)    81  0.2096     0.5257  0.9768           0.0027
^SPX   2026-12-16 call (K>=S)   52  0.1911     0.2153  0.3044           0.0033
                  put (K<=S)    83  0.2500     0.3415  0.7235           0.0025
       2026-12-17 call (K>=S)   81  0.1868     0.2075  0.2582           0.0019
                  put (K<=S)   124  0.2461     0.3301  0.9117           0.0024
       2026-12-18 call (K>=S)   89  0.1868     0.2068  0.2481           0.0033
                  put (K<=S)   228  0.2409     0.4131  0.9166           0.0054
       2026-12-21 call (K>=S)   90  0.1577     0.1740  0.2483           0.0018
                  put (K<=S)   103  0.2123     0.2617  0.8540           0.0015
       2026-12-22 call (K>=S)   89  0.1573     0.1750  0.2396           0.0025
                  put (K<=S)    93  0.2136     0.2641  0.8832           0.0021
       2026-12-23 call (K>=S)   92  0.1570     0.1746  0.2170           0.0025
                  put (K<=S)    91  0.2147     0.2641  0.8173           0.0021
       2026-12-24 call (K>=S)  103  0.1541     0.1731  0.2188           0.0021
                  put (K<=S)   130  0.2098     0.2780  0.7861           0.0021
       2026-12-28 call (K>=S)   85  0.1385     0.1630  0.1969           0.0018
                  put (K<=S)    74  0.1928     0.2359  0.6373           0.0019
       2026-12-29 call (K>=S)   82  0.1406     0.1646  0.1997           0.0019
                  put (K<=S)    66  0.1969     0.2401  0.6755           0.0018
       2026-12-30 call (K>=S)   79  0.1423     0.1667  0.2029           0.0019
                  put (K<=S)    70  0.2001     0.2482  0.7094           0.0019
       2026-12-31 call (K>=S)  161  0.1464     0.1658  0.2863           0.0021
                  put (K<=S)   292  0.2016     0.3242  0.8261           0.0029
       2027-01-04 call (K>=S)   61  0.1375     0.1608  0.1970           0.0016
                  put (K<=S)    69  0.1932     0.2455  0.7323           0.0018
       2027-01-05 call (K>=S)   61  0.1398     0.1604  0.1968           0.0018
                  put (K<=S)    55  0.1953     0.2619  0.7257           0.0020
       2027-01-06 call (K>=S)   63  0.1404     0.1608  0.1986           0.0018
                  put (K<=S)    66  0.1975     0.2537  0.7214           0.0020
       2027-01-07 call (K>=S)   63  0.1419     0.1637  0.2002           0.0018
                  put (K<=S)    59  0.1985     0.2645  0.7624           0.0020
       2027-01-08 call (K>=S)  118  0.1440     0.1678  0.2032           0.0016
                  put (K<=S)   111  0.1990     0.2575  0.8446           0.0016
       2027-01-11 call (K>=S)   54  0.1402     0.1679  0.1974           0.0017
                  put (K<=S)    56  0.1964     0.2788  0.7662           0.0020
       2027-01-12 call (K>=S)   52  0.1412     0.1689  0.1986           0.0018
                  put (K<=S)    58  0.1968     0.2758  0.8046           0.0019
       2027-01-13 call (K>=S)   42  0.1425     0.1701  0.2008           0.0016
                  put (K<=S)    50  0.1994     0.2776  0.7217           0.0018
       2027-01-14 call (K>=S)   24  0.1429     0.1645  0.2017           0.0018
                  put (K<=S)    42  0.1994     0.2634  0.7558           0.0016
       2027-01-15 call (K>=S)  188  0.1445     0.1559  0.2048           0.0021
                  put (K<=S)   252  0.1983     0.2944  0.8758           0.0022
```

## 2. Forward consistency (ATM put IV vs ATM call IV, per expiry)
Put-call parity implies equal call and put IVs at the same strike. A jump at the money means spot, rate or dividend do not match the quotes. Reported only: inputs are never changed here.
```
forward_check  FORWARD_MISMATCH  OK
ticker                             
SPY                           6   4
^SPX                          0  23
```
```
ticker     expiry series  atm_put_strike  atm_call_strike  atm_put_iv  atm_call_iv  atm_iv_gap
   SPY 2026-12-18     PM           702.0            703.0      0.2745       0.2331      0.0414
   SPY 2026-12-21     PM           702.0            703.0      0.2319       0.1920      0.0399
   SPY 2026-12-22     PM           702.0            703.0      0.2334       0.1949      0.0386
   SPY 2026-12-23     PM           700.0            705.0      0.2378       0.1975      0.0404
   SPY 2026-12-24     PM           702.0            703.0      0.2298       0.1954      0.0343
   SPY 2026-12-31     PM           702.0            703.0      0.2163       0.1895      0.0268
```
**Finding:** 6 expiries (SPY) fail. Their IVs and Greeks are biased; send back to Agent A / Gate 1 (spot timing or discrete dividend).

## 3. Out-of-sample: price from neighbouring strikes' volatility (own quote unused)
```
loo_status  LOO_BOUNDARY  LOO_EDGE  LOO_INSIDE  LOO_OUTSIDE  LOO_SPARSE  LOO_WITHIN_QUOTE_NOISE
ticker                                                                                         
SPY                   14        20         764           42          19                     142
^SPX                   0        46        3130          152         206                     367
```
```
        tested  inside_bidask  consistent_incl_noise  median_abs_err_half_spreads  median_abs_vol_err
ticker                                                                                               
SPY        948         0.8059                 0.9557                       0.4082              0.0007
^SPX      3649         0.8578                 0.9583                       0.3237              0.0004
```
inside_bidask: model price inside this contract's own bid/ask (strict). consistent_incl_noise: also counts IV gaps within the combined IV half-widths of the contract and its two neighbours, since the neighbours' mids are themselves uncertain by their spreads.

Smile outliers (IV > 1 vol point beyond tolerance away from both neighbours; removed from the neighbour pool so they do not fail their neighbours too): 4 rows, by ticker {'SPY': 4, '^SPX': 0}.

Largest out-of-sample misses (for Agent D / E):
```
     contractSymbol  strike_num  bid_num  ask_num  model_price_per_share  model_err_in_half_spreads  iv_mid  loo_vol  loo_vol_tolerance
 SPY261216P00690000       690.0     1.73     1.74                 1.6424                   -18.5269  0.2889   0.2827             0.0007
 SPY261216P00691000       691.0     1.79     1.80                 1.8521                    11.4157  0.2791   0.2828             0.0008
 SPY261216P00702000       702.0     4.72     4.75                 4.9052                    11.3476  0.2418   0.2498             0.0016
 SPY261216C00703000       703.0     5.46     5.50                 5.3169                    -8.1545  0.2547   0.2471             0.0015
 SPY261216P00693000       693.0     2.25     2.27                 2.1786                    -8.1448  0.2788   0.2741             0.0010
SPXW270115P07035000      7035.0   153.00   154.10               157.6957                     7.5377  0.1989   0.2039             0.0014
 SPY270108C00703000       703.0    14.61    14.78                15.3014                     7.1346  0.1907   0.1989             0.0028
 SPY261217P00702000       702.0     5.79     5.84                 5.9930                     7.1185  0.2425   0.2494             0.0025
SPXW261216P07035000      7035.0    51.70    52.00                50.8174                    -6.8841  0.2544   0.2496             0.0016
SPXW261216P06970000      6970.0    29.40    29.70                28.5496                    -6.6691  0.2717   0.2665             0.0017
```

## Limitations
- 1001 rows are American priced as European: BS is a lower bound. Approved rows are OTM, where the early-exercise premium is small; compare with Agent B's CRR price.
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
