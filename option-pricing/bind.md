# Bind: boundaries and failure handling

## Resource Constraints
| Constraint | Value | Note |
|---|---|---|
| max_parallel_teammates | 3 | crr-pricer, bs-pricer and arbitrage-checker at stage 2; every other stage runs one teammate |
| total_wall_clock_budget | 30 minutes | excluding the time waiting for the human at Gate 1 and Gate 2; the scripts themselves run in about 2 minutes for 10,000 contracts |
| total_token_budget | 600000 | estimate for one run with seven agents (a single-agent run used about 86,000 tokens in one reply); revise after the first team run |
| per_teammate_retries | 1 | one re-dispatch after a failure or timeout, then stop |

## Behavioral Constraints
- The Leader dispatches, asks the gates and reports. It never writes a number, a finding or a check of its own.
- Every number in any message comes from a file a script wrote. No agent computes, estimates or rounds a price,
  implied volatility, Greek or check by reasoning.
- No agent passes a gate for the user. `--gate1-approved` is used only after the user approved in this conversation.
- Stage 2 isolation: the arbitrage-checker never reads `2_pricing/`; crr-pricer and bs-pricer never read each
  other's files or `3_check/`. Teammates receive only their own persona, their brief and the run folder.
- No agent edits raw data, `pricing_params.json` or another role's output. No row is ever dropped.
- Any change to intake re-runs every later role. Outputs from two versions of intake are never mixed.
- A re-fetch is always a new run folder; an existing run is never patched.
- No trading language. FAIL means "quote unreliable or inconsistent", never "trade this".
- Small context: each teammate sends the Leader one message (its handoff record). Agents read summaries, never whole
  CSVs or JSON logs, and never re-read a file already in their context. The Leader must stay well below the model's
  context limit: platform context compression mid-run can stall the Leader.

## Failure Handling
| Situation | Handling |
|---|---|
| A script exits non-zero | The teammate quotes the message in its handoff (`exit_code`, `warnings`). It does not retry the same command or work around it. The Leader re-dispatches once only if the cause is transient (timeout, interrupted run); otherwise it stops and tells the user which role failed and why. |
| Teammate timeout or malformed handoff (missing fields, numbers not traceable to a file) | Re-dispatch once with the same persona. A second failure stops the run; the Leader reports the role and the last message, and does not take over the role's work. |
| Gate 1 not approved | Stage 2 does not start. `pricing_1.py` exits 1 and `pricing_2.py` exits 2 by design if called without approval. |
| sha256 mismatch (a handoff's `approved_rows_sha256` differs from `gate1_decision.md`) | Stop before stage 3: intake changed after approval. Re-run stage 2 on the approved file, or ask the user to approve the new proposal. |
| `Integrity: FAILED` from the reconciler, or a Reviewer FAIL | Continue to Gate 2 and open it with the failure as a reason not to accept yet. Nothing is corrected silently. |
| Yahoo unreachable at step 0 | Do not invent data. Print the exact fetch command for the user and continue from the run folder they return. |
| Input overscale (many tickers or a long expiry window, so many chains to fetch and long agent context) | The Leader states the size at step 0 (expiries x tickers) and suggests splitting it into several runs. Teammates read summaries (`*_summary.md`, `*_report.json`), never whole CSVs, into their context. |
| Leader stalls after a teammate finished (for example during platform context compression) | Every result is a file. In a new session, the Leader resumes at the next gate from the run folder: read `reconcile_summary.md` and `review_summary.md` and present Gate 2; never re-run finished steps. |
| Unknown product (for example ^VIX) | Rows are held back as `ASK / UNKNOWN_ROOT`. Say so plainly; supporting a product means changing `scripts/contract_specs.py` only. |
