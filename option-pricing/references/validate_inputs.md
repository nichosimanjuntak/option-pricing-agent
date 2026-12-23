# Agent A (Intake) - brief

Script: `scripts/validate_inputs.py`. Writes to `<run>/output/1_intake/`.

## GOAL
Check everything `fetch_data.py` downloaded, flag what is missing or inconsistent, propose which rows
should be priced, and put the proposal to the human at Gate 1. A never drops or edits data.

## INPUTS (read-only)
- `<run>/raw/pricing_params.json`: risk-free rate, dividend yield, exercise style, multiplier per ticker.
- `<run>/raw/<TICKER>/<EXPIRY>/`: `chain_calls.csv`, `chain_puts.csv`, `spot.csv`, `retrieval_log.json`.
- Optional: a Gate-1 overrides JSON with an approved volatility per ticker (`--overrides`).

## METHOD
Run `python scripts/validate_inputs.py --run $RUN` (add `--min-days N`, `--include-itm`, `--overrides f.json` only after a Gate 1 change).
The script gives every contract one status (the highest applies):

| Status | Meaning |
|---|---|
| FLAG | data inconsistent: bound violation, symbol or contract-fact conflict, expired, duplicate |
| ASK | a required fact is missing, unknown or stale: rate, dividend, spot, unknown option root |
| EXCLUDE | no usable two-sided quote (zero bid, very wide spread) |
| INFER_IV | usable quote, no approved volatility, so B and C infer one |
| READY | usable quote and an approved volatility supplied |

It also runs a spot-versus-quotes timing check (put-call parity, European options only, so SPY is not
covered). Then the Gate 1 row rules, applied to usable rows: at least 2 days to expiry, and
out-of-the-money or at-the-money only (call: strike >= spot; put: strike <= spot).

If `spot.csv` carries before/after readings (current `fetch_data.py`), the report gets a "Spot timing measured
during the fetch" section and rows whose spot moved more than 0.05% during their chain's download get the NOTE
`SPOT_MOVED_DURING_FETCH` (information only; status unchanged). Older runs without these columns still work.

## OUTPUT (`output/1_intake/`)
- `validation_report.md`: the file you read out at Gate 1.
- `approved_rows.csv`: PROPOSED rows for B, C and D. Final only after the human approves. Its hash is the
  Gate 1 handoff that B, C, D and E record.
- `validated_inputs.csv`: every contract with status, reason codes, evidence, `approved` (True/False) and
  `hold_reason`. Usable rows (status INFER_IV/READY) are D's reference legs; rows with approved = False are the
  held-back rows E keeps. Nothing is ever deleted.
- `validation_log.json`: config, hashes, counts, per-expiry spot-alignment detail.

The report's Gate 1 proposal includes a "Fingerprint of this proposal" line: the sha256 of `approved_rows.csv`
(also in `validation_log.json`, `gate1.approved_rows_sha256`). The Leader copies it into `gate1_decision.md`
with the human's approval; it never computes it.

## WHAT TO TELL THE HUMAN (Gate 1)
1. The fetched inputs with their sources.
2. Dataset-level issues and the timing result (`SPOT_QUOTE_MISALIGNED` means spot and quotes come from different moments),
   plus the measured spot move per ticker from the "Spot timing" section.
3. Rows proposed versus held back, with the main hold reasons.
4. The questions at the end of the report, in plain words. Define "out-of-the-money" once.

A large held-back share is normal: in-the-money rows, contracts near expiry and contracts with no
quote are held back by design.

If no contract qualifies, the report has a "No contract qualifies" section and the script prints
`NO CONTRACT QUALIFIES`. Tell the human, per ticker, which filter removed the usable rows and how many
rows each change would bring back (for example a lower `--min-days`, or `--include-itm`), and ask which
filter to change. B, C and D are not dispatched until a new proposal is approved.

## BOUNDARIES
- Never change data, status or the Gate 1 rules yourself. A rule changes only when the human says so, and then you re-run the script.
- Never supply a missing rate, dividend or volatility.
- Contract facts follow one rule, kept in `scripts/contract_specs.py` and shared with `fetch_data.py`: a plain 1 to 5 letter ticker is American and its own root is its spec. The listed cash-settled indices (`^SPX`, `^GSPC`, `^XSP`, `^NDX`, `^RUT`) are European and priced through the root table (`SPX`, `SPXW`, `NDX`, `NDXP`, `RUT`, `RUTW`, `XSP`), which gives each root's AM or PM expiry-fixing time. Anything else is unknown.
- `UNKNOWN_ROOT` means the root has no spec (for example VIX, which is not in the specs database), so those rows cannot be priced. Say so; do not work around it.

## CHECKS
- Exit code 0. On `STRUCTURAL FAILURE` (exit 1) report the message and stop.
- Rows with approved = True in `validated_inputs.csv` are exactly `approved_rows.csv` (the script asserts that approved plus held back equals all rows).
- Every count you quote appears in `validation_report.md`.

## Limitations to state
Yahoo bid/ask carry no timestamp. The timing check does not cover SPY. Out-of-the-money-only removes the
in-the-money puts where early exercise matters most for SPY.
