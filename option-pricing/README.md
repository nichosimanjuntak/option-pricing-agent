# option-pricing: an option-pricing review team for JiuwenSwarm (Team Skill)

## What it does for you

You name one or more tickers and an expiry window. The skill downloads the free option quotes from Yahoo Finance,
prices every usable contract with two models, checks the quotes against no-arbitrage rules, and gives you one table
saying which quotes are consistent and which need a second look, with the reason for each.

- **Example input:** "Use the option-pricing team skill. Tickers: SPY, ^SPX. Expiry window: 2026-12-14 to 2027-01-15."
- **What you get back:** a decision table with one row per contract (13,291 rows in that example). Of the 4,902
  contracts priced, 3,706 were consistent, 67 broke a no-arbitrage rule at their own bid and ask, and 170 had
  biased implied volatilities because the spot did not match the quotes.
- **One limitation:** it uses one free snapshot with no quote timestamps, so a quote that breaks a rule may simply be
  stale. The output is a consistency check, not a fair value and not trading advice.

You approve twice: once before anything is priced (Gate 1), once before the results are accepted (Gate 2).

**Cost:** the data is free (Yahoo Finance through `yfinance`). The only cost is the model tokens your WorkSwarm
agents use; a full run used the DeepSeek model provided for the course. No paid data or API key is needed.


**Finance user, task and supported scope:**
An analyst or student who wants option prices, implied volatilities and a data-quality and no-arbitrage review for
listed options on tickers and an expiry window they name. A Leader and six teammates fetch public option chains,
validate them, price them with two methods (CRR binomial tree and Black-Scholes), check them independently against
model-free no-arbitrage rules, reconcile everything into one decision table, and have a Reviewer recheck the whole
run from the raw files. Two human gates decide what is priced and what is accepted. Scope is set by
`scripts/contract_specs.py` (run it to print the rule, the option-root table and the limitations): plain US
equity/ETF tickers (American) and `^SPX`, `^GSPC`, `^XSP`, `^NDX`, `^RUT` (European, cash-settled). USD only.

**Required software/model access and tested versions:**
JiuwenSwarm / WorkSwarm with team skills (Cluster mode) and an agent that can read and write files and run shell
commands. Python 3.9+, pandas and numpy (no scipy); exact tested versions in `requirements-lock.txt`. `yfinance` for step 0 only. Tested on SPY / ^SPX; the scripts'
self-tests cover ^NDX, ^RUT, ^XSP and plain tickers.

**Input files/fields, units, sources, and data-access instructions:**
Only two inputs from the user: tickers (Yahoo symbols) and a first and last expiry date. Data come from Yahoo Finance
via `yfinance`: option chains, the spot (live quote read before and after every chain), the `^IRX` 13-week rate and a
trailing dividend yield (an index uses its ETF's yield). Retrieval times are recorded in each run folder. If Yahoo is
unreachable, nothing is invented.

**How to start: exact command or skill invocation:**
Try it offline first, without WorkSwarm, internet or market hours: the
[offline replay](https://github.com/nichosimanjuntak/option-pricing-agent#test-without-network-or-market-hours-cached-example)
reruns a cached SPY/^SPX snapshot. It also shows
[a Gate 1 rule change and a Gate 1 where no contract qualifies](https://github.com/nichosimanjuntak/option-pricing-agent#try-a-gate-1-rule-change-offline).
Install this folder as a team skill in WorkSwarm (Skills > import the folder; then `/teamskills validate <absolute path> --type teamskills`).
In a new task in Cluster mode: "Use the option-pricing team skill. Tickers: QQQ, ^NDX. Expiry window: 2026-12-14 to 2027-01-15."
Command line, for reproducing without agents (from this folder, after `pip install -r requirements.txt`):
```
python scripts/fetch_data.py --tickers QQQ ^NDX --start 2026-12-14 --end 2027-01-15
python scripts/validate_inputs.py --run <RUN_DIR>
# Gate 1: human approves inputs and rows (record the fingerprint printed in validation_report.md)
python scripts/pricing_1.py --run <RUN_DIR> --gate1-approved
python scripts/pricing_2.py --run <RUN_DIR> --gate1-approved
python scripts/checks.py --run <RUN_DIR>
python scripts/reconcile.py --run <RUN_DIR>
python scripts/review.py --run <RUN_DIR>
# Gate 2: human accepts or changes the decision table
```

**One small example and its expected checks:**
Run the six self-tests first (no network needed): `validate_inputs.py --selftest`, `pricing_1.py --selftest`,
`pricing_2.py --selftest`, `checks.py --self-test`, `reconcile.py --selftest`, `review.py --selftest`. All must pass
(they include the Lecture 15 benchmark: call 10.45, put 5.57, and regression tests such as a contract repeated
in the raw chain, which must appear twice, flagged and never priced).

**Did it work? What a successful run looks like:**
At Gate 2 the Leader shows a "result at a glance" table. This excerpt is from the example run above
(real Yahoo data, 14 Dec 2026, 17:12 UTC, during US market hours):

| Result | SPY | ^SPX | Total |
|---|---:|---:|---:|
| Consistent | 686 | 3,020 | 3,706 |
| Consistent, D warning | 46 | 433 | 479 |
| Untested | 42 | 267 | 309 |
| One model flag / Models disagree | 42 | 129 | 171 |
| Spot mismatch (IV and Greeks biased) | 170 | 0 | 170 |
| Rule-breaking quotes | 15 | 52 | 67 |
| Held back at Gate 1 (with reason) | 2,685 | 5,704 | 8,389 |

Reviewer verdict: PASS with warnings (0 FAIL). The full run (raw data and every output) and screenshots are in the
[project repository](https://github.com/nichosimanjuntak/option-pricing-agent) under `evidence/`.
Your own run is saved in your WorkSwarm workspace under `runs/<TICKERS>_<UTC time>/`; the final table is
`output/4_reconcile/decision_table.csv`.

**Output files and what they mean:**
Each run creates `runs/<TICKERS>_<UTC time>/` with `raw/` and `output/{1_intake,2_pricing,3_check,4_reconcile,5_review}/`.
Seven CSV files: `approved_rows.csv` (the Gate 1 handoff; its sha256 is recorded with the human's approval),
`validated_inputs.csv` (every contract with status, evidence, `approved`, `hold_reason`), `CRR_prices.csv`,
`BS_prices.csv`, `checks_D.csv`, `decision_table.csv` (the final table: every contract with category, finding,
action, evidence, limitation; held-back rows stay) and `review_checks.csv`. Gate records: `gate1_decision.md`, `gate2_decision.md`.

Gate 1 rules: the user approves the row rules (minimum days to expiry, out-of-the-money only) at Gate 1. Agent A writes them to `validation_log.json` (`gate1.rules`); B and C both read them from there, and the Reviewer checks this (R18). If no contract passes the rules, the report explains each filter and asks which one to change; nothing is priced until then.

**How to verify/reproduce the important result:**
The arbitrage-checker never reads the pricing outputs, so it is an independent method. The reconciler reports an
integrity status (all steps read the same approved file). The Reviewer (`review.py`) rechecks the run from the raw
files with its own code (Black-Scholes, implied-vol solver, CRR tree, bid-ask parity feasibility): row conservation,
the hash chain from the human's Gate 1 approval to every step, every category, every value copied into the decision
table against its source, required prices and IVs present and valid, and a seeded sample of rows recomputed.
A Reviewer PASS means the pipeline did what it says with its inputs; it does not show the inputs or quotes are right.
All results are consistency diagnostics under the stated inputs and tolerances, not proof of a tradable arbitrage.

**Known failures and limitations:**
Missing or empty input: if a ticker has no options, or no expiry inside the window, `fetch_data.py` stops for that
ticker and lists the expiries Yahoo does have, so you can pick a window from that list. If no contract passes the
Gate 1 filters, the report says which filter removed them and asks which one to change; nothing is priced.
See `contract_specs.LIMITATIONS`. In short: one flat rate and one trailing dividend yield; no discrete dividends;
Yahoo option quotes carry no timestamp (the spot is read before and after each chain to measure the gap, not remove
it); `^VIX` is not supported (its options are on the VIX forward) and is held back as UNKNOWN_ROOT.

**Reused work, AI assistance, license, and attribution:**
Built with WorkSwarm and Claude assistance. Methods follow HKUST IEDA4000H Lectures 14 to 16. License: MIT (see `LICENSE`).

**openJiuwen GitHub link; public project version:**
https://github.com/openJiuwen-ai/jiuwenswarm
Project repository (with the offline replay and two cached example runs): https://github.com/nichosimanjuntak/option-pricing-agent
Skill version: 1.0.1 (the version registered on Agentic Hub). Author: Nicholas Bungaran Martua.

## Files
- `SKILL.md`: team entry (roles, scope, team table, gates, rules).
- `roles/`: one file per teammate (`intake-validator`, `crr-pricer`, `bs-pricer`, `arbitrage-checker`, `reconciler`, `reviewer`).
- `workflow.md`: flowchart, steps with quality gates, acceptance criteria. `bind.md`: budgets, behaviour rules, failure handling.
- `dependencies.yaml`: tools the team needs.
- `scripts/`: the code; `contract_specs.py` is the shared assumptions module.
- `references/`: one six-part brief (GOAL, INPUTS, METHOD, OUTPUT, BOUNDARIES, CHECKS) per script.
- `requirements.txt`, `LICENSE`, `.gitignore`.
