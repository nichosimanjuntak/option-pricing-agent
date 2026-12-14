# Agent D independent no-arbitrage checks: SPY_SPX_20261211T084423Z

_checks.py v1.0.0. Inputs: approved_rows.csv (rows judged) and the usable rows of validated_inputs.csv (reference legs only). Agent B and C outputs are not read._

## Overall result per approved row
```
overall_result  FAIL  PASS  WARN   All
ticker                                
SPY                6    71    12    89
^SPX             141  1830  2148  4119
All              147  1901  2160  4208
```

## Status by check
```
   check  PASS  WARN  FAIL   NA
  bounds  4208     0     0    0
monotone  4208     0     0    0
  convex  3844   335    27    2
  parity    39  1977   120 2072
```

## Status by check and ticker
**bounds**
```
bounds_status  PASS
ticker             
SPY              89
^SPX           4119
```
**monotone**
```
monotone_status  PASS
ticker               
SPY                89
^SPX             4119
```
**convex**
```
convex_status  FAIL  NA  PASS  WARN
ticker                             
SPY               1   2    82     4
^SPX             26   0  3762   331
```
**parity**
```
parity_status  FAIL    NA  PASS  WARN
ticker                               
SPY               5    75     0     9
^SPX            115  1997    39  1968
```

## Failures (147 rows)
Executable at bid/ask beyond tolerance. Most severe first (up to 25):
- `SPXW261215P06995000` [convex]: middle: butterfly credit 0.6000 at bid/ask (K 6990/6995/7000, w=0.500)
- `SPXW261216P07010000` [convex]: middle: butterfly credit 0.5667 at bid/ask (K 7000/7010/7015, w=0.333)
- `SPXW261214P07040000` [convex]: middle: butterfly credit 0.5667 at bid/ask (K 7030/7040/7045, w=0.333)
- `SPXW261215P07025000` [convex]: middle: butterfly credit 0.5500 at bid/ask (K 7020/7025/7030, w=0.500)
- `SPXW261217P06820000` [convex]: middle: butterfly credit 0.3333 at bid/ask (K 6810/6820/6825, w=0.333)
- `SPXW261216P06840000` [convex]: middle: butterfly credit 0.2667 at bid/ask (K 6830/6840/6845, w=0.333)
- `SPXW261214P07035000` [convex]: middle: butterfly credit 0.2333 at bid/ask (K 7030/7035/7045, w=0.667)
- `SPXW261214P06815000` [convex]: middle: butterfly credit 0.2000 at bid/ask (K 6810/6815/6820, w=0.500)
- `SPXW261217P06750000` [convex]: middle: butterfly credit 0.2000 at bid/ask (K 6740/6750/6760, w=0.500)
- `SPXW261221P06770000` [convex]: middle: butterfly credit 0.2000 at bid/ask (K 6760/6770/6775, w=0.333)
- `SPXW261221P07005000` [convex]: middle: butterfly credit 0.1500 at bid/ask (K 7000/7005/7010, w=0.500)
- `SPXW261216P06910000` [convex]: middle: butterfly credit 0.1333 at bid/ask (K 6905/6910/6920, w=0.667)
- `SPXW261214P06850000` [convex]: middle: butterfly credit 0.1000 at bid/ask (K 6845/6850/6855, w=0.500)
- `SPXW261218P06620000` [convex]: middle: butterfly credit 0.0667 at bid/ask (K 6610/6620/6625, w=0.333)
- `SPXW261218P06485000` [convex]: middle: butterfly credit 0.0600 at bid/ask (K 6465/6485/6490, w=0.200)
- `SPXW261216P06855000` [convex]: middle: butterfly credit 0.0500 at bid/ask (K 6850/6855/6860, w=0.500)
- `SPXW261224C07055000` [parity]: C-P band [-57.8000, -55.8000] inconsistent with chain forward (theory -54.3750, tol 1.4193)
- `SPXW261224C07095000` [parity]: C-P band [-98.3000, -96.0000] inconsistent with chain forward (theory -94.3136, tol 1.4193)
- `SPXW261222P06995000` [parity]: C-P band [-1.6000, 0.4000] inconsistent with chain forward (theory 2.1354, tol 1.4193)
- `SPXW261224C07155000` [parity]: C-P band [-157.8000, -155.9000] inconsistent with chain forward (theory -154.2214, tol 1.4193)
- `SPXW261224P06875000` [parity]: C-P band [121.9000, 123.8000] inconsistent with chain forward (theory 125.3485, tol 1.4193)
- `SPY261222C00710000` [parity]: C-P bid 4.2100 > S-Ke^-rT -5.5708 (tol 0.3618); no chain spot
- `SPXW261224P06900000` [parity]: C-P band [96.8000, 98.8000] inconsistent with chain forward (theory 100.3869, tol 1.4193)
- `SPXW261222P06975000` [parity]: C-P band [18.4000, 20.3000] inconsistent with chain forward (theory 22.1092, tol 1.4193)
- `SPXW261231P04700000` [parity]: C-P band [2863.7500, 2886.7500] inconsistent with chain forward (theory 2299.4727, tol 1.4193)

## Outlier quotes
- 27 approved rows are outlier quotes: removing them is needed to make their strike chain arbitrage-free (greedy isolation over the usable rows). 185 outliers in the whole reference set.
- 53 approved rows were checked against the next clean strike because an adjacent quote was an outlier (column skipped_outlier_neighbours).

## Spot implied by put-call parity vs file spot
_Median over liquid near-the-money pairs per chain. A steady gap means the spot (or q) input is off relative to the option quotes, not that quotes are bad._
```
        chains  median_gap_pct  min_gap_pct  max_gap_pct
ticker                                                  
SPY          2           1.832        1.824        1.840
^SPX        25          -0.787       -0.833       -0.743
```

## Coverage gaps
- Parity not run for 2072 rows (no same-strike partner in the usable rows, usually because the in-the-money leg was excluded by Agent A).
- Convexity not run for 2 rows (edge of the usable strike range or neighbour > 10% of spot away).
- Rows with no check at all: 0.

## How to read this (for Agent E)
- FAIL: a violation tradable at the quoted bid/ask by more than the tolerance. Treat the quote as unreliable; B/C prices for the row should not be trusted without review.
- WARN: mid prices break the rule (by more than 0.5 x the row's spread) but bid/ask does not, or European parity fails only with the Gate-1 S/r/q (passes against the chain-implied forward). Usable, but mention in limitations.
- PASS: every check that could be run passed. It shows the quote is arbitrage-consistent with its neighbours, not that a model price is right.

## Limitations
- Checks rely on one untimestamped Yahoo snapshot; legs may be quoted at slightly different moments.
- The American parity inequality and bounds use a continuous dividend yield (trailing yield; an ETF proxy for an index); discrete ex-dates are not modelled.
- Tolerances: 0.01 + 0.0005*S for bounds and input parity, 0.01 for strike checks, 0.01 + 0.0002*S for chain-forward parity; mid-only breaches must exceed 0.5 x the row's spread to WARN.
- For American chains the chain-implied spot uses the European parity approximation, so marginal American parity FAILs (a few tenths beyond the bound) are weak evidence.
- Bounds rarely fail here because Agent A already held back BELOW_LOWER_BOUND and CROSSED_QUOTE rows; D re-checks them independently.
- Calendar (across-expiry) checks are not included.