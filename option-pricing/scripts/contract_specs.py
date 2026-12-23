#!/usr/bin/env python3
"""
contract_specs.py - the ONE place where the workflow's product conventions, assumptions and limitations live.

Used by fetch_data.py (contract facts per ticker, dividend proxy) and validate_inputs.py (option-root specs).
Nothing else in the pipeline hard-codes a ticker. To support a new product, change this file only.

    python scripts/contract_specs.py        # print the spec tables and the limitations

THE RULE (applied to every ticker the user asks for)
  1. Index in EUROPEAN_CASH_INDEX  -> European, cash settled, multiplier 100.
                                      It is priced only if its option roots are in ROOT_SPEC (they carry the
                                      AM/PM expiry-fixing time); otherwise intake asks (UNKNOWN_ROOT).
  2. Plain 1-5 letter ticker       -> American, physically settled, expires at the 16:00 New York close;
                                      its own root is its spec. Multiplier 100 only if contractSize=REGULAR.
  3. Anything else                 -> unknown. Facts are written as null and never guessed.

Sources of the root table: Cboe and Nasdaq product specification pages (SPX/SPXW, RUT/RUTW, XSP, NDX/NDXP),
read on 2026-11-26. AM = settlement value from opening prices on expiration day (taken as 09:30 New York);
PM = closing prices (16:00 New York).
"""
import re
from datetime import time

# ----------------------------------------------------------------------------- 1. ticker-level rule
# Cash-settled European index options. Other indices: unknown -> null.
EUROPEAN_CASH_INDEX = {"^SPX", "^GSPC", "^XSP", "^NDX", "^RUT"}

PLAIN_TICKER_RE = re.compile(r"[A-Z]{1,5}")      # listed US equity / ETF options


def contract_facts(sym, contract_size):
    """Contract terms for a ticker, from the rule above. Unknown -> None (Agent A must ask)."""
    if sym in EUROPEAN_CASH_INDEX:
        return {"exercise_style": "european", "settlement": "cash", "multiplier": 100,
                "basis": "Cboe/Nasdaq index option specs"}
    if PLAIN_TICKER_RE.fullmatch(sym):
        return {"exercise_style": "american", "settlement": "physical (shares)",
                "multiplier": 100 if contract_size == "REGULAR" else None,
                "basis": "standard US listed equity/ETF option; multiplier only if contractSize=REGULAR"}
    return {"exercise_style": None, "settlement": None, "multiplier": None,
            "basis": "unknown product - not guessed"}


# ----------------------------------------------------------------------------- 2. dividend proxy
# Index -> liquid ETF used ONLY as a dividend-yield proxy (an index has no dividend data on Yahoo).
# Indices not listed here get dividend status MISSING (not guessed).
INDEX_DIVIDEND_PROXY = {"^SPX": "SPY", "^GSPC": "SPY", "^XSP": "SPY",
                        "^NDX": "QQQ", "^RUT": "IWM", "^DJI": "DIA"}

# ----------------------------------------------------------------------------- 3. option-root table
#   root: (exercise style, settlement, series label, expiry-fixing time in America/New_York)
ROOT_SPEC = {
    "SPX":  ("european", "cash", "AM", time(9, 30)),
    "SPXW": ("european", "cash", "PM", time(16, 0)),
    "NDX":  ("european", "cash", "AM", time(9, 30)),    # standard monthly: Nasdaq official opening prices
    "NDXP": ("european", "cash", "PM", time(16, 0)),    # weekly/daily/month-end: official closing prices
    "RUT":  ("european", "cash", "AM", time(9, 30)),    # standard monthly: opening prices on expiration day
    "RUTW": ("european", "cash", "PM", time(16, 0)),    # weekly/daily: closing prices
    "XSP":  ("european", "cash", "PM", time(16, 0)),    # Mini-SPX, 1/10 of the SPX closing value
    "SPY":  ("american", "physical (shares)", "PM", time(16, 0)),
}


def product_spec(root, ticker):
    """(exercise style, settlement, series label, fixing time) for an option root, or None if unknown.
    A root outside ROOT_SPEC is accepted only as a plain ticker's own root (rule 2)."""
    if root in ROOT_SPEC:
        return ROOT_SPEC[root]
    if root and root == ticker and PLAIN_TICKER_RE.fullmatch(root):
        return ("american", "physical (shares)", "PM", time(16, 0))
    return None


# ----------------------------------------------------------------------------- 4. assumptions and limitations
LIMITATIONS = [
    "Contract style comes from one rule (see the top of contract_specs.py): plain 1-5 letter tickers are "
    "American, a fixed list of cash-settled indices are European, anything else is unknown and never guessed.",
    "An index is priced only if its option roots are in ROOT_SPEC (SPX, SPXW, NDX, NDXP, RUT, RUTW, XSP). "
    "Other roots are held back as UNKNOWN_ROOT.",
    "VIX is not in the specs database. VIX options (VIX, VIXW) are on the VIX forward, not spot VIX, and this "
    "pipeline prices from one spot and one dividend yield, so ^VIX is treated as an unknown product: "
    "contract facts null, dividend missing, rows held back.",
    "AM-settled roots (SPX, NDX, RUT) are timed from 09:30 New York; PM roots from the 16:00 close. When one "
    "expiry date holds both an AM and a PM root, the spot-timing check uses the first root it meets.",
    "Plain tickers are assumed to expire at the 16:00 close, with their own root as the option root. Adjusted "
    "contracts (digits in the root) cannot be parsed, and a contractSize other than REGULAR leaves the "
    "multiplier unknown; both are held back.",
    "Dividends are a continuous trailing yield. An index uses its ETF proxy's yield (INDEX_DIVIDEND_PROXY); "
    "discrete dividend dates are not modelled.",
    "USD only. One flat 13-week T-bill rate is used for every expiry.",
]


if __name__ == "__main__":
    print("RULE")
    print("  index in EUROPEAN_CASH_INDEX:", ", ".join(sorted(EUROPEAN_CASH_INDEX)))
    print("  plain ticker regex          :", PLAIN_TICKER_RE.pattern)
    print("\nOPTION ROOTS (root: style, settlement, series, fixing time)")
    for k, v in ROOT_SPEC.items():
        print(f"  {k:5s} {v[0]:9s} {v[1]:18s} {v[2]}  {v[3].strftime('%H:%M')}")
    print("\nDIVIDEND PROXY:", INDEX_DIVIDEND_PROXY)
    print("\nLIMITATIONS")
    for x in LIMITATIONS:
        print(" -", x)
