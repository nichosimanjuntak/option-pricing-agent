# Agent C - Black-Scholes pricing of SPY_SPX_20261215T041608Z (pricing_2.py)

- Input: `approved_rows.csv` sha256 `4a9bb994b1a6e10a...`, 4513 approved rows (all kept)
- Gate 1: --gate1-approved passed by agent after human approval (log says 'pending')
- Model: Black-Scholes-Merton, European exercise, continuous r and q from Agent A (r=4.1746%, q=1.0814%).

## 1. Calibration: implied volatility from each quote
```
iv_status  IV_SOLVED
ticker              
SPY              921
^SPX            3592
```
Calibration reproduces each quote by construction; it describes the smile, it is not evidence.
```
                                 n  iv_min  iv_median  iv_max  median_iv_width
ticker expiry     side                                                        
SPY    2026-12-17 call (K>=S)   32  0.2267     0.2666  0.3204           0.0047
                  put (K<=S)    26  0.2476     0.3720  0.7495           0.0056
       2026-12-18 call (K>=S)   43  0.2113     0.2310  0.2889           0.0047
                  put (K<=S)    42  0.2784     0.4800  0.9526           0.0069
       2026-12-21 call (K>=S)   47  0.1709     0.1879  0.2318           0.0038
                  put (K<=S)    36  0.2348     0.3644  0.6687           0.0044
       2026-12-22 call (K>=S)   49  0.1688     0.1845  0.2316           0.0034
                  put (K<=S)    35  0.2358     0.3522  0.6473           0.0041
       2026-12-23 call (K>=S)   11  0.1697     0.1896  0.2276           0.0032
                  put (K<=S)    10  0.2401     0.2777  0.3235           0.0045
       2026-12-24 call (K>=S)   62  0.1665     0.1857  0.2287           0.0060
                  put (K<=S)    48  0.2322     0.3959  0.7330           0.0061
       2026-12-31 call (K>=S)   82  0.1545     0.1733  0.2160           0.0030
                  put (K<=S)   138  0.2164     0.3270  0.6983           0.0026
       2027-01-08 call (K>=S)   93  0.1497     0.1640  0.2098           0.0024
                  put (K<=S)    65  0.2096     0.4074  0.7568           0.0027
       2027-01-15 call (K>=S)   24  0.1492     0.1656  0.2086           0.0019
                  put (K<=S)    78  0.2108     0.5224  0.9765           0.0023
^SPX   2026-12-17 call (K>=S)   76  0.2307     0.2747  0.3836           0.0021
                  put (K<=S)   107  0.1824     0.3058  0.6771           0.0032
       2026-12-18 call (K>=S)   82  0.2230     0.2689  0.3701           0.0032
                  put (K<=S)   212  0.1837     0.4096  0.8812           0.0057
       2026-12-21 call (K>=S)   95  0.1843     0.2188  0.2981           0.0019
                  put (K<=S)    91  0.1699     0.2443  0.7456           0.0018
       2026-12-22 call (K>=S)   91  0.1808     0.2173  0.2956           0.0018
                  put (K<=S)    79  0.1759     0.2482  0.7143           0.0017
       2026-12-23 call (K>=S)   96  0.1818     0.2091  0.2888           0.0024
                  put (K<=S)    78  0.1812     0.2491  0.6929           0.0022
       2026-12-24 call (K>=S)  103  0.1795     0.2079  0.2908           0.0023
                  put (K<=S)   118  0.1779     0.2662  0.7141           0.0023
       2026-12-28 call (K>=S)   91  0.1588     0.1932  0.2557           0.0019
                  put (K<=S)    65  0.1655     0.2213  0.6689           0.0018
       2026-12-29 call (K>=S)   87  0.1600     0.1936  0.2564           0.0019
                  put (K<=S)    60  0.1696     0.2279  0.6593           0.0018
       2026-12-30 call (K>=S)   85  0.1622     0.1941  0.2591           0.0019
                  put (K<=S)    61  0.1728     0.2405  0.6978           0.0018
       2026-12-31 call (K>=S)  141  0.1660     0.1878  0.2641           0.0020
                  put (K<=S)   280  0.1766     0.3139  0.8622           0.0024
       2027-01-04 call (K>=S)   69  0.1551     0.1850  0.2438           0.0018
                  put (K<=S)    62  0.1693     0.2362  0.6744           0.0017
       2027-01-05 call (K>=S)   65  0.1562     0.1843  0.2449           0.0017
                  put (K<=S)    49  0.1717     0.2570  0.7134           0.0017
       2027-01-06 call (K>=S)   66  0.1563     0.1850  0.2426           0.0017
                  put (K<=S)    61  0.1740     0.2499  0.7519           0.0017
       2027-01-07 call (K>=S)   67  0.1570     0.1871  0.2431           0.0017
                  put (K<=S)    55  0.1773     0.2513  0.7036           0.0017
       2027-01-08 call (K>=S)  114  0.1591     0.1904  0.2476           0.0017
                  put (K<=S)    99  0.1782     0.2475  0.7830           0.0016
       2027-01-11 call (K>=S)   58  0.1542     0.1920  0.2369           0.0017
                  put (K<=S)    51  0.1759     0.2692  0.7117           0.0017
       2027-01-12 call (K>=S)   52  0.1547     0.1892  0.2377           0.0017
                  put (K<=S)    51  0.1780     0.2698  0.7505           0.0017
       2027-01-13 call (K>=S)   44  0.1562     0.1905  0.2394           0.0016
                  put (K<=S)    48  0.1795     0.2690  0.7435           0.0017
       2027-01-14 call (K>=S)   28  0.1568     0.1862  0.2400           0.0016
                  put (K<=S)    37  0.1810     0.2597  0.7415           0.0017
       2027-01-15 call (K>=S)  182  0.1566     0.1716  0.2439           0.0019
                  put (K<=S)   236  0.1789     0.2835  0.7345           0.0020
```

## 2. Forward consistency (ATM put IV vs ATM call IV, per expiry)
Put-call parity implies equal call and put IVs at the same strike. A jump at the money means spot, rate or dividend do not match the quotes. Reported only: inputs are never changed here.
```
forward_check  FORWARD_MISMATCH  OK
ticker                             
SPY                           1   8
^SPX                         22   0
```
```
ticker     expiry series  atm_put_strike  atm_call_strike  atm_put_iv  atm_call_iv  atm_iv_gap
   SPY 2026-12-17     PM           697.0            698.0      0.2476       0.3204     -0.0727
  ^SPX 2026-12-17     PM          6980.0           6985.0      0.1824       0.3836     -0.2012
  ^SPX 2026-12-18     AM          6975.0           6990.0      0.1837       0.3624     -0.1787
  ^SPX 2026-12-18     PM          6980.0           6985.0      0.1920       0.3701     -0.1781
  ^SPX 2026-12-21     PM          6980.0           6985.0      0.1699       0.2981     -0.1282
  ^SPX 2026-12-22     PM          6980.0           6990.0      0.1759       0.2956     -0.1197
  ^SPX 2026-12-23     PM          6980.0           7000.0      0.1812       0.2888     -0.1076
  ^SPX 2026-12-24     PM          6980.0           6985.0      0.1779       0.2908     -0.1129
  ^SPX 2026-12-28     PM          6980.0           6990.0      0.1655       0.2557     -0.0902
  ^SPX 2026-12-29     PM          6980.0           6990.0      0.1696       0.2564     -0.0868
  ^SPX 2026-12-30     PM          6980.0           6985.0      0.1728       0.2591     -0.0863
  ^SPX 2026-12-31     PM          6980.0           6985.0      0.1766       0.2641     -0.0875
  ^SPX 2027-01-04     PM          6980.0           6990.0      0.1693       0.2438     -0.0745
  ^SPX 2027-01-05     PM          6980.0           6990.0      0.1717       0.2449     -0.0732
  ^SPX 2027-01-06     PM          6980.0           7000.0      0.1740       0.2426     -0.0686
  ^SPX 2027-01-07     PM          6975.0           7000.0      0.1773       0.2431     -0.0657
  ^SPX 2027-01-08     PM          6980.0           6990.0      0.1782       0.2476     -0.0694
  ^SPX 2027-01-11     PM          6975.0           7000.0      0.1759       0.2369     -0.0610
  ^SPX 2027-01-12     PM          6975.0           7000.0      0.1780       0.2377     -0.0597
  ^SPX 2027-01-13     PM          6975.0           7000.0      0.1795       0.2394     -0.0599
  ^SPX 2027-01-14     PM          6975.0           7000.0      0.1810       0.2400     -0.0590
  ^SPX 2027-01-15     AM          6980.0           6985.0      0.1789       0.2439     -0.0650
  ^SPX 2027-01-15     PM          6970.0           7005.0      0.1820       0.2408     -0.0588
```
**Finding:** 23 expiries (SPY, ^SPX) fail. Their IVs and Greeks are biased; send back to Agent A / Gate 1 (spot timing or discrete dividend).

## 3. Out-of-sample: price from neighbouring strikes' volatility (own quote unused)
```
loo_status  LOO_BOUNDARY  LOO_EDGE  LOO_INSIDE  LOO_OUTSIDE  LOO_SPARSE  LOO_WITHIN_QUOTE_NOISE
ticker                                                                                         
SPY                    6        18         858            2          19                      18
^SPX                 118        44        3238            0         182                      10
```
```
        tested  inside_bidask  consistent_incl_noise  median_abs_err_half_spreads  median_abs_vol_err
ticker                                                                                               
SPY        878         0.9772                 0.9977                       0.1521              0.0003
^SPX      3248         0.9969                 1.0000                       0.1630              0.0002
```
inside_bidask: model price inside this contract's own bid/ask (strict). consistent_incl_noise: also counts IV gaps within the combined IV half-widths of the contract and its two neighbours, since the neighbours' mids are themselves uncertain by their spreads.

Smile outliers (IV > 1 vol point beyond tolerance away from both neighbours; removed from the neighbour pool so they do not fail their neighbours too): 79 rows, by ticker {'SPY': 4, '^SPX': 75}.

Largest out-of-sample misses (for Agent D / E):
```
    contractSymbol  strike_num  bid_num  ask_num  model_price_per_share  model_err_in_half_spreads  iv_mid  loo_vol  loo_vol_tolerance
SPY270115C00700000       700.0    16.66    16.84                16.5478                    -2.2463  0.2086   0.2061             0.0024
SPY270115P00695000       695.0    15.07    15.23                15.3210                     2.1381  0.2108   0.2129             0.0020
```

## Limitations
- 921 rows are American priced as European: BS is a lower bound. Approved rows are OTM, where the early-exercise premium is small; compare with Agent B's CRR price.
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
