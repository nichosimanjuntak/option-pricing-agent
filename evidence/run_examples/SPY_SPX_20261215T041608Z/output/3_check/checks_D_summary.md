# Agent D independent no-arbitrage checks: SPY_SPX_20261215T041608Z

_checks.py v1.1.0. Inputs: approved_rows.csv (rows judged) and the usable rows of validated_inputs.csv (reference legs only). Agent B and C outputs are not read._

## Overall result per approved row
```
overall_result  FAIL  PASS  WARN   All
ticker                                
SPY                0   865    56   921
^SPX               4  2382  1206  3592
All                4  3247  1262  4513
```

## Status by check
```
   check  PASS  WARN  FAIL   NA
  bounds  4513     0     0    0
monotone  4513     0     0    0
  convex  4509     4     0    0
  parity   817  1259     4 2433
```

## Status by check and ticker
**bounds**
```
bounds_status  PASS
ticker             
SPY             921
^SPX           3592
```
**monotone**
```
monotone_status  PASS
ticker               
SPY               921
^SPX             3592
```
**convex**
```
convex_status  PASS  WARN
ticker                   
SPY             919     2
^SPX           3590     2
```
**parity**
```
parity_status  FAIL    NA  PASS  WARN
ticker                               
SPY               0    77   790    54
^SPX              4  2356    27  1205
```

## Failures (4 rows)
Executable at bid/ask beyond tolerance. Most severe first (up to 25):
- `SPXW261231P05720000` [parity]: bid/ask allow spot [7106.20, 7121.51] only; 134 of 135 other pairs agree on [7036.58, 7037.79] (tol 1.4069): a box spread with one of them is executable at bid/ask
- `SPXW261231P05730000` [parity]: bid/ask allow spot [7106.48, 7121.79] only; 134 of 135 other pairs agree on [7036.58, 7037.79] (tol 1.4069): a box spread with one of them is executable at bid/ask
- `SPXW261231P06385000` [parity]: bid/ask allow spot [7028.69, 7032.40] only; 134 of 134 other pairs agree on [7036.58, 7037.79] (tol 1.4069): a box spread with one of them is executable at bid/ask
- `SPX270115P04925000` [parity]: bid/ask allow spot [7023.27, 7029.87] only; 53 of 53 other pairs agree on [7037.48, 7039.17] (tol 1.4069): a box spread with one of them is executable at bid/ask

## Outlier quotes
- 0 approved rows are outlier quotes: removing them is needed to make their strike chain arbitrage-free (greedy isolation over the usable rows). 200 outliers in the whole reference set.
- 0 approved rows were checked against the next clean strike because an adjacent quote was an outlier (column skipped_outlier_neighbours).

## Gate-1 spot vs the spot range the quotes allow
_Per chain, the spot range shared by the largest group of liquid near-the-money call/put pairs at their bid/ask (European parity equality; American parity bounds, which allow early exercise). `outside_pct` is how far the Gate-1 spot lies outside that range (0 = inside). `mid_gap_pct` is the mid-implied spot gap, shown as a diagnostic only. A steady outside gap means the spot (or q) input does not match the quotes; it is not a quote failure._
```
        chains  chains_outside  median_outside_pct  median_mid_gap_pct
ticker                                                                
SPY         11               4              -0.000               0.013
^SPX        24              23               0.695               0.726
```

## Coverage gaps
- Parity not run for 2433 rows (no same-strike partner in the usable rows, usually because the in-the-money leg was excluded by Agent A).
- Convexity not run for 0 rows (edge of the usable strike range or neighbour > 10% of spot away).
- Rows with no check at all: 0.

## How to read this (for Agent E)
- FAIL: a violation tradable at the quoted bid/ask by more than the tolerance. Treat the quote as unreliable; B/C prices for the row should not be trusted without review.
- WARN: mid prices break the rule (by more than 0.5 x the row's spread) but bid/ask does not, or the Gate-1 spot lies outside the range this pair's bid/ask allow (an input/timing diagnostic, not a quote failure). Parity is a FAIL only when the pair's bid/ask band cannot meet the band shared by the largest consistent group of other pairs (an executable box spread). Usable, but mention in limitations.
- PASS: every check that could be run passed. It shows the quote is arbitrage-consistent with its neighbours, not that a model price is right.

## Limitations
- Checks rely on one untimestamped Yahoo snapshot; legs may be quoted at slightly different moments.
- The American parity inequality and bounds use a continuous dividend yield (trailing yield; an ETF proxy for an index); discrete ex-dates are not modelled.
- Tolerances: 0.01 + 0.0005*S for bounds and input parity, 0.01 for strike checks, 0.01 + 0.0002*S for the parity consistency test; mid-only breaches must exceed 0.5 x the row's spread to WARN.
- American parity is tested only through its bounds (Se^-qT - K <= C - P <= S - Ke^-rT), so early exercise never produces a FAIL or a spot mismatch; the test is weaker for American chains than for European ones.
- Bounds rarely fail here because Agent A already held back BELOW_LOWER_BOUND and CROSSED_QUOTE rows; D re-checks them independently.
- Calendar (across-expiry) checks are not included.