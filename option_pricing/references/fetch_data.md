# fetch_data (step 0) - brief

Script: `scripts/fetch_data.py`. Run by the main agent, no sub-agent. Writes a new `runs/<TICKERS>_<UTC time>/`.

## GOAL
Download raw public option chains for the tickers and expiry window the user named, and record the
inputs the later steps need. It does no cleaning and no pricing.

## INPUTS
- `--tickers` Yahoo symbols (`SPY ^SPX` or `SPY,^SPX`), `--start` and `--end` expiry dates (`YYYY-MM-DD`), optional `--out-root`.
- The internet (Yahoo Finance via `yfinance`). This is the only step that needs it.

## METHOD
`python scripts/fetch_data.py --tickers SPY ^SPX --start 2026-11-20 --end 2026-12-31`
- Contract facts and the dividend proxy come from `scripts/contract_specs.py` (one rule, shared with step 1).
- Risk-free rate: `^IRX` 13-week T-bill, one flat rate. Dividend: trailing yield (an index uses its ETF proxy).
- Anything that cannot be sourced is written as null with status MISSING, never guessed.
- Spot timing: the spot is read just before and just after every chain download (Yahoo live quote
  `regularMarketPrice` with its own timestamp; the 1-minute bar close is the fallback). The spot used is the
  midpoint of the two readings; the move between them is the measured timing uncertainty for that chain.

## OUTPUT
`<run>/run_request.json`; `<run>/raw/pricing_params.json`; `<run>/raw/<TICKER>/<EXPIRY>/` with
`chain_calls.csv`, `chain_puts.csv`, `spot.csv` (spot used, both readings, their times, the move, the download
time), `retrieval_log.json`, `notes.txt`; empty `output/` subfolders.
The last line printed is `RUN_DIR=<run folder>`: use it as `$RUN` for every later step.

## BOUNDARIES
- Never invent data when Yahoo is unreachable. Print the exact command for the user to run elsewhere.
- Never reuse or overwrite an existing run folder; every fetch is a new folder.
- Pass `--tickers`, `--start` and `--end` explicitly every time.

## CHECKS
- Exit code 0 and a `RUN_DIR=` line.
- `raw/pricing_params.json` exists and every requested ticker appears in it.
- State the fetch time to the user; outside 09:30 to 16:00 New York time, spot and quotes may be from different moments.
- State the spot source and the largest spot move during a chain download (printed at the end of the run).
