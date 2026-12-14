# Agent C - Black-Scholes pricing of SPY_SPX_20261214T161558Z (pricing_2.py)

- Input: `approved_rows.csv` sha256 `22ebf2dd3cd642d5...`, 5237 approved rows (all kept)
- Gate 1: --gate1-approved passed by agent after human approval (log says 'pending')
- Model: Black-Scholes-Merton, European exercise, continuous r and q from Agent A (r=4.1746%, q=1.0644%).

## 1. Calibration: implied volatility from each quote
```
iv_status  IV_SOLVED
ticker              
SPY             1099
^SPX            4138
```
Calibration reproduces each quote by construction; it describes the smile, it is not evidence.
```
                                 n  iv_min  iv_median  iv_max  median_iv_width
ticker expiry     side                                                        
SPY    2026-12-16 call (K>=S)   32  0.1803     0.1929  0.2228           0.0016
                  put (K<=S)    33  0.2290     0.2736  0.6177           0.0014
       2026-12-17 call (K>=S)   39  0.1772     0.1922  0.2245           0.0023
                  put (K<=S)    39  0.2301     0.2896  0.7414           0.0020
       2026-12-18 call (K>=S)   46  0.1686     0.1818  0.2213           0.0020
                  put (K<=S)    53  0.2617     0.3622  0.9114           0.0026
       2026-12-21 call (K>=S)   49  0.1413     0.1514  0.1780           0.0027
                  put (K<=S)    47  0.2216     0.2903  0.6486           0.0030
       2026-12-22 call (K>=S)   53  0.1414     0.1523  0.1785           0.0024
                  put (K<=S)    46  0.2230     0.2845  0.6306           0.0029
       2026-12-23 call (K>=S)   12  0.1434     0.1553  0.1794           0.0026
                  put (K<=S)    12  0.2285     0.2655  0.3211           0.0019
       2026-12-24 call (K>=S)   64  0.1396     0.1541  0.1858           0.0036
                  put (K<=S)    59  0.2177     0.3230  0.7310           0.0044
       2026-12-31 call (K>=S)   85  0.1343     0.1493  0.1846           0.0019
                  put (K<=S)   149  0.2071     0.3154  0.6872           0.0016
       2027-01-08 call (K>=S)   94  0.1336     0.1461  0.1851           0.0015
                  put (K<=S)    76  0.1992     0.3535  0.7511           0.0016
       2027-01-15 call (K>=S)   26  0.1355     0.1526  0.1888           0.0013
                  put (K<=S)    85  0.2026     0.5313  0.9658           0.0021
^SPX   2026-12-16 call (K>=S)   50  0.1812     0.1962  0.2624           0.0021
                  put (K<=S)    94  0.2262     0.3256  0.7455           0.0027
       2026-12-17 call (K>=S)   87  0.1803     0.1961  0.2717           0.0023
                  put (K<=S)   134  0.2267     0.3161  0.8365           0.0020
       2026-12-18 call (K>=S)   98  0.1777     0.1957  0.2884           0.0026
                  put (K<=S)   240  0.2193     0.4046  0.9954           0.0041
       2026-12-21 call (K>=S)   95  0.1524     0.1645  0.2311           0.0016
                  put (K<=S)   114  0.1982     0.2503  0.8666           0.0012
       2026-12-22 call (K>=S)   89  0.1511     0.1631  0.2232           0.0016
                  put (K<=S)   102  0.1993     0.2506  0.8949           0.0014
       2026-12-23 call (K>=S)   92  0.1509     0.1637  0.1981           0.0015
                  put (K<=S)   103  0.2021     0.2522  0.8769           0.0014
       2026-12-24 call (K>=S)  114  0.1485     0.1662  0.2403           0.0015
                  put (K<=S)   141  0.1961     0.2635  0.8329           0.0013
       2026-12-28 call (K>=S)   79  0.1343     0.1518  0.1808           0.0011
                  put (K<=S)    85  0.1819     0.2252  0.6769           0.0011
       2026-12-29 call (K>=S)   78  0.1354     0.1533  0.1826           0.0011
                  put (K<=S)    77  0.1836     0.2279  0.8165           0.0013
       2026-12-30 call (K>=S)   77  0.1372     0.1565  0.1862           0.0011
                  put (K<=S)    79  0.1868     0.2359  0.7018           0.0011
       2026-12-31 call (K>=S)  190  0.1405     0.1612  0.2566           0.0022
                  put (K<=S)   303  0.1900     0.3144  0.8262           0.0018
       2027-01-04 call (K>=S)   61  0.1333     0.1494  0.1811           0.0010
                  put (K<=S)    76  0.1805     0.2276  0.7202           0.0012
       2027-01-05 call (K>=S)   61  0.1342     0.1503  0.1827           0.0010
                  put (K<=S)    62  0.1831     0.2433  0.7204           0.0011
       2027-01-06 call (K>=S)   63  0.1355     0.1522  0.1846           0.0011
                  put (K<=S)    73  0.1849     0.2402  0.7577           0.0012
       2027-01-07 call (K>=S)   63  0.1367     0.1531  0.1858           0.0010
                  put (K<=S)    65  0.1858     0.2524  0.7944           0.0012
       2027-01-08 call (K>=S)  113  0.1386     0.1604  0.2017           0.0009
                  put (K<=S)   123  0.1879     0.2457  0.8743           0.0010
       2027-01-11 call (K>=S)   48  0.1345     0.1588  0.1842           0.0010
                  put (K<=S)    63  0.1839     0.2615  0.7607           0.0012
       2027-01-12 call (K>=S)   49  0.1357     0.1597  0.1860           0.0010
                  put (K<=S)    65  0.1857     0.2585  0.7964           0.0012
       2027-01-13 call (K>=S)   40  0.1375     0.1627  0.1876           0.0010
                  put (K<=S)    58  0.1877     0.2620  0.7508           0.0012
       2027-01-14 call (K>=S)   22  0.1380     0.1539  0.1893           0.0009
                  put (K<=S)    46  0.1899     0.2508  0.7468           0.0011
       2027-01-15 call (K>=S)  203  0.1388     0.1506  0.2024           0.0015
                  put (K<=S)   263  0.1884     0.2840  0.8617           0.0014
```

## 2. Forward consistency (ATM put IV vs ATM call IV, per expiry)
Put-call parity implies equal call and put IVs at the same strike. A jump at the money means spot, rate or dividend do not match the quotes. Reported only: inputs are never changed here.
```
forward_check  FORWARD_MISMATCH  OK
ticker                             
SPY                           8   2
^SPX                          0  23
```
```
ticker     expiry series  atm_put_strike  atm_call_strike  atm_put_iv  atm_call_iv  atm_iv_gap
   SPY 2026-12-18     PM           708.0            709.0      0.2654       0.1980      0.0674
   SPY 2026-12-21     PM           708.0            709.0      0.2216       0.1660      0.0556
   SPY 2026-12-22     PM           708.0            709.0      0.2248       0.1677      0.0571
   SPY 2026-12-23     PM           705.0            710.0      0.2285       0.1696      0.0589
   SPY 2026-12-24     PM           708.0            709.0      0.2177       0.1703      0.0474
   SPY 2026-12-31     PM           708.0            709.0      0.2071       0.1703      0.0368
   SPY 2027-01-08     PM           708.0            709.0      0.1992       0.1724      0.0268
   SPY 2027-01-15     PM           705.0            710.0      0.2026       0.1768      0.0258
```
**Finding:** 8 expiries (SPY) fail. Their IVs and Greeks are biased; send back to Agent A / Gate 1 (spot timing or discrete dividend).

## 3. Out-of-sample: price from neighbouring strikes' volatility (own quote unused)
```
loo_status  LOO_BOUNDARY  LOO_EDGE  LOO_INSIDE  LOO_OUTSIDE  LOO_SPARSE  LOO_WITHIN_QUOTE_NOISE
ticker                                                                                         
SPY                   27        20         732           60          13                     247
^SPX                   0        46        3210          129         218                     535
```
```
        tested  inside_bidask  consistent_incl_noise  median_abs_err_half_spreads  median_abs_vol_err
ticker                                                                                               
SPY       1039         0.7045                 0.9423                       0.6273              0.0006
^SPX      3874         0.8286                 0.9667                       0.3888              0.0003
```
inside_bidask: model price inside this contract's own bid/ask (strict). consistent_incl_noise: also counts IV gaps within the combined IV half-widths of the contract and its two neighbours, since the neighbours' mids are themselves uncertain by their spreads.

Smile outliers (IV > 1 vol point beyond tolerance away from both neighbours; removed from the neighbour pool so they do not fail their neighbours too): 13 rows, by ticker {'SPY': 13, '^SPX': 0}.

Largest out-of-sample misses (for Agent D / E):
```
     contractSymbol  strike_num  bid_num  ask_num  model_price_per_share  model_err_in_half_spreads  iv_mid  loo_vol  loo_vol_tolerance
SPXW261216P07090000      7090.0    48.00    48.10                46.4181                   -32.6370  0.2268   0.2194             0.0009
 SPY261216C00709000       709.0     4.57     4.58                 4.6618                    17.3561  0.2155   0.2195             0.0006
 SPY261216C00713000       713.0     2.70     2.71                 2.6322                   -14.5558  0.2062   0.2027             0.0005
 SPY261217P00708000       708.0     5.70     5.73                 5.5007                   -14.2899  0.2301   0.2220             0.0013
 SPY261216P00708000       708.0     4.67     4.69                 4.5531                   -12.6873  0.2290   0.2232             0.0007
 SPY261217C00709000       709.0     5.50     5.54                 5.7150                     9.7487  0.2133   0.2206             0.0014
 SPY261216P00707000       707.0     4.25     4.26                 4.3004                     9.0781  0.2308   0.2329             0.0007
SPXW261216C07215000      7215.0     6.80     6.90                 6.4060                    -8.8796  0.1929   0.1890             0.0011
SPXW261217C07095000      7095.0    57.30    57.60                58.7567                     8.7113  0.2187   0.2236             0.0011
SPXW261217C07235000      7235.0     8.50     8.60                 8.9687                     8.3740  0.1894   0.1923             0.0010
```

## Limitations
- 1099 rows are American priced as European: BS is a lower bound. Approved rows are OTM, where the early-exercise premium is small; compare with Agent B's CRR price.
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
