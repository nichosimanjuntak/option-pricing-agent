# Workflow: option-pricing team

## Overview
Mixed architecture, one pattern per stage:
- **Stages 0-1, pipeline:** the Leader fetches, then intake-validator works on the fetch.
- **Stage 2, cross-check:** crr-pricer, bs-pricer and arbitrage-checker run in parallel and are isolated. None may
  read another's output. Two pricing methods and one model-free check give three independent views of the same
  approved quotes.
- **Stages 3-4, pipeline:** the reconciler sees all three; the reviewer sees everything plus the raw files.

Two human gates. The Leader asks them, writes the record, and never answers them itself.

```mermaid
flowchart TD
    U[User: tickers + expiry window] --> L0[Leader: fetch_data.py]
    L0 --> A[intake-validator: validate_inputs.py]
    A --> G1{Gate 1: human approves inputs and rows}
    G1 -- change a row rule --> A
    G1 -- reject inputs --> L0
    G1 -- approve: gate1_decision.md + sha256 --> B[crr-pricer: pricing_1.py]
    G1 -- approve --> C[bs-pricer: pricing_2.py]
    G1 -- approve --> D[arbitrage-checker: checks.py]
    B --> E[reconciler: reconcile.py]
    C --> E
    D --> E
    E --> R[reviewer: review.py]
    R --> G2{Gate 2: human accepts or asks for changes}
    G2 -- accept: gate2_decision.md --> F[Leader: final reply]
    G2 -- re-fetch: new run folder --> L0
```

## Detailed Steps

### Step 0: Fetch
- **Executor:** Leader (needs the internet; no teammate).
- **Input:** tickers and expiry window from the user.
- **Output:** a new run folder `runs/<TICKERS>_<UTC time>/` with `raw/` (chains, spot readings, `pricing_params.json`).
- **Mode:** serial.
- **Quality gate:** exit 0; last line `RUN_DIR=...`; every requested ticker in `raw/pricing_params.json`. Tell the
  user the fetch time (New York) and the spot source. If Yahoo is unreachable, print the command for the user; never
  invent data.

### Step 1: Intake
- **Executor:** intake-validator.
- **Input:** `$RUN/raw/`.
- **Output:** `$RUN/output/1_intake/`: `approved_rows.csv` (proposal), `validated_inputs.csv`, `validation_report.md`, `validation_log.json`.
- **Mode:** serial.
- **Quality gate:** handoff `exit_code: 0` and `next_step_ready: true`; approved + held back = all rows.

### Gate 1: inputs and row selection
- **Executor:** human, asked by the Leader (SKILL.md "Gate 1").
- **Input:** `validation_report.md`.
- **Output:** `output/1_intake/gate1_decision.md` with time, what was approved, the user's words and
  `- approved_rows.csv sha256: <value>` (copied from the report's "Fingerprint of this proposal" line).
- **Mode:** wait for the user. Nothing in stage 2 starts before an explicit approval.
- **Quality gate:** the recorded sha256 equals `validation_log.json` `gate1.approved_rows_sha256`. A rule change
  re-runs step 1 and asks again.

### Step 2: three independent views (parallel)
- **Executors:** crr-pricer (`pricing_1.py --gate1-approved`), bs-pricer (`pricing_2.py --gate1-approved`),
  arbitrage-checker (`checks.py`).
- **Input:** `$RUN/output/1_intake/` only.
- **Output:** `2_pricing/CRR_*`, `2_pricing/BS_*`, `3_check/checks_D*`.
- **Mode:** **parallel, isolated.** Each teammate gets only its own Inline Persona, its brief and `$RUN`. None
  reads another's output: the checker never opens `2_pricing/`, and the pricers never open each other's files or `3_check/`.
- **Quality gate:** all three handoffs `exit_code: 0`, `next_step_ready: true`, and `approved_rows_sha256` equal to
  `gate1_decision.md`. A teammate that fails or times out is dispatched once more (bind.md); step 3 waits for all three.

### Step 3: Reconcile
- **Executor:** reconciler.
- **Input:** `1_intake/`, `2_pricing/`, `3_check/`.
- **Output:** `4_reconcile/decision_table.csv`, `reconcile_summary.md`, `reconcile_log.json`.
- **Mode:** serial, after all of step 2.
- **Quality gate:** exit 0 and `Integrity: OK`. On `Integrity: FAILED` (exit 2) the run continues to the Reviewer,
  and Gate 2 opens with the failure.

### Step 4: Review
- **Executor:** reviewer.
- **Input:** `$RUN/raw/` and every output, including `gate1_decision.md`.
- **Output:** `5_review/review_checks.csv`, `review_summary.md`, `review_log.json`.
- **Mode:** serial, after step 3.
- **Quality gate:** exit 0 (no FAIL) or 2 (FAIL). Either way the verdict goes to Gate 2; a FAIL is shown first.

### Gate 2: accept the review
- **Executor:** human, asked by the Leader (SKILL.md "Gate 2").
- **Input:** `reconcile_summary.md`, `review_summary.md`.
- **Output:** `output/4_reconcile/gate2_decision.md` with each question, the user's answer and the accepted categories.
- **Mode:** wait for the user.
- **Quality gate:** the user's own words recorded. A request for a corrected spot is a new fetch (step 0, new run folder).

## Acceptance Criteria
- One `decision_table.csv` row per raw contract, each id once; held-back rows kept with their reason.
- Hash chain intact: the sha256 approved at Gate 1 equals what crr-pricer, bs-pricer, arbitrage-checker, reconciler
  and reviewer recorded (Reviewer checks R4 and R14 PASS).
- Stage 2 isolation respected: the checker's log states it read market quotes only.
- `Integrity: OK`, and the Reviewer's verdict shown before the Gate 2 questions.
- `gate1_decision.md` and `gate2_decision.md` hold the user's own words; no gate passed by an agent.
- Every gate message and the final reply start with "In plain words" bullets, then "Technical details" (SKILL.md "How to talk to the user at the gates");
  the plain part adds no number and hides no FAIL or WARN.
