# Agent D independent no-arbitrage checks: SPY_SPX_20261214T171237Z

_checks.py v1.1.0. Inputs: approved_rows.csv (rows judged) and the usable rows of validated_inputs.csv (reference legs only). Agent B and C outputs are not read._

## Overall result per approved row
```
overall_result  FAIL  PASS  WARN   All
ticker                                
SPY               15   862   124  1001
^SPX              52  3324   525  3901
All               67  4186   649  4902
```

## Status by check
```
   check  PASS  WARN  FAIL   NA
  bounds  4902     0     0    0
monotone  4897     5     0    0
  convex  4392   453    57    0
  parity  2811   226    12 1853
```

## Status by check and ticker
**bounds**
```
bounds_status  PASS
ticker             
SPY            1001
^SPX           3901
```
**monotone**
```
monotone_status  PASS  WARN
ticker                     
SPY              1001     0
^SPX             3896     5
```
**convex**
```
convex_status  FAIL  PASS  WARN
ticker                         
SPY               5   956    40
^SPX             52  3436   413
```
**parity**
```
parity_status  FAIL    NA  PASS  WARN
ticker                               
SPY              10    73   827    91
^SPX              2  1780  1984   135
```

## Failures (67 rows)
Executable at bid/ask beyond tolerance. Most severe first (up to 25):
- `SPXW261216P07035000` [convex]: middle: butterfly credit 0.9667 at bid/ask (K 7030/7035/7045, w=0.667)
- `SPXW261221P06995000` [convex;parity]: middle: butterfly credit 0.8000 at bid/ask (K 6990/6995/7000, w=0.500) | bid/ask allow spot [7038.96, 7039.86] only; 99 of 107 other pairs agree on [7041.38, 7041.42] (tol 1.4180): a box spread with one of them is executable at bid/ask
- `SPXW261217P06990000` [convex]: middle: butterfly credit 0.7000 at bid/ask (K 6985/6990/7000, w=0.667)
- `SPXW261217P06980000` [convex]: middle: butterfly credit 0.7000 at bid/ask (K 6975/6980/6985, w=0.500)
- `SPXW261221P07015000` [convex]: middle: butterfly credit 0.7000 at bid/ask (K 7010/7015/7025, w=0.667)
- `SPXW261221P07020000` [convex]: middle: butterfly credit 0.6000 at bid/ask (K 7010/7020/7025, w=0.333)
- `SPXW261217P06995000` [convex]: middle: butterfly credit 0.6000 at bid/ask (K 6985/6995/7000, w=0.333)
- `SPXW261231P07000000` [convex]: middle: butterfly credit 0.4500 at bid/ask (K 6995/7000/7005, w=0.500)
- `SPXW261223P07020000` [convex]: middle: butterfly credit 0.4500 at bid/ask (K 7015/7020/7025, w=0.500)
- `SPXW261228P07030000` [convex]: middle: butterfly credit 0.4500 at bid/ask (K 7025/7030/7035, w=0.500)
- `SPXW261221P06980000` [convex;parity]: middle: butterfly credit 0.4500 at bid/ask (K 6975/6980/6985, w=0.500) | bid/ask allow spot [7038.97, 7039.87] only; 99 of 107 other pairs agree on [7041.38, 7041.42] (tol 1.4180): a box spread with one of them is executable at bid/ask
- `SPXW261222P06930000` [convex]: middle: butterfly credit 0.4500 at bid/ask (K 6925/6930/6935, w=0.500)
- `SPXW261222P06975000` [convex]: middle: butterfly credit 0.4500 at bid/ask (K 6970/6975/6980, w=0.500)
- `SPXW261222P06900000` [convex]: middle: butterfly credit 0.4333 at bid/ask (K 6895/6900/6910, w=0.667)
- `SPXW261222P06985000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 6980/6985/6990, w=0.500)
- `SPXW261217P06905000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 6900/6905/6910, w=0.500)
- `SPXW261228P06920000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 6910/6920/6925, w=0.333)
- `SPXW261224P07000000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 6995/7000/7005, w=0.500)
- `SPXW261216P06970000` [convex]: middle: butterfly credit 0.3667 at bid/ask (K 6960/6970/6975, w=0.333)
- `SPXW270104P06960000` [convex]: middle: butterfly credit 0.3500 at bid/ask (K 6950/6960/6970, w=0.500)
- `SPXW261224P06955000` [convex]: middle: butterfly credit 0.3500 at bid/ask (K 6950/6955/6960, w=0.500)
- `SPXW270104P06930000` [convex]: middle: butterfly credit 0.3333 at bid/ask (K 6925/6930/6940, w=0.667)
- `SPXW261217P06935000` [convex]: middle: butterfly credit 0.2500 at bid/ask (K 6930/6935/6940, w=0.500)
- `SPXW261218P06900000` [convex]: middle: butterfly credit 0.2500 at bid/ask (K 6895/6900/6915, w=0.750)
- `SPXW261223P07005000` [convex]: middle: butterfly credit 0.2000 at bid/ask (K 7000/7005/7010, w=0.500)

## Outlier quotes
- 57 approved rows are outlier quotes: removing them is needed to make their strike chain arbitrage-free (greedy isolation over the usable rows). 357 outliers in the whole reference set.
- 108 approved rows were checked against the next clean strike because an adjacent quote was an outlier (column skipped_outlier_neighbours).

## Gate-1 spot vs the spot range the quotes allow
_Per chain, the spot range shared by the largest group of liquid near-the-money call/put pairs at their bid/ask (European parity equality; American parity bounds, which allow early exercise). `outside_pct` is how far the Gate-1 spot lies outside that range (0 = inside). `mid_gap_pct` is the mid-implied spot gap, shown as a diagnostic only. A steady outside gap means the spot (or q) input does not match the quotes; it is not a quote failure._
```
        chains  chains_outside  median_outside_pct  median_mid_gap_pct
ticker                                                                
SPY         12               6              -0.070              -0.195
^SPX        25              17               0.014               0.042
```

## Coverage gaps
- Parity not run for 1853 rows (no same-strike partner in the usable rows, usually because the in-the-money leg was excluded by Agent A).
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