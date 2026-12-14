# Option Pricing Through Quote Validation with AI Agent

HKUST IEDA4000H (Finance with AI Agents), final project by Nicholas Bungaran Martua.

**Version for prelim review:** tag [`v0.1-prelim`](https://github.com/nichosimanjuntak/option-pricing-agent/tree/v0.1-prelim), commit `9fa16e86208ff8b1e267415a4c59070f388408da` (14 Dec 2026).

`option_pricing` is a WorkSwarm (JiuwenSwarm) **Team Skill**. A Leader and six teammates do the following:

- fetch free option chains from Yahoo Finance;
- validate them;
- price them with a CRR binomial tree and with Black–Scholes–Merton;
- check them separately against model-free no-arbitrage rules;
- reconcile everything into one decision table;
- have a Reviewer recheck the whole run with its own code.

Two human gates decide which rows are priced and which results are accepted. The output says which quotes can be trusted. It is not trading advice.

## Repository layout

```
option_pricing/          the Team Skill package (import this folder into WorkSwarm)
  SKILL.md, workflow.md, bind.md, dependencies.yaml
  roles/                 one file per teammate
  scripts/               all calculations (Python)
  references/            a six-part brief per script
evidence/
  examples/SPY_SPX_20261211T084423Z/   a complete cached run (raw data + every output)
  report/                report draft (PDF)
  screenshots/           WorkSwarm screenshots
```

## Install

1. Install WorkSwarm / JiuwenSwarm with team skills (Cluster mode): https://github.com/openJiuwen-ai/jiuwenswarm
2. Install Python 3.10+ and the requirements:
   ```
   pip install -r option_pricing/requirements.txt
   ```
   The scripts need only pandas and numpy. `yfinance` is needed only for the data fetch.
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

`evidence/examples/SPY_SPX_20261211T084423Z/` is a complete run fetched on 11 Dec 2026 at 08:44 UTC, outside US market hours. You can rerun the whole pipeline on its cached raw data without WorkSwarm and without internet, using only the scripts. Run these commands from the repository root:

```bash
# 1. self-tests (no data needed)
cd option_pricing/scripts
python validate_inputs.py --selftest   # SELFTEST PASSED
python pricing_1.py --selftest         # SELFTEST PASSED
python pricing_2.py --selftest         # SELFTEST PASSED
python checks.py --self-test           # 19/19 tests passed
python reconcile.py --selftest         # SELFTEST OK (19 cases)
python review.py --selftest            # 27/27 tests passed
cd ../..

# 2. rerun the pipeline on the cached raw data
EX=evidence/examples/SPY_SPX_20261211T084423Z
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

### Expected output

- **Gate 1 proposal:** 4,208 rows to price and 8,487 held back. The SHA-256 of `approved_rows.csv` is
  `96a0f1c29b625530a2ba0b018c1a2f651a71ea7a40e339eaa7dcd3a14e1abd3e`.
- **`output/4_reconcile/decision_table.csv`:** 12,695 rows, counted by category below.

| Category | SPY | ^SPX | Total |
|---|---:|---:|---:|
| INPUT_FORWARD_MISMATCH (spot mismatch) | 83 | 3,978 | 4,061 |
| QUOTE_ARBITRAGE (rule-breaking quote) | 6 | 141 | 147 |
| HELD_BACK (not priced at Gate 1) | 3,553 | 4,934 | 8,487 |
| CONSISTENT | 0 | 0 | 0 |
| **Total** | 3,642 | 9,053 | 12,695 |

- **Reviewer verdict:** `PASS with warnings`, with 85 PASS, 3 WARN, 0 FAIL and 3 INFO.

No row is CONSISTENT, and that is the expected result for this snapshot. The spot is the previous close while the option quotes come from a different moment. The parity-implied spot is about +1.83% (SPY) and −0.79% (^SPX) away from the downloaded spot, so the reconciler marks the priced rows as a spot mismatch. The report explains this in Section 5.

## Final testing record

| Check | Result |
|---|---|
| WorkSwarm validator (`/teamskills validate`) | PASS, 0 errors, 0 warnings |
| Script self-tests (6 scripts) | all pass, as listed above |
| Full WorkSwarm team run, 11 Dec 2026 (SPY, ^SPX) | completed through both gates; Reviewer PASS with warnings |
| Offline rerun of the cached example, 14 Dec 2026 | same Gate 1 fingerprint, same category counts, same Reviewer verdict |

## Data and license

The market data comes from Yahoo Finance through the open-source `yfinance` library and is used for this course project only. The skill package contains no market data. The cached snapshot in `evidence/examples/` is included only as evidence of the workflow's output for this course.

The code is released under the MIT License (`option_pricing/LICENSE`). The pricing methods follow the IEDA4000H lectures. The package was built with WorkSwarm and with Claude's help.
