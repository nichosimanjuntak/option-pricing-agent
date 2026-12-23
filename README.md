# Option Pricing Through Quote Validation with AI Agent

HKUST IEDA4000H (Finance with AI Agents), final project by Nicholas Bungaran Martua.

**Versions:**
- `v0.2`: revised after prelim review. Parity is now judged by bid–ask feasibility, and the Reviewer is stricter; see the change log below.
- `v0.3`, `v0.4`: the example runs were replaced with two full v0.2 WorkSwarm runs (14 Dec market hours, 15 Dec off-hours), and the lock file now matches WorkSwarm's environment.
- `v0.5`: B and C both use the Gate 1 row rules the user approved last, a Gate 1 with no qualifying contract is explained filter by filter, and the Reviewer checks the rules each pricer used (R18). See "Changes in v0.5" below.
- `v0.1-prelim`: the version submitted for prelim review, commit `9fa16e8`.

`option-pricing` is a WorkSwarm (JiuwenSwarm) **Team Skill**. A Leader and six teammates do the following:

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
option-pricing/            the Team Skill package (import this folder into WorkSwarm)
  SKILL.md, workflow.md, bind.md, dependencies.yaml
  roles/                   one file per teammate
  scripts/                 all calculations (Python)
  references/              a six-part brief per script
  requirements.txt         minimum versions
  requirements-lock.txt    exact tested versions (use this to reproduce the example)
evidence/
  run_examples/SPY_SPX_20261215T041608Z/   cached run outside US market hours (raw data + every output)
  run_examples/SPY_SPX_20261214T171237Z/   cached run during US market hours (raw data + every output)
  report/                  final report (PDF and LaTeX source)
  screenshots/             WorkSwarm screenshots of both example runs and the validator
```

## Install

1. Install WorkSwarm / JiuwenSwarm with team skills (Cluster mode): https://github.com/openJiuwen-ai/jiuwenswarm
2. Install Python 3.9 or newer (WorkSwarm runs used 3.9.6) and the locked requirements, preferably in a fresh virtual environment:
   ```
   pip install -r option-pricing/requirements-lock.txt
   ```
   The scripts need only pandas and numpy. `yfinance` is needed only for the data fetch. The lock (pandas 2.2.3, numpy 2.0.2) is the environment WorkSwarm used for the 14 Dec run. It matters for reproducing the Gate 1 fingerprint, because the CSV number formatting depends on the pandas version. pandas 3.0.5 with numpy 2.5.3 was also checked to reproduce both fingerprints.
3. In WorkSwarm, open Skills, import the `option-pricing/` folder, then validate it:
   ```
   /teamskills validate <absolute path to option-pricing> --type teamskills
   ```
   Expected result: PASS with 0 errors and 0 warnings.

## Run it in WorkSwarm

In a new task in Cluster mode, ask for a run. For example:

> Use the option-pricing team skill. Tickers: SPY, ^SPX. Expiry window: 2026-12-14 to 2027-01-15.

The team fetches the data and stops at **Gate 1** to show you the inputs and the rows it proposes to price. It continues only after you approve. Next it prices the rows, checks them, reconciles the results and runs the Reviewer. It then stops at **Gate 2** to ask which result categories to accept. Each run writes its own folder, `runs/<TICKERS>_<UTC time>/`.

For realistic results, run during US market hours (09:30–16:00 New York time). Outside those hours the spot price is the previous close.

To try it first without WorkSwarm, internet or market hours, use the [offline replay](#test-without-network-or-market-hours-cached-example) below. It also shows [a Gate 1 rule change and a Gate 1 where no contract qualifies](#try-a-gate-1-rule-change-offline).

## Test without network or market hours (cached example)

`evidence/run_examples/SPY_SPX_20261215T041608Z/` is a complete WorkSwarm run fetched on 15 Dec 2026 at 04:16 UTC (23:16 New York, after the close), made with the v0.2 scripts. You can rerun every step after the fetch on its cached raw data, using only the scripts: no WorkSwarm, no internet, no market hours. Run these commands from the repository root:

```bash
# 1. self-tests (no data needed)
cd option-pricing/scripts
python validate_inputs.py --selftest   # SELFTEST PASSED
python pricing_1.py --selftest         # SELFTEST PASSED
python pricing_2.py --selftest         # SELFTEST PASSED
python checks.py --self-test           # 22/22 tests passed
python reconcile.py --selftest         # SELFTEST OK (21 cases)
python review.py --selftest            # 48/48 tests passed
cd ../..

# 2. rerun the pipeline on the cached raw data
EX=evidence/run_examples/SPY_SPX_20261215T041608Z
RUN=/tmp/repro/SPY_SPX_20261215T041608Z
mkdir -p $RUN/output/1_intake
cp -r $EX/raw $EX/run_request.json $RUN/
python option-pricing/scripts/validate_inputs.py --run $RUN
cp $EX/output/1_intake/gate1_decision.md $RUN/output/1_intake/   # the recorded Gate 1 approval
python option-pricing/scripts/pricing_1.py --run $RUN --gate1-approved
python option-pricing/scripts/pricing_2.py --run $RUN --gate1-approved
python option-pricing/scripts/checks.py    --run $RUN
python option-pricing/scripts/reconcile.py --run $RUN
python option-pricing/scripts/review.py    --run $RUN
```

### Expected output (current scripts)

- **Gate 1 proposal:** 4,513 rows to price and 8,026 held back. The SHA-256 of `approved_rows.csv` is
  `4a9bb994b1a6e10ad6b3ded6df36132669e54420ff6082879955848343099fe1`. If your fingerprint differs, check your pandas version against `requirements-lock.txt`.
- **`output/4_reconcile/decision_table.csv`:** 12,539 rows, counted by category below. The rerun gives the same counts as the WorkSwarm run in `output/`.

| Category | SPY | ^SPX | Total |
|---|---:|---:|---:|
| CONSISTENT | 802 | 0 | 802 |
| CONSISTENT_D_WARN | 11 | 0 | 11 |
| UNTESTED | 47 | 0 | 47 |
| ONE_MODEL_FLAG | 3 | 0 | 3 |
| INPUT_FORWARD_MISMATCH (Gate-1 spot outside the range the quotes allow) | 58 | 3,588 | 3,646 |
| QUOTE_ARBITRAGE (breaks a no-arbitrage rule at its own bid/ask) | 0 | 4 | 4 |
| HELD_BACK (not priced at Gate 1) | 2,504 | 5,522 | 8,026 |
| **Total** | 3,425 | 9,114 | 12,539 |

- **Reviewer verdict:** `PASS with warnings`, with 182 PASS, 2 WARN, 0 FAIL and 6 INFO. Both WARNs say the spot is about 7 hours older than the chains. (The WorkSwarm run in `output/` was made with v0.2 scripts and shows 181 PASS; the extra PASS is check R18, added in v0.5.)
- **Gate 2:** QUOTE_ARBITRAGE rows excluded; all other categories accepted, the spot-mismatch rows with "IV/Greeks biased" as a stated limitation.

Both spots are the 14 Dec close. The SPY quotes still match that spot, so most SPY rows are CONSISTENT. Every ^SPX chain implies a spot about 0.7% above it, with almost the same gap at every expiry, so the ^SPX quotes and the spot describe different moments. The reconciler therefore marks the ^SPX rows as a spot mismatch, an input-timing diagnostic, not a quote failure. The 4 QUOTE_ARBITRAGE rows hold at the quoted bid and ask in one snapshot and are not proof of a tradable arbitrage.

### Try a Gate 1 rule change offline

The same cached data can show what happens when the user changes a Gate 1 row rule. Run from the repository root, after the commands above (they set `EX`).

**Lower the minimum days to expiry from 2 to 1.** This brings in SPY options expiring on 16 December.

```bash
RUN1=/tmp/repro/min_days_1
mkdir -p $RUN1 && cp -r $EX/raw $EX/run_request.json $RUN1/
python option-pricing/scripts/validate_inputs.py --run $RUN1 --min-days 1
python option-pricing/scripts/pricing_1.py --run $RUN1 --gate1-approved
python option-pricing/scripts/pricing_2.py --run $RUN1 --gate1-approved
python option-pricing/scripts/checks.py    --run $RUN1
python option-pricing/scripts/reconcile.py --run $RUN1
python option-pricing/scripts/review.py    --run $RUN1
```

Expected: the Gate 1 proposal has 4,676 rows. Both pricers return an implied volatility for all 54 SPY contracts expiring on 16 December, because both read the rules from `validation_log.json` (`gate1.rules`). The Reviewer gives `PASS with warnings` (184 PASS, 3 WARN, 0 FAIL, 6 INFO), and R18 confirms that B and C used `min_days=1`. One of the WARNs is R14: this replay has no recorded human approval (`gate1_decision.md`) for the new proposal.

**A filter that leaves nothing to price.**

```bash
RUN0=/tmp/repro/no_rows
mkdir -p $RUN0 && cp -r $EX/raw $EX/run_request.json $RUN0/
python option-pricing/scripts/validate_inputs.py --run $RUN0 --min-days 40
python option-pricing/scripts/pricing_1.py --run $RUN0 --gate1-approved   # stops: NO ROWS TO PRICE
```

Expected: `NO CONTRACT QUALIFIES`. `validation_report.md` gets a "No contract qualifies" section. Per ticker, it says which filter removed the usable contracts and how many rows each change would bring back (for SPY: 1 day gives 975 rows, 2 days gives 921 rows, 30 days gives 102 rows), and its Gate 1 question asks which filter to change. B, C and D price nothing and say why. In WorkSwarm, the Leader shows this section and asks the user before anything is priced.

### Second example: during US market hours

`evidence/run_examples/SPY_SPX_20261214T171237Z/` was fetched on 14 Dec 2026 at 17:12 UTC (12:12 New York), with the market open. Its `output/` folder holds a full WorkSwarm team run made with the v0.2 scripts (all v1.1.0), through both gates. To replay it, use the same commands with `EX` pointed at this folder. The Gate 1 fingerprint is `8320f99e0be356383428dfaf34ad2e88707ace7e419b591e3dc027fdc576c469`.

| Category | SPY | ^SPX | Total |
|---|---:|---:|---:|
| CONSISTENT | 686 | 3,020 | 3,706 |
| CONSISTENT_D_WARN | 46 | 433 | 479 |
| UNTESTED | 42 | 267 | 309 |
| ONE_MODEL_FLAG | 21 | 70 | 91 |
| MODELS_DISAGREE_WITH_QUOTE | 21 | 59 | 80 |
| INPUT_FORWARD_MISMATCH | 170 | 0 | 170 |
| QUOTE_ARBITRAGE | 15 | 52 | 67 |
| HELD_BACK | 2,685 | 5,704 | 8,389 |
| **Total** | 3,686 | 9,605 | 13,291 |

The 67 QUOTE_ARBITRAGE rows are 55 convexity violations, 10 parity box-spread violations and 2 rows with both. As in the first example, they hold at the quoted bid and ask in one snapshot and are not proof of a tradable arbitrage.

- **Reviewer verdict:** `PASS with warnings`, with 185 PASS, 3 WARN, 0 FAIL and 22 INFO in the WorkSwarm run (v0.2 scripts); a replay with the current scripts gives 186 PASS, the extra one being R18.
- **Gate 2:** QUOTE_ARBITRAGE rows excluded; all other categories accepted.

## Changes in v0.5 (after the openJiuwen review)

1. **Both pricers use the rules the user approved last** (`pricing_1.py`, `pricing_2.py`). B used to read the minimum days to expiry from the default config (2 days), not from the rule approved at Gate 1, and it rejected in-the-money rows even when the user had included them. Both pricers now read `gate1.rules` from `validation_log.json`, record what they applied (`gate1_rules_applied`), and price nothing if `approved_rows.csv` does not match those rules.
2. **When no contract qualifies** (`validate_inputs.py`), the report explains each filter on its own and what each change would bring back, and the Gate 1 question asks which filter to change. B, C and D stop with `NO ROWS TO PRICE` instead of crashing or writing empty files.
3. **Reviewer R18** (`review.py`) checks that B and C applied the approved rules and that every approved row meets them, with moneyness recomputed by the Reviewer.
4. New regression tests cover a 1-day rule, in-the-money rows, a file that does not match the rules, and an empty proposal. Both example runs replay with the same fingerprints and category counts as before.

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
| Script self-tests (6 scripts) | all pass, as listed above (v0.5) |
| Gate 1 rule change offline (`--min-days 1`, off-hours example) | B and C both price the 54 SPY 16-Dec contracts; Reviewer PASS with warnings, R18 PASS (v0.5) |
| No contract qualifies offline (`--min-days 40`) | "No contract qualifies" section; B, C and D stop with a clear message (v0.5) |
| Both example runs replayed with v0.5 scripts | same Gate 1 fingerprints and category counts; R18 PASS |
| Offline rerun of the off-hours example with v0.2, 15 Dec 2026 | same Gate 1 fingerprint; counts and Reviewer verdict identical to the WorkSwarm run |
| Offline rerun of the market-hours example with v0.2, 15 Dec 2026 | same Gate 1 fingerprint; counts and Reviewer verdict identical to the WorkSwarm run |
| Tampering tests on the off-hours rerun (negative prices in the decision table; CRR prices removed from B and the table; BS prices removed from the table) | Reviewer **FAIL** in all three cases (R15/R16) |
| Full WorkSwarm team runs with v0.2: 14 Dec 2026 market hours and 15 Dec 2026 off-hours, SPY and ^SPX | both completed through both gates; Reviewer PASS with warnings |
| WorkSwarm validation of the v0.2 package and self-tests inside WorkSwarm (Python 3.9.6, pandas 2.2.3, numpy 2.0.2) | PASS |

**What a Reviewer PASS establishes:** the pipeline did what it says with its inputs. Counts are conserved, every copied value equals its source, the required results exist and are valid, and the sampled rows were recomputed with independent code. It does not establish that the inputs are right, that a quote is tradable, or that a model price is a fair value.

## Data and license

The market data comes from Yahoo Finance through the open-source `yfinance` library and is used for this course project only. The skill package contains no market data. The cached snapshots in `evidence/run_examples/` are included only as evidence of the workflow's output for this course.

The code is released under the MIT License (`option-pricing/LICENSE`). The pricing methods follow the IEDA4000H lectures. The package was built with WorkSwarm and with Claude's help.
