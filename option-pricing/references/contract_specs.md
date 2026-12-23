# contract_specs - brief

Script: `scripts/contract_specs.py`. A shared module, not a step. Imported by `fetch_data.py` and `validate_inputs.py`.
Run `python scripts/contract_specs.py` to print the rule, the option-root table and the limitations.

## GOAL
Be the one place where product conventions, assumptions and limitations live, so the two scripts cannot disagree
and the limitations can be quoted from one source.

## INPUTS
None at run time. It holds the tables: `EUROPEAN_CASH_INDEX`, `PLAIN_TICKER_RE`, `INDEX_DIVIDEND_PROXY`, `ROOT_SPEC`, `LIMITATIONS`.

## METHOD
1. Index in `EUROPEAN_CASH_INDEX` (`^SPX`, `^GSPC`, `^XSP`, `^NDX`, `^RUT`): European, cash settled, multiplier 100; priced only if its option roots are in `ROOT_SPEC`.
2. Plain 1 to 5 letter ticker: American, physically settled, 16:00 New York close, its own root is its spec; multiplier 100 only if `contractSize` is REGULAR.
3. Anything else, including `^VIX`: unknown, facts null, never guessed (rows held back as `ASK / UNKNOWN_ROOT`).
`ROOT_SPEC` gives each root's expiry-fixing time: `SPX`, `NDX`, `RUT` AM (09:30); `SPXW`, `NDXP`, `RUTW`, `XSP` PM (16:00).

## OUTPUT
The printed tables and the `LIMITATIONS` list. Nothing is written to a run folder.

## BOUNDARIES
- To support a new product, change this file only, then re-run the self-tests.
- Change it only when the user asks, and say so in the final reply.
- Do not add a root or an index without a source (an exchange specification page).

## CHECKS
- `python scripts/validate_inputs.py --selftest` passes (it covers `product_spec` for SPY, SPXW, AAPL, NDX/NDXP, RUT/RUTW, XSP, VIX, unknown roots).
- The limitations quoted in the final write-up match the `LIMITATIONS` list.
