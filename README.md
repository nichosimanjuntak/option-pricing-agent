# Option Pricing Through Quote Validation with AI Agent

HKUST IEDA4000H (Finance with AI Agents), final project by Nicholas Bungaran Martua.

**Versions:**
- `v0.2` (this version): revised after prelim review. Parity is now judged by bid–ask feasibility, and the Reviewer is stricter; see the change log below.
- `v0.1-prelim`: the version submitted for prelim review, commit `9fa16e8`.

`option_pricing` is a WorkSwarm (JiuwenSwarm) **Team Skill**. A Leader and six teammates do the following:

- fetch free option chains from Yahoo Finance;
- validate them;
- price them with a CRR binomial tree and with Black–Scholes–Merton;
- check them separately against model-free no-arbitrage rules;
- reconcile everything into one decision table;
- have a Reviewer recheck the whole run with its own code.

Two human gates decide which rows are priced and which results are accepted.

The output is a set of **consistency diagnostics under stated assumptions**: one public snapshot, a flat rate, a trailing dividend yield and fixed tolerances. It says which quotes are consistent with each other and with the inputs. It does not prove that an arbitrage is tradable, and it is not trading advice.

## Repository layout

```
option_pricing/            the Team Skill package (import this folder into WorkSwarm)
  SKILL.md, workflow.md, bind.md, dependencies.yaml
  roles/                   one file per teammate
  scripts/                 all calculations (Python)
  references/              a six-part brief per script
  requirements.txt         minimum versions
  requirements-lock.txt    exact tested versions (use this to reproduce the example)
evidence/
  run_examples/SPY_SPX_20261211T084423Z/   cached run outside US market hours (raw data + every output)
  run_examples/SPY_SPX_20261214T161558Z/   cached run during US market hours (raw data + every output)
  report/                  report draft (PDF)
  screenshots/             WorkSwarm screenshots
```

## Install

1. Install WorkSwarm / JiuwenSwarm with team skills (Cluster mode): https://github.com/openJiuwen-ai/jiuwenswarm
2. Install Python 3.12 (tested: 3.12.4) and the locked requirements, preferably in a fresh virtual environment:
   ```
   pip install -r option_pricing/requirements-lock.txt
   ```
   The scripts need only pandas and numpy. `yfinance` is needed only for the data fetch. The lock (pandas 3.1.1, numpy 2.2.6) matters for reproducing the Gate 1 fingerprint, because the CSV number formatting depends on the pandas version. pandas 2.2.3 and 3.0.5 were also checked to reproduce the 11 Dec fingerprint.
3. In WorkSwarm, open Skills, import the `option_pricing/` folder, then validate it:
   ```
   /teamskills validate <absolute path to option_pricing> --type teamskills
   ```
   Expected result: PASS with 0 errors and 0 warnings.

## Run it in WorkSwarm

In a new task in Cluster mode, ask for a run. For example:

> Use the option_pricing team skill. Tickers: SPY, ^SPX. Expiry window: 2026-12-14 to 2027-01-15.

The team fetches the data and stops at **Gate 1** to show you the inputs and the rows it proposes to price. It continues only after you approve. Next it prices the rows, checks them, reconciles the results and runs the Reviewer. It then stops at **Gate 2** to ask which result categories to accept. Each run writes its own folder, `runs/<TICKERS>_<UTC time>/`.

For realistic results, run during US market hours (09:30–16:00 New York time). Outside those hours the spot price is the previous close.

## Test without network or market hours (cached example)

`evidence/run_examples/SPY_SPX_20261211T084423Z/` is a complete WorkSwarm run fetched on 11 Dec 2026 at 08:44 UTC, outside US market hours. Its `output/` folder holds what the skill produced at the time, with v0.1 scripts. You can rerun every step after the fetch on its cached raw data, using only the scripts: no WorkSwarm, no internet, no market hours. Run these commands from the repository root:

```bash
# 1. self-tests (no data needed)
cd option_pricing/scripts
python validate_inputs.py --selftest   # SELFTEST PASSED
python pricing_1.py --selftest         # SELFTEST PASSED
python pricing_2.py --selftest         # SELFTEST PASSED
python checks.py --self-test           # 22/22 tests passed
python reconcile.py --selftest         # SELFTEST OK (21 cases)
python review.py --selftest            # 43/43 tests passed
cd ../..

# 2. rerun the pipeline on the cached raw data
EX=evidence/run_examples/SPY_SPX_20261211T084423Z
RUN=/tmp/repro/SPY_SPX_20261211T084423Z
mkdir -p $RUN/output/1_intake
cp -r $EX/raw $EX/run_request.json $RUN/
python option_pricing/scripts/validate_inputs.py --run $RUN
cp $EX/output/1_intake/gate1_decision.md $RUN/output/1_intake/   # the recorded Gate 1 approval
python option_pricing/scripts/pricing_1.py --run $RUN --gate1-approved
python option_pricing/scripts/pricing_2.py --run $RUN --gate1-approved
python option_pricing/scripts/checks.py    --run $RUN
python option_pricing/scripts/reconcile.py --run $RUN
python option_pricing/scripts/review.py    --run $RUN
```

### Expected output (current scripts, v0.2)

- **Gate 1 proposal:** 4,208 rows to price and 8,487 held back. The SHA-256 of `approved_rows.csv` is
  `96a0f1c29b625530a2ba0b018c1a2f651a71ea7a40e339eaa7dcd3a14e1abd3e`. If your fingerprint differs, check your pandas version against `requirements-lock.txt`.
- **`output/4_reconcile/decision_table.csv`:** 12,695 rows, counted by category below.

| Category | SPY | ^SPX | Total |
|---|---:|---:|---:|
| INPUT_FORWARD_MISMATCH (Gate-1 spot outside the range the quotes allow) | 88 | 4,076 | 4,164 |
| QUOTE_ARBITRAGE (breaks a no-arbitrage rule at its own bid/ask) | 1 | 43 | 44 |
| HELD_BACK (not priced at Gate 1) | 3,553 | 4,934 | 8,487 |
| CONSISTENT | 0 | 0 | 0 |
| **Total** | 3,642 | 9,053 | 12,695 |

The 44 QUOTE_ARBITRAGE rows are 27 convexity (butterfly) violations and 17 put–call parity box-spread violations. In both cases the violation holds at the quoted bid and ask, which can come from one stale or unsynchronised quote in a single snapshot. It is not proof of a tradable arbitrage.

- **Reviewer verdict:** `PASS with warnings`, with 110 PASS, 3 WARN, 0 FAIL and 9 INFO.

No row is CONSISTENT, and that is the expected result for this snapshot. The spot is the previous close while the option quotes come from a different moment. The Gate-1 spot lies about 1.7% (SPY) and 0.8% (^SPX) outside the spot range the quotes allow at their bid and ask, so the reconciler marks the priced rows as a spot mismatch.

The `output/` folder in `evidence/` keeps the original v0.1 results: 4,061 spot mismatch, 147 QUOTE_ARBITRAGE, and Reviewer 85 PASS / 3 WARN / 0 FAIL / 3 INFO. The difference comes from the v0.2 changes below.

### Second example: during US market hours

`evidence/run_examples/SPY_SPX_20261214T161558Z/` was fetched on 14 Dec 2026 at 16:15 UTC (11:15 New York), with the market open. Its `output/` folder holds the WorkSwarm run, made with v0.1 scripts, through both gates. To replay it, use the same commands with `EX` pointed at this folder. The Gate 1 fingerprint is `22ebf2dd3cd642d583bd4ab5e92551ddc8e6622623a6450cef1e1b0ca719515a`.

| Category | SPY | ^SPX | Total |
|---|---:|---:|---:|
| CONSISTENT | 345 | 3,228 | 3,573 |
| CONSISTENT_D_WARN | 10 | 456 | 466 |
| UNTESTED | 22 | 285 | 307 |
| ONE_MODEL_FLAG | 23 | 69 | 92 |
| MODELS_DISAGREE_WITH_QUOTE | 19 | 61 | 80 |
| INPUT_FORWARD_MISMATCH | 656 | 0 | 656 |
| QUOTE_ARBITRAGE | 24 | 39 | 63 |
| HELD_BACK | 2,587 | 5,467 | 8,054 |
| **Total** | 3,686 | 9,605 | 13,291 |

Reviewer (v0.2 replay): `PASS with warnings`, with 193 PASS, 1 WARN, 0 FAIL and 18 INFO.

The original v0.1 run has 3,330 CONSISTENT, 934 INPUT_FORWARD_MISMATCH and 68 QUOTE_ARBITRAGE. With the American parity bounds, 278 SPY rows are no longer called a spot mismatch.

## Changes in v0.2 (after prelim review)

1. **Parity judged by bid–ask feasibility** (`checks.py`, `reconcile.py`, `review.py`).
   - Each call/put pair gives the range of spots for which *some* prices inside its bid and ask satisfy parity: the equality for European options, the bounds `S e^-qT − K ≤ C − P ≤ S − K e^-rT` for American options.
   - Parity is a FAIL only when a pair's range cannot meet the range shared by the largest consistent group of other liquid pairs. Then a box spread is executable at the quoted bid and ask.
   - A midpoint-implied forward never produces a FAIL. If the Gate-1 spot lies outside a pair's range, that is a WARN: an input or timing diagnostic, not a quote failure.
   - INPUT_FORWARD_MISMATCH now uses the same feasible range. For American chains this range includes the early-exercise bounds, so early exercise alone cannot trigger a mismatch.
2. **Stricter Reviewer** (`review.py`).
   - R15 checks every value copied into the decision table against the upstream B, C, D and intake files, for all priced rows.
   - R16 fails when a required price or IV is missing, negative, infinite or zero where the row's own status says it was computed.
   - R17 re-derives the feasible spot range per chain with the Reviewer's own code.
   - New regression tests cover negative table prices, changed prices and verdicts, missing prices, zero IVs and missing rows.
3. **Reproducibility:** the example path is fixed to `evidence/run_examples/`, and `requirements-lock.txt` pins tested versions.

## Final testing record

| Check | Result |
|---|---|
| WorkSwarm validator (`validate_swarmskill.py`) | PASS, 0 errors, 0 warnings (v0.2) |
| Script self-tests (6 scripts) | all pass, as listed above |
| Offline rerun of the cached example with v0.2, 15 Dec 2026 | same Gate 1 fingerprint; counts and Reviewer verdict as above |
| Offline rerun of the market-hours example with v0.2, 15 Dec 2026 | same Gate 1 fingerprint; counts and Reviewer verdict as above |
| Tampering tests on that rerun (negative prices in the decision table; CRR prices removed from B and the table; BS prices removed from the table) | Reviewer **FAIL** in all three cases (R15/R16) |
| Full WorkSwarm team runs, 11 Dec (off-hours) and 14 Dec 2026 (market hours), SPY and ^SPX, v0.1 | both completed through both gates; Reviewer PASS with warnings |

**What a Reviewer PASS establishes:** the pipeline did what it says with its inputs. Counts are conserved, every copied value equals its source, the required results exist and are valid, and the sampled rows were recomputed with independent code. It does not establish that the inputs are right, that a quote is tradable, or that a model price is a fair value.

## Data and license

The market data comes from Yahoo Finance through the open-source `yfinance` library and is used for this course project only. The skill package contains no market data. The cached snapshot in `evidence/run_examples/` is included only as evidence of the workflow's output for this course.

The code is released under the MIT License (`option_pricing/LICENSE`). The pricing methods follow the IEDA4000H lectures. The package was built with WorkSwarm and with Claude's help.
