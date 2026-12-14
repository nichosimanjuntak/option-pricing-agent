# Agent D independent no-arbitrage checks: SPY_SPX_20261214T161558Z

_checks.py v1.0.0. Inputs: approved_rows.csv (rows judged) and the usable rows of validated_inputs.csv (reference legs only). Agent B and C outputs are not read._

## Overall result per approved row
```
overall_result  FAIL  PASS  WARN   All
ticker                                
SPY               27   628   444  1099
^SPX              41  3546   551  4138
All               68  4174   995  5237
```

## Status by check
```
   check  PASS  WARN  FAIL   NA
  bounds  5237     0     0    0
monotone  5235     2     0    0
  convex  4625   569    43    0
  parity  2797   444    25 1971
```

## Status by check and ticker
**bounds**
```
bounds_status  PASS
ticker             
SPY            1099
^SPX           4138
```
**monotone**
```
monotone_status  PASS  WARN
ticker                     
SPY              1099     0
^SPX             4136     2
```
**convex**
```
convex_status  FAIL  PASS  WARN
ticker                         
SPY               5  1056    38
^SPX             38  3569   531
```
**parity**
```
parity_status  FAIL    NA  PASS  WARN
ticker                               
SPY              22   103   550   424
^SPX              3  1868  2247    20
```

## Failures (68 rows)
Executable at bid/ask beyond tolerance. Most severe first (up to 25):
- `SPXW261217C07140000` [convex]: middle: butterfly credit 0.6500 at bid/ask (K 7135/7140/7145, w=0.500)
- `SPXW261218P07035000` [convex]: middle: butterfly credit 0.5250 at bid/ask (K 7030/7035/7050, w=0.750)
- `SPX270115C07215000` [convex]: middle: butterfly credit 0.4750 at bid/ask (K 7200/7215/7220, w=0.250)
- `SPXW270108C07160000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 7155/7160/7165, w=0.500)
- `SPXW261217C07110000` [convex]: middle: butterfly credit 0.4000 at bid/ask (K 7105/7110/7115, w=0.500)
- `SPXW261217P07030000` [convex]: middle: butterfly credit 0.2500 at bid/ask (K 7025/7030/7035, w=0.500)
- `SPXW261221C07095000` [convex]: middle: butterfly credit 0.2500 at bid/ask (K 7090/7095/7100, w=0.500)
- `SPXW261216C07215000` [convex]: middle: butterfly credit 0.2000 at bid/ask (K 7205/7215/7225, w=0.500)
- `SPXW261228P06920000` [convex]: middle: butterfly credit 0.1667 at bid/ask (K 6910/6920/6925, w=0.333)
- `SPXW261216P07015000` [convex]: middle: butterfly credit 0.1500 at bid/ask (K 7010/7015/7020, w=0.500)
- `SPXW261216P07000000` [convex]: middle: butterfly credit 0.1333 at bid/ask (K 6990/7000/7005, w=0.333)
- `SPX261218C07120000` [convex]: middle: butterfly credit 0.1333 at bid/ask (K 7110/7120/7125, w=0.333)
- `SPXW261224P07045000` [convex]: middle: butterfly credit 0.1000 at bid/ask (K 7040/7045/7050, w=0.500)
- `SPXW261224C07145000` [convex]: middle: butterfly credit 0.1000 at bid/ask (K 7140/7145/7150, w=0.500)
- `SPXW261222C07200000` [convex]: middle: butterfly credit 0.1000 at bid/ask (K 7195/7200/7205, w=0.500)
- `SPXW261217C07230000` [convex]: middle: butterfly credit 0.0667 at bid/ask (K 7225/7230/7240, w=0.667)
- `SPXW270106C07230000` [convex]: middle: butterfly credit 0.0667 at bid/ask (K 7225/7230/7240, w=0.667)
- `SPXW261231C07310000` [convex]: middle: butterfly credit 0.0500 at bid/ask (K 7305/7310/7315, w=0.500)
- `SPXW261216P06875000` [convex]: middle: butterfly credit 0.0500 at bid/ask (K 6870/6875/6880, w=0.500)
- `SPXW261216P06960000` [convex]: middle: butterfly credit 0.0500 at bid/ask (K 6955/6960/6965, w=0.500)
- `SPXW261231C07255000` [convex]: middle: butterfly credit 0.0500 at bid/ask (K 7250/7255/7260, w=0.500)
- `SPY261216C00713000` [convex]: middle: butterfly credit 0.0450 at bid/ask (K 712/713/714, w=0.500)
- `SPXW261217C07250000` [convex]: middle: convex (K 7245/7250/7255, w=0.500, mid slack -0.2250); wing: butterfly credit 0.0500 at bid/ask (K 7250/7255/7260, w=0.500)
- `SPXW270115C07980000` [parity]: C-P band [-965.8500, -897.0500] inconsistent with chain forward (theory -860.9852, tol 1.4284)
- `SPXW270115C07910000` [parity]: C-P band [-896.5000, -828.0500] inconsistent with chain forward (theory -791.2425, tol 1.4284)

## Outlier quotes
- 43 approved rows are outlier quotes: removing them is needed to make their strike chain arbitrage-free (greedy isolation over the usable rows). 336 outliers in the whole reference set.
- 86 approved rows were checked against the next clean strike because an adjacent quote was an outlier (column skipped_outlier_neighbours).

## Spot implied by put-call parity vs file spot
_Median over liquid near-the-money pairs per chain. A steady gap means the spot (or q) input is off relative to the option quotes, not that quotes are bad._
```
        chains  median_gap_pct  min_gap_pct  max_gap_pct
ticker                                                  
SPY         12          -0.292       -0.327       -0.042
^SPX        25           0.011       -0.016        0.063
```

## Coverage gaps
- Parity not run for 1971 rows (no same-strike partner in the usable rows, usually because the in-the-money leg was excluded by Agent A).
- Convexity not run for 0 rows (edge of the usable strike range or neighbour > 10% of spot away).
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