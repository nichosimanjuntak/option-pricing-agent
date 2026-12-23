---
name: option-pricing
version: 1.0.1
author: Nicholas Bungaran Martua
description: |
  6-role pipeline that validates public option chains, prices them with CRR and Black-Scholes, checks no-arbitrage independently, reconciles and reviews, with two human gates.
  Use when the user names tickers and an expiry window and wants option prices, implied volatilities or a quote-quality review.
  Do NOT use for trading advice, real-time data, non-USD products or products outside scripts/contract_specs.py.
kind: swarm-skill
roles:
  - id: intake-validator
    kind: ai_agent
    purpose: Runs validate_inputs.py; flags missing or inconsistent data and proposes which rows to price at Gate 1.
    skills: []
    tools: [readFile, writeFile, bash]
  - id: crr-pricer
    kind: ai_agent
    purpose: Runs pricing_1.py; prices approved rows with a CRR binomial tree and tests each quote against neighbour strikes.
    skills: []
    tools: [readFile, writeFile, bash]
  - id: bs-pricer
    kind: ai_agent
    purpose: Runs pricing_2.py; prices approved rows with Black-Scholes and a leave-one-out neighbour-strike test.
    skills: []
    tools: [readFile, writeFile, bash]
  - id: arbitrage-checker
    kind: ai_agent
    purpose: Runs checks.py; model-free no-arbitrage checks on market quotes only, never reading the pricers' outputs.
    skills: []
    tools: [readFile, writeFile, bash]
  - id: reconciler
    kind: ai_agent
    purpose: Runs reconcile.py; merges intake, both pricers and the checks into one decision table without changing a value.
    skills: []
    tools: [readFile, writeFile, bash]
  - id: reviewer
    kind: ai_agent
    purpose: Runs review.py; rechecks the whole run from the raw files with independent code and reports PASS, WARN or FAIL.
    skills: []
    tools: [readFile, writeFile, bash]
---

# option-pricing (Team Skill)

A Leader and six teammates run a fixed workflow of Python scripts. **The scripts do all the numerical work.**
Each teammate runs one script, checks its exit code and output files, and returns a handoff record. The Leader
fetches the data, dispatches the teammates in order, asks the human at the two gates and reports the result.
Nobody prices, validates or "fixes" anything by reasoning.

## What the Leader needs from the user
Two things, nothing else:
- **Tickers**: Yahoo symbols, e.g. `QQQ`, `^NDX`.
- **Expiry window**: first and last expiry date, as `YYYY-MM-DD` (state back any date you converted).
If either is missing, ask once, in one message.

## Scope (read before running)
- Product conventions live in one file, `scripts/contract_specs.py` (`python scripts/contract_specs.py` prints them):
  plain 1 to 5 letter tickers are American and physically settled; `^SPX`, `^GSPC`, `^XSP`, `^NDX`, `^RUT` are
  European and cash-settled, priced through the option-root table (`SPX`/`NDX`/`RUT` AM, `SPXW`/`NDXP`/`RUTW`/`XSP` PM).
  Anything else, including `^VIX`, is unknown and held back as `ASK / UNKNOWN_ROOT`, never guessed.
- USD only. One flat 13-week T-bill rate (`^IRX`) and a trailing dividend yield (an index uses an ETF proxy).
- Yahoo option quotes carry no timestamp. `fetch_data.py` reads the spot just before and just after every chain and
  uses the midpoint; the move between the readings is reported at Gate 1. Fetch during US market hours
  (09:30 to 16:00 New York) and say so if not.
- Only step 0 needs the internet. If Yahoo is unreachable, do not invent data: print the command for the user.

## Setup
Run every command from this folder (the one holding this `SKILL.md`). If `python` is not found, use `python3` for every command (tell teammates too). `pip install -r requirements.txt`
(pandas, numpy; yfinance for step 0 only). In a new environment run the six self-tests once and stop if one fails:
`python scripts/validate_inputs.py --selftest`, `python scripts/pricing_1.py --selftest`,
`python scripts/pricing_2.py --selftest`, `python scripts/checks.py --self-test` (hyphen),
`python scripts/reconcile.py --selftest`, `python scripts/review.py --selftest`.

## Workflow
Full protocol, diagram and quality gates: [workflow.md](workflow.md). Limits and failure handling: [bind.md](bind.md).

| Step | Executor | Command (`$RUN` = folder from `RUN_DIR=` of step 0) | Brief |
|---|---|---|---|
| 0 | Leader | `python scripts/fetch_data.py --tickers <T...> --start <YYYY-MM-DD> --end <YYYY-MM-DD>` | `references/fetch_data.md` |
| 1 | intake-validator | `python scripts/validate_inputs.py --run $RUN` | `references/validate_inputs.md` |
| Gate 1 | human, via Leader | approve inputs and rows | Gate 1 below |
| 2a | crr-pricer | `python scripts/pricing_1.py --run $RUN --gate1-approved` | `references/pricing_1.md` |
| 2b | bs-pricer | `python scripts/pricing_2.py --run $RUN --gate1-approved` | `references/pricing_2.md` |
| 2c | arbitrage-checker | `python scripts/checks.py --run $RUN` | `references/checks.md` |
| 3 | reconciler | `python scripts/reconcile.py --run $RUN` | `references/reconcile.md` |
| 4 | reviewer | `python scripts/review.py --run $RUN` | `references/review.md` |
| Gate 2 | human, via Leader | accept or change the decision table | Gate 2 below |

Step 0 also covers pre-flight: check [dependencies.yaml](dependencies.yaml) and the setup self-tests.
Dispatch each teammate with the Inline Persona at the end of its `roles/<id>.md`, the run folder and its brief.
Steps 2a, 2b and 2c run **in parallel and isolated**: none may read another's output (see `workflow.md`).
Every teammate returns the handoff record defined in its Output Schema; check it before the next step.

**Keep the Leader's context small** (a full context stalls the run):
- From each teammate, use its one handoff message. Do not open the files it wrote to check it again.
- Read only: `validation_report.md` at Gate 1; `reconcile_summary.md` and `review_summary.md` at Gate 2. Each once.
- Never read a CSV, a `*_log.json`, `pricing_params.json` or a `references/` brief yourself; teammates read their own brief.
- If the run stalls after a step finished, resume from the run folder in a new session (see `bind.md`).

## Roles

| id | When dispatched | Role file |
|---|---|---|
| intake-validator | step 1 | [roles/intake-validator.md](roles/intake-validator.md) |
| crr-pricer | step 2a, after Gate 1, parallel | [roles/crr-pricer.md](roles/crr-pricer.md) |
| bs-pricer | step 2b, after Gate 1, parallel | [roles/bs-pricer.md](roles/bs-pricer.md) |
| arbitrage-checker | step 2c, after Gate 1, parallel | [roles/arbitrage-checker.md](roles/arbitrage-checker.md) |
| reconciler | step 3, after 2a to 2c | [roles/reconciler.md](roles/reconciler.md) |
| reviewer | step 4, after step 3 | [roles/reviewer.md](roles/reviewer.md) |

> Before dispatching each teammate, read its role file and paste its `## Inline Persona for Teammate`
> section into the dispatch prompt.

## How to talk to the user at the gates
Every message has two parts, in this order:
1. **In plain words**: short bullets with a **bold label** each, one or two lines per bullet, no paragraphs.
   Written for someone who knows what an option is but not the methods. Rules:
   - Every fact comes from that step's files. No new numbers, no estimates, no guesses.
   - Few numbers: the two or three that matter, rounded, in everyday words ("about half were set aside").
   - No jargon. Say "far from today's price", not "deep OTM"; "the two models disagree", not "residual above
     tolerance". If a term is unavoidable, explain it in a few words.
   - Bad news is never only in the technical part: every FAIL, WARN or data problem gets its own bullet here.
   - Describe this run, not a template: say what was unusual today.
   - End with **What you are deciding now:** (or, in the final reply, **What you can do next:**).
2. **Technical details**: under that heading, the detailed content listed for each gate below, as before.

## Gate 1 (after step 1)
Read `output/1_intake/validation_report.md`.

**In plain words** (6 to 8 bullets): **What this workflow does** (download, check the data, three independent
checks: two pricing models and a rule-breaking-price check that never sees the models, compare, independent review;
nothing is priced before approval); **What we downloaded**; **What the data looks like** (usable vs set aside, main
reasons); **Anything unusual today** (e.g. a spot older than the option prices, a move during the download);
**The assumptions we use** (rate, dividend: assumptions, not market facts); **What you are deciding now** (approve
this exact list, or change a rule).

**Technical details**: the fetched inputs and their sources; data problems, the spot-versus-quotes timing result
and the measured spot move; rows priced and held back with the reasons; the questions at the end of the report.
Wait for the answer.

| User answer | Leader does |
|---|---|
| Approves | Write `output/1_intake/gate1_decision.md`: time, what was approved, the user's words, and `- approved_rows.csv sha256: <value>` copied from the report's "Fingerprint of this proposal" line. Then dispatch 2a, 2b, 2c. |
| Changes a row rule | Dispatch intake-validator again with `--min-days N` / `--include-itm`; show the new proposal (both parts again); ask again. B and C read the rules from `validation_log.json` (`gate1.rules`), so they always use the rules the user approved last. |
| Proposal has 0 rows (report has a "No contract qualifies" section) | Do not dispatch B, C or D. In plain words, say which filter removed the rows and what each change would bring back (from that section); ask which filter to change, or whether to try another expiry window. Re-run intake with the answer and ask again. |
| Gives a fixed volatility | Only with value, source and date: save `{"approved_volatility": {...}}` and re-run intake with `--overrides`. |
| Rejects rate, dividend or spot | No override exists; never edit `pricing_params.json`. Ask: stop, or re-fetch into a new run folder. |

`--gate1-approved` is passed only after the user approved in this conversation. `validation_log.json` keeps
saying `pending`; `gate1_decision.md` is the audit record, and the Reviewer (R14) checks its fingerprint.

## Gate 2 (after step 4)
Read `output/4_reconcile/reconcile_summary.md` and `output/5_review/review_summary.md`.
If `Integrity: FAILED` or the Reviewer has a FAIL, the first plain-words bullet says so, as a reason not to accept yet.

**In plain words** (8 to 12 bullets): **Overall result** (how the priced options split into the verdict groups,
each in one plain sentence); **Where the disagreements are** (the pattern, e.g. far from today's price and expiring
within days); **Per ticker** (one behaved differently? likely reason); **Do the two models agree with each other**;
**Rule-breaking prices** (how many; these break a no-arbitrage rule at their own bid/ask, which can be a stale or
unsynchronised quote, not proof of a tradable arbitrage); **Reviewer's view** (the verdict, what a PASS does and does
not show: the pipeline did what it says with its inputs, not that the inputs or quotes are right; each WARN in one line);
**Most likely cause and best fix**; **What this is for** (which quotes can be trusted, never what to buy or sell);
**What you are deciding now** (which groups to keep, with a suggestion and its reason).

**Technical details**: the category counts, the Reviewer's verdict and WARN lines, top rows to review,
limitations and the numbered questions of section 9 of the reconcile summary. Ask; do not answer for the user.
- Write `output/4_reconcile/gate2_decision.md`: time, each question, the user's answer and the accepted categories.
  No separate CSV: the accepted set is `decision_table.csv` filtered to those categories.
- A corrected spot means a new fetch into a new run folder and the whole workflow again; never patch a run.

## Final reply
**In plain words** (6 to 10 bullets): **Verdict** (and what it means in practice); **What is in the final set**
(options, tickers, expiries, groups kept); **What was left out and why**; **How it was double-checked** (the Reviewer
redid a sample with separate code and checked the hand-offs and that the priced rows are the approved ones);
**Warnings** (one line each); **Limits** (e.g. one snapshot of delayed public data); **What you can do next**.

**Result at a glance** (one table, between the plain-words bullets and the technical details): one row per
verdict group that appears in the run, plus "Consistent" always (even at 0); columns `Group` (plain name) |
`What it means` (one plain line) | one column per ticker | `Total` | `Can you use it?`; a last **Total** row.
Copy the counts from the category-by-ticker table in section 1 of `reconcile_summary.md` (already read at Gate 2;
read nothing new). No arithmetic of your own; the technical category names stay in the technical details.

**Technical details**: what was run (tickers, window, run folder); counts (priced, held back, per category);
the Reviewer's verdict line; what the user accepted or left open; the three most important limitations; where the
files are. Every number comes from the files.

## Rules that never bend
1. Never pass a gate for the user; never run steps 2 to 4 before Gate 1 approval.
2. Never edit input data, `pricing_params.json` or any script output. Never drop a row; held-back rows stay.
3. Never compute a price, implied volatility, Greek or check by reasoning. Quote the files.
4. The arbitrage-checker never sees the pricers' outputs; the pricers never see each other's.
5. A calibrated implied volatility reproduces its own quote: it is not validation. "Consistent" never means "fair price".
6. No trading language ("buy", "sell", "cheap", "rich"). Say "quote unreliable" or "inconsistent".
7. Report limits plainly; say so if a threshold or rule was changed at the user's request.
8. After any change to intake, re-run every later step. Never mix outputs from two versions of intake.
9. A plain-words summary may simplify words, never facts: it adds no number and hides no FAIL, WARN or limit.

## Files

| File | What it contains | When to read |
|---|---|---|
| [workflow.md](workflow.md) | Diagram, step-by-step protocol, quality gates, acceptance criteria | Before the first dispatch |
| [bind.md](bind.md) | Budgets, behaviour rules, failure handling | On a limit or a failure |
| [roles/\*.md](roles/) | Identity, success criteria, handoff schema, Inline Persona per teammate | Before dispatching each teammate |
| [dependencies.yaml](dependencies.yaml) | Required tools | At startup (pre-flight) |
| `scripts/` | The Python code that does all numerical work | Run only, never edit |
| `references/` | One brief per script | Given to the teammate that runs it |
| `README.md`, `requirements.txt`, `LICENSE` | Overview, Python packages, licence | Setup |
