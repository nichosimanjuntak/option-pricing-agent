#!/usr/bin/env python3
"""
Agent A (Intake): validate the output of fetch_data.py. Never drops or edits data.

Input: one run folder written by fetch_data.py
  <run>/raw/
      pricing_params.json                  (rate, dividend, contract facts, written by fetch_data.py)
      <TICKER>/<EXPIRY>/chain_calls.csv, chain_puts.csv, spot.csv, retrieval_log.json, notes.txt
--run <run folder> (the <TICKERS>_<time> folder made by fetch_data.py) reads <run>/raw and writes <run>/output/1_intake.
--raw may still be a raw folder itself or its parent (then the latest INPUT_run* folder is used).
No manual parameter file is needed. The only optional human file is a Gate-1 overrides file:
  {"approved_volatility": {"SPY": {"value": 0.20, "source": "...", "as_of": "YYYY-MM-DD"}}}

Usage:
  python scripts/validate_inputs.py --run runs/SPY_SPX_20261126T005500Z
  python scripts/validate_inputs.py --run runs/SPY_SPX_20261126T005500Z --min-days 5 --include-itm   # re-run after a Gate 1 rule change
  python scripts/validate_inputs.py --raw raw/INPUT_run20261123T120000Z --out outputs/intake/myrun   # old explicit form
  python scripts/validate_inputs.py --selftest

Outputs (default: <run>/output/1_intake/):
  validation_report.md   what Agent A reads out and asks at Gate 1: fetched inputs, issues, the proposed
                         row selection and the questions for the human
  approved_rows.csv      PROPOSED rows for B and C = usable rows that also pass the Gate 1 rules below
                         (becomes final only when the human approves in conversation)
  validated_inputs.csv   EVERY contract row + status, reason_codes, evidence, approved, hold_reason (nothing is
                         dropped). Usable rows = status INFER_IV/READY (D's reference legs); held-back rows =
                         approved False (Agent E keeps them).
  validation_log.json    config, hashes, counts, Gate 1 rules (machine-readable)

Gate 1 is a conversation, not a script: Agent A shows validation_report.md and asks the human. If the human
changes a rule, Agent A re-runs this same script with --min-days / --include-itm.
Gate 1 row rules (defaults): status INFER_IV/READY; >= 2 days to expiry; out-of-the-money or at-the-money
only (call: strike >= spot, put: strike <= spot).
Exit code: 0 = completed (rows may still be flagged), 1 = structural failure.

Row status (highest applicable wins):
  FLAG      data inconsistent (bound violation, symbol/column/contract-fact conflict, expired, duplicate)
  ASK       a required fact is missing/unknown/stale (rate, dividend, spot, unknown root, ...)
  EXCLUDE   no usable two-sided quote (zero bid, wide spread): not priceable by design
  INFER_IV  usable quote, no approved volatility -> Agent B infers a model-dependent IV
  READY     usable quote AND approved volatility supplied (Gate-1 overrides file)
"""
import argparse, hashlib, json, re, sys, tempfile
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

try:                                                   # shared product conventions, assumptions and limitations
    import contract_specs as cs
except ImportError:                                    # run from a notebook: look next to this file
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import contract_specs as cs

CONFIG = {
    "max_spot_age_hours": 72.0,      # covers a weekend; spot older than this -> ASK
    "max_rate_age_days": 5.0,        # rate quote older than this vs retrieval -> ASK
    "max_last_trade_age_days": 5.0,  # lastPrice older than this is marked unusable (NOTE only)
    "max_rel_spread": 0.50,          # (ask-bid)/mid above this -> EXCLUDE
    "iv_min": 0.01, "iv_max": 5.0,   # vendor / approved IV plausibility range
    "rate_range": [-0.05, 0.25], "div_range": [0.0, 0.15],
    "bound_tol": 0.01,               # minimum price tolerance for no-arbitrage bound checks
    "bound_tol_rel_spot": 0.0005,    # tolerance also scales with spot (0.05%): spot-vs-quote timing noise
    "near_expiry_days": 2.0,         # NOTE only
    "spot_move_note_pct": 0.05,      # |spot move while a chain downloaded| above this % -> NOTE only
    "log_params_time_tol_min": 30.0, # retrieval_log vs pricing_params timestamp tolerance
    "gate1_min_days": 2.0,           # Gate 1 default: drop contracts closer to expiry than this
    # spot/quote alignment via put-call parity (European options only)
    "max_spot_misalign": 0.01,       # |parity-implied spot / spot file - 1| above this -> ASK
    "parity_min_pairs": 3, "parity_max_rel_spread": 0.20, "parity_moneyness": 0.10,
}

# Product terms (option-root table, contract-style rule) live in contract_specs.py, shared with fetch_data.py.
ROOT_SPEC, product_spec = cs.ROOT_SPEC, cs.product_spec
ET = ZoneInfo("America/New_York")
SYM_RE = re.compile(r"^(?P<root>[A-Z]{1,6})(?P<ymd>\d{6})(?P<cp>[CP])(?P<k>\d{8})$")

REQ_CHAIN = ["contractSymbol", "lastTradeDate", "strike", "bid", "ask",
             "impliedVolatility", "contractSize", "currency"]
REQ_SPOT = ["ticker", "price", "price_timestamp"]
REQ_LOG = ["ticker", "expiry", "retrieval_time_utc", "row_counts"]
RANK = {"READY": 0, "INFER_IV": 1, "EXCLUDE": 2, "ASK": 3, "FLAG": 4}

NEXT_ACTION = {
    "READY": "Price after Gate 1 approval; report per-share and per-contract values.",
    "INFER_IV": "Infer a model-dependent IV from the mid quote; label as calibration, not validation.",
    "EXCLUDE": "Do not price: no usable two-sided quote. Keep in output as excluded.",
    "ASK": "Human must supply/confirm the missing item before pricing.",
    "FLAG": "Data inconsistent; resolve source/units. Do not force an IV or price.",
}
CODE_HELP = {
    "RATE_MISSING": "No risk-free rate fetched (status not FETCHED).",
    "RATE_UNDOCUMENTED": "Risk-free rate lacks source or as_of.",
    "RATE_INVALID": "Risk-free rate not numeric or outside plausible range.",
    "RATE_STALE": "Risk-free rate quote is older than the limit relative to retrieval.",
    "DIVIDEND_MISSING": "No dividend yield fetched (status not FETCHED).",
    "DIVIDEND_UNDOCUMENTED": "Dividend yield lacks a source.",
    "DIVIDEND_INVALID": "Dividend yield not numeric or outside plausible range.",
    "VOL_APPROVED_INVALID": "NOTE: approved_volatility override invalid; ignored.",
    "UNKNOWN_ROOT": "Option root has no product spec (not in contract_specs.ROOT_SPEC, and not a plain 1-5 letter ticker's own root): "
                    "series, settlement and expiry-fixing time unknown.",
    "CONTRACT_FACT_CONFLICT": "Exercise style in pricing_params.json disagrees with the product-spec table.",
    "MULTIPLIER_UNKNOWN": "No contract multiplier in pricing_params.json.",
    "SYMBOL_UNPARSEABLE": "contractSymbol does not match OCC format (possible adjusted contract).",
    "SYMBOL_TYPE_MISMATCH": "Call/put in symbol disagrees with the file it came from.",
    "SYMBOL_EXPIRY_MISMATCH": "Expiry in symbol disagrees with folder expiry.",
    "SYMBOL_STRIKE_MISMATCH": "Strike in symbol disagrees with strike column.",
    "DUPLICATE_CONTRACT": "contractSymbol appears more than once.",
    "NONSTANDARD_CONTRACT": "contractSize is not REGULAR; multiplier unknown.",
    "CURRENCY_NOT_USD": "Currency is not USD.",
    "ROW_FIELD_MISSING": "NOTE: a chain row has a blank contractSize/currency (Yahoo gap); ticker-level value used.",
    "CURRENCY_CONFLICT": "Chain currency differs from pricing_params.json currency.",
    "BAD_STRIKE": "Strike missing or non-positive.",
    "EXPIRED": "Expiry fixing time is not after the retrieval time.",
    "QUOTE_MISSING": "Bid or ask is missing.",
    "NEGATIVE_QUOTE": "Negative bid or ask.",
    "CROSSED_QUOTE": "Bid above ask.",
    "ZERO_BID": "Bid is 0: no usable two-sided market.",
    "WIDE_SPREAD": "Relative bid-ask spread above limit.",
    "SPOT_MISSING": "No valid spot price.",
    "SPOT_TIME_MISSING": "spot timestamp unparseable.",
    "STALE_SPOT": "Spot older than limit relative to retrieval.",
    "TIME_MISORDER": "Spot timestamp is after retrieval time.",
    "ABOVE_UPPER_BOUND": "Bid exceeds the no-arbitrage upper bound (check units/stale spot).",
    "BELOW_LOWER_BOUND": "Ask is below the no-arbitrage lower bound.",
    "STALE_LAST_TRADE": "NOTE: lastPrice is old; use bid/ask mid, not lastPrice.",
    "NEAR_EXPIRY": "NOTE: under 2 days to expiry; fixing time and quote timing dominate.",
    "VENDOR_IV_UNUSABLE": "NOTE: vendor impliedVolatility is a placeholder/out of range.",
    "AMERICAN_DIVIDEND": "NOTE: American style with continuous-yield dividend; discrete dividends not modelled.",
    "RATE_TENOR_MISMATCH": "NOTE: expiry beyond the flat 3M rate's sensible range (fetch_data warning).",
    "SPOT_QUOTE_MISALIGNED": "Option quotes imply a different spot than spot.csv (put-call parity): quotes and spot are from different times, so bound checks are unreliable. Refetch during market hours.",
    "SPOT_DAILY_FALLBACK": "NOTE: spot is a daily close (1m data unavailable), not intraday.",
    "SPOT_MOVED_DURING_FETCH": "NOTE: the spot moved more than the limit between the readings taken just before and just after this chain was downloaded; quotes in the chain may reflect any spot in that range.",
}


def fnum(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return np.nan
    return v if np.isfinite(v) else np.nan


def to_utc(x):
    return pd.to_datetime(x, utc=True, errors="coerce")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ run folder + params
def find_run_dir(raw: Path):
    if not raw.is_dir():
        return None, f"raw folder not found: {raw}"
    if (raw / "pricing_params.json").exists():
        return raw, None
    runs = sorted(p for p in raw.glob("INPUT_run*") if p.is_dir())
    if not runs:
        return None, f"no INPUT_run* folder (or pricing_params.json) under {raw}"
    return runs[-1], None


def _problem(entry, key, lo, hi, kind, need_asof):
    """Return (value or nan, problem code or None) for one fetched parameter block."""
    if not isinstance(entry, dict) or entry.get("status") != "FETCHED":
        return np.nan, f"{kind}_MISSING"
    v = fnum(entry.get(key))
    if not np.isfinite(v) or not (lo <= v <= hi):
        return np.nan, f"{kind}_INVALID"
    if not str(entry.get("source", "")).strip() or (need_asof and not str(entry.get("as_of", "")).strip()):
        return v, f"{kind}_UNDOCUMENTED"
    return v, None


def load_params(run: Path, tickers, overrides, cfg):
    """Return (per-ticker dict, params json, dataset_issues, fatal)."""
    p = run / "pricing_params.json"
    if not p.exists():
        return None, None, [], [f"missing {p}"]
    try:
        raw = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        return None, None, [], [f"pricing_params.json not valid JSON: {e}"]
    if "tickers" not in raw:
        return None, None, [], ["pricing_params.json has no 'tickers' block"]
    issues = []
    for f in raw.get("run_failures") or []:
        issues.append(f"fetch failure: {f}")
    if raw.get("all_inputs_fetched") is False:
        issues.append("fetch_data reports all_inputs_fetched=false (some input MISSING)")
    gen = to_utc(raw.get("generated_utc"))
    out = {}
    for t in tickers:
        blk = (raw["tickers"] or {}).get(t) or {}
        rf, dv, ct = blk.get("risk_free"), blk.get("dividend"), blk.get("contract") or {}
        rate, rate_p = _problem(rf, "value_continuous", *cfg["rate_range"], "RATE", True)
        if rate_p is None and pd.notna(gen):
            ra = to_utc(rf.get("as_of"))
            if pd.isna(ra):
                rate_p = "RATE_UNDOCUMENTED"
            elif (gen - ra).total_seconds() / 86400 > cfg["max_rate_age_days"]:
                rate_p = "RATE_STALE"
        q, q_p = _problem(dv, "yield_continuous", *cfg["div_range"], "DIVIDEND", False)
        vol_e = ((overrides or {}).get("approved_volatility") or {}).get(t)
        vol = np.nan
        if vol_e is not None:
            v = fnum(vol_e.get("value")) if isinstance(vol_e, dict) else np.nan
            ok = np.isfinite(v) and cfg["iv_min"] <= v <= cfg["iv_max"] \
                and str(vol_e.get("source", "")).strip() and str(vol_e.get("as_of", "")).strip()
            vol = v if ok else np.nan
            vol_p = None if ok else "VOL_APPROVED_INVALID"
        else:
            vol_p = None
        out[t] = dict(rate=rate, rate_problem=rate_p, q=q, q_problem=q_p, vol=vol, vol_problem=vol_p,
                      style=(ct.get("exercise_style") or None), multiplier=fnum(ct.get("multiplier")),
                      currency=blk.get("currency"))
    return out, raw, issues, []


# ------------------------------------------------------------------ loading chains
def load_all(run: Path):
    fatal, issues, hashes, notes, frames = [], [], {}, [], []
    hashes["pricing_params.json"] = sha256(run / "pricing_params.json") if (run / "pricing_params.json").exists() else None
    folders = sorted(e for t in sorted(run.iterdir()) if t.is_dir() for e in sorted(t.iterdir()) if e.is_dir())
    if not folders:
        return None, issues, [f"no <TICKER>/<EXPIRY> folders under {run}"], hashes, notes
    for fdir in folders:
        ticker, expiry = fdir.parent.name, fdir.name
        need = ["chain_calls.csv", "chain_puts.csv", "spot.csv", "retrieval_log.json"]
        miss = [n for n in need if not (fdir / n).exists()]
        if miss:
            fatal.append(f"{fdir}: missing files {miss}")
            continue
        for f in fdir.iterdir():
            if f.is_file():
                hashes[str(f.relative_to(run))] = sha256(f)
        if (fdir / "notes.txt").exists() and (fdir / "notes.txt").read_text().strip():
            notes.append(str((fdir / "notes.txt").relative_to(run)))
        try:
            calls = pd.read_csv(fdir / "chain_calls.csv")
            puts = pd.read_csv(fdir / "chain_puts.csv")
            spot = pd.read_csv(fdir / "spot.csv")
            log = json.loads((fdir / "retrieval_log.json").read_text())
        except Exception as e:
            fatal.append(f"{fdir}: cannot read inputs ({type(e).__name__}: {e})")
            continue
        bad = False
        for name, df, req in [("chain_calls", calls, REQ_CHAIN), ("chain_puts", puts, REQ_CHAIN),
                              ("spot", spot, REQ_SPOT)]:
            m = [c for c in req if c not in df.columns]
            if m:
                fatal.append(f"{fdir}/{name}.csv missing columns {m}")
                bad = True
        m = [k for k in REQ_LOG if k not in log]
        if m:
            fatal.append(f"{fdir}/retrieval_log.json missing keys {m}")
            bad = True
        if bad:
            continue
        if len(spot) != 1:
            fatal.append(f"{fdir}/spot.csv has {len(spot)} rows (expected 1)")
            continue
        if log["ticker"] != ticker or log["expiry"] != expiry:
            issues.append(f"{fdir}: log says {log['ticker']} {log['expiry']} but folder is {ticker}/{expiry}")
        rc = log["row_counts"]
        if rc.get("calls") != len(calls) or rc.get("puts") != len(puts):
            issues.append(f"{fdir}: row_counts {rc} != actual calls={len(calls)} puts={len(puts)}")
        if spot["ticker"].iloc[0] != ticker:
            issues.append(f"{fdir}: spot.csv ticker {spot['ticker'].iloc[0]} != folder {ticker}")
        for typ, df in (("call", calls), ("put", puts)):
            d = df.copy()
            d["ticker"], d["expiry"], d["option_type"] = ticker, expiry, typ
            d["retrieval_time"] = log["retrieval_time_utc"]
            d["spot"] = spot["price"].iloc[0]
            d["spot_time"] = spot["price_timestamp"].iloc[0]
            d["spot_interval"] = spot["interval"].iloc[0] if "interval" in spot.columns else None
            # optional timing columns (fetch_data.py reads the spot before and after each chain)
            d["spot_move_pct"] = (pd.to_numeric(spot["spot_move_pct"], errors="coerce").iloc[0]
                                  if "spot_move_pct" in spot.columns else np.nan)
            d["chain_fetch_seconds"] = (pd.to_numeric(spot["chain_fetch_seconds"], errors="coerce").iloc[0]
                                        if "chain_fetch_seconds" in spot.columns else np.nan)
            d["spot_source"] = spot["source"].iloc[0] if "source" in spot.columns else None
            d["rate_tenor_warning"] = bool(log.get("rate_tenor_warning", False))
            d["source_folder"] = str(fdir.relative_to(run))
            frames.append(d)
    if fatal:
        return None, issues, fatal, hashes, notes
    return pd.concat(frames, ignore_index=True), issues, fatal, hashes, notes


# ------------------------------------------------------------------ row logic
def check_row(r, P, cfg, dup, al=None):
    out = []
    add = lambda s, c, e: out.append((s, c, e))
    typ, sym = r["option_type"], str(r["contractSymbol"])
    if dup:
        add("FLAG", "DUPLICATE_CONTRACT", f"{sym} repeated")

    # ---- identity from OCC symbol; contract facts from params cross-checked with spec table
    spec, root = None, None
    m = SYM_RE.match(sym)
    if not m:
        add("ASK", "SYMBOL_UNPARSEABLE", f"{sym!r}")
    else:
        root = m["root"]
        if m["cp"] != typ[0].upper():
            add("FLAG", "SYMBOL_TYPE_MISMATCH", f"symbol {m['cp']} vs file {typ}")
        try:
            sym_exp = datetime.strptime(m["ymd"], "%y%m%d").date().isoformat()
        except ValueError:
            sym_exp = None
        if sym_exp != r["expiry"]:
            add("FLAG", "SYMBOL_EXPIRY_MISMATCH", f"symbol {sym_exp} vs folder {r['expiry']}")
        spec = product_spec(root, r["ticker"])
        if spec is None:
            add("ASK", "UNKNOWN_ROOT", f"root {root!r} of ticker {r['ticker']!r} has no product spec "
                                       "(not in the spec table, not a plain ticker's own root)")
    K = fnum(r["strike"])
    if not (np.isfinite(K) and K > 0):
        add("FLAG", "BAD_STRIKE", f"strike={r['strike']!r}")
        K = np.nan
    elif m and abs(int(m["k"]) / 1000 - K) > 1e-6:
        add("FLAG", "SYMBOL_STRIKE_MISMATCH", f"symbol {int(m['k'])/1000} vs column {K}")
    spec_style, p_style = (spec[0] if spec else None), P["style"]
    if spec_style and p_style and spec_style != p_style.lower():
        add("FLAG", "CONTRACT_FACT_CONFLICT", f"params says {p_style}, product-spec table says {spec_style} for root {root}")
    style = spec_style or (p_style.lower() if p_style else None)
    if not np.isfinite(P["multiplier"]):
        add("ASK", "MULTIPLIER_UNKNOWN", "no multiplier in pricing_params.json")
    def _blank(x):
        return pd.isna(x) or str(x).strip() == ""
    # A blank per-row field is a Yahoo gap, not evidence of a different contract: fall back to the
    # ticker-level value from fetch_data (pricing_params.json) and record a NOTE. Only a PRESENT,
    # non-standard value is a problem.
    if _blank(r["contractSize"]):
        add("NOTE", "ROW_FIELD_MISSING", "contractSize blank in chain row; ticker-level contract facts used")
    elif str(r["contractSize"]).strip().upper() != "REGULAR":
        add("ASK", "NONSTANDARD_CONTRACT", f"contractSize={r['contractSize']!r}")
    if _blank(r["currency"]):
        add("NOTE", "ROW_FIELD_MISSING", "currency blank in chain row; ticker-level currency used")
        cur = str(P["currency"] or "").strip().upper()
    else:
        cur = str(r["currency"]).strip().upper()
    if cur != "USD":
        add("ASK", "CURRENCY_NOT_USD", f"currency={cur or r['currency']!r}")
    if P["currency"] and cur != str(P["currency"]).strip().upper():
        add("FLAG", "CURRENCY_CONFLICT", f"chain {cur} vs params {P['currency']}")

    # ---- timing
    ret = to_utc(r["retrieval_time"])
    S = fnum(r["spot"])
    if not (np.isfinite(S) and S > 0):
        add("ASK", "SPOT_MISSING", f"spot={r['spot']!r}")
        S = np.nan
    st = to_utc(r["spot_time"])
    spot_age = np.nan
    if pd.isna(st) or pd.isna(ret):
        add("ASK", "SPOT_TIME_MISSING", f"spot_time={r['spot_time']!r}")
    else:
        spot_age = (ret - st).total_seconds() / 3600
        if spot_age < -1:
            add("FLAG", "TIME_MISORDER", f"spot_time {st} is {-spot_age:.1f}h after retrieval {ret}")
        elif spot_age > cfg["max_spot_age_hours"]:
            add("ASK", "STALE_SPOT", f"spot age {spot_age:.1f}h > {cfg['max_spot_age_hours']}h")
    if str(r.get("spot_interval")) == "1d":
        add("NOTE", "SPOT_DAILY_FALLBACK", "spot is a daily close")
    mv = fnum(r.get("spot_move_pct"))
    if np.isfinite(mv) and abs(mv) > cfg["spot_move_note_pct"]:
        add("NOTE", "SPOT_MOVED_DURING_FETCH", f"spot moved {mv:+.3f}% while this chain downloaded")
    T = np.nan
    try:
        exp_date = datetime.strptime(r["expiry"], "%Y-%m-%d").date()
        fix = spec[3] if spec else time(16, 0)
        exp_dt = datetime.combine(exp_date, fix, tzinfo=ET)
        if pd.notna(ret):
            T = (exp_dt - ret.to_pydatetime()).total_seconds() / (365 * 86400)
            if T <= 0:
                add("FLAG", "EXPIRED", f"fixing {exp_dt.isoformat()} not after retrieval {ret}")
            elif T * 365 < cfg["near_expiry_days"]:
                add("NOTE", "NEAR_EXPIRY", f"{T*365:.2f} days to expiry")
    except ValueError:
        add("FLAG", "SYMBOL_EXPIRY_MISMATCH", f"folder expiry {r['expiry']!r} unparseable")

    # ---- fetched pricing inputs (problems are ASK; nothing is invented)
    rate, q = P["rate"], P["q"]
    for prob in (P["rate_problem"], P["q_problem"]):
        if prob:
            add("ASK", prob, CODE_HELP[prob])
    if P["vol_problem"]:
        add("NOTE", P["vol_problem"], CODE_HELP[P["vol_problem"]])
    if style == "american" and np.isfinite(q):
        add("NOTE", "AMERICAN_DIVIDEND", "continuous-yield approximation; use tree for early exercise")
    if r.get("rate_tenor_warning"):
        add("NOTE", "RATE_TENOR_MISMATCH", "expiry > 180 days with flat 3M rate")

    # ---- quote integrity (yfinance bid/ask carry no timestamp; aligned to retrieval time)
    bid, ask = fnum(r["bid"]), fnum(r["ask"])
    mid = rel = np.nan
    if not (np.isfinite(bid) and np.isfinite(ask)):
        add("ASK", "QUOTE_MISSING", f"bid={r['bid']!r}, ask={r['ask']!r}")
    elif bid < 0 or ask < 0:
        add("FLAG", "NEGATIVE_QUOTE", f"bid={bid}, ask={ask}")
    elif ask < bid:
        add("FLAG", "CROSSED_QUOTE", f"bid={bid} > ask={ask}")
    else:
        mid = (bid + ask) / 2
        if bid == 0:
            add("EXCLUDE", "ZERO_BID", f"bid=0, ask={ask}")
        elif mid > 0:
            rel = (ask - bid) / mid
            if rel > cfg["max_rel_spread"]:
                add("EXCLUDE", "WIDE_SPREAD", f"rel spread {rel:.2f} > {cfg['max_rel_spread']}")

    ltd = to_utc(r["lastTradeDate"])
    ltd_age_d, last_ok = np.nan, False
    if pd.notna(ltd) and pd.notna(ret):
        ltd_age_d = (ret - ltd).total_seconds() / 86400
        last_ok = 0 <= ltd_age_d <= cfg["max_last_trade_age_days"]
        if not last_ok:
            add("NOTE", "STALE_LAST_TRADE", f"last trade {ltd_age_d:.1f} days before retrieval")

    # ---- spot/quote alignment (expiry-level parity check): bounds are meaningless if spot is from another time
    misaligned = bool(al and al["misaligned"])
    if misaligned:
        add("ASK", "SPOT_QUOTE_MISALIGNED",
            f"parity-implied spot {al['S_implied']:.2f} vs spot file {al['S_file']:.2f} "
            f"({al['rel_diff']:+.2%}, {al['n_pairs']} pairs)")

    # ---- no-arbitrage bounds (two-sided market only: a 0/0 quote is 'no market', not arbitrage)
    lo = hi = np.nan
    if all(np.isfinite(x) for x in (S, K, T, bid, ask, rate)) and T > 0 and ask >= bid > 0 and style \
            and not misaligned:
        dK = K * np.exp(-rate * T)
        fwd = S * np.exp(-q * T) if np.isfinite(q) else np.nan
        if typ == "call":
            hi = S
            lo = max(S - K, 0.0) if style == "american" else (max(fwd - dK, 0.0) if np.isfinite(fwd) else np.nan)
        else:
            hi = K if style == "american" else dK
            lo = max(K - S, 0.0) if style == "american" else (max(dK - fwd, 0.0) if np.isfinite(fwd) else np.nan)
        tol = max(cfg["bound_tol"], cfg["bound_tol_rel_spot"] * S)
        if bid > hi + tol:
            add("FLAG", "ABOVE_UPPER_BOUND",
                f"bid={bid:.4f} > upper bound {hi:.4f} (excess {bid-hi:.4f}, tol {tol:.4f})")
        if np.isfinite(lo) and ask < lo - tol:
            add("FLAG", "BELOW_LOWER_BOUND",
                f"ask={ask:.4f} < lower bound {lo:.4f} (shortfall {lo-ask:.4f}, tol {tol:.4f})")

    viv = fnum(r["impliedVolatility"])
    viv_ok = np.isfinite(viv) and cfg["iv_min"] <= viv <= cfg["iv_max"] and bid > 0
    if not viv_ok:
        add("NOTE", "VENDOR_IV_UNUSABLE", f"impliedVolatility={r['impliedVolatility']!r}")
    approved = P["vol"]
    status = max([s for s, _, _ in out if s != "NOTE"], key=RANK.get, default="INFER_IV")
    if status == "INFER_IV" and np.isfinite(approved):
        status = "READY"

    derived = dict(
        root=root, exercise_style=style, settlement=spec[1] if spec else None,
        series=spec[2] if spec else None, multiplier=P["multiplier"],
        strike_num=K, spot_num=S, T_years=T, spot_age_h=spot_age,
        bid_num=bid, ask_num=ask, mid=mid, rel_spread=rel,
        last_trade_age_days=ltd_age_d, last_price_usable=last_ok,
        lower_bound=lo, upper_bound=hi, risk_free_rate=rate, dividend_yield=q,
        spot_implied_by_parity=al["S_implied"] if al else np.nan,
        approved_vol=approved, vendor_iv_reference=viv if viv_ok else np.nan,
        vol_route="approved" if np.isfinite(approved) else "infer_from_quote")
    return status, out, derived


def spot_alignment(df, params, cfg):
    """DATA-TIMING GATE (not price verification). For European options the quotes imply a spot
    S = (C - P + K e^{-rT}) e^{qT} (Lecture 14 put-call parity). Compare the median over tight, near-the-money
    call/put pairs with spot.csv to detect quotes and spot taken at different times.
    Agent D must NOT reuse this function: its parity/convexity checks on priced outputs are separate code.
    Returns {(ticker, expiry): dict}."""
    out = {}
    for (t, e), g in df.groupby(["ticker", "expiry"]):
        P = params[t]
        if (P["style"] or "").lower() != "european" or not (np.isfinite(P["rate"]) and np.isfinite(P["q"])):
            continue
        ret, S = to_utc(g["retrieval_time"].iloc[0]), fnum(g["spot"].iloc[0])
        if pd.isna(ret) or not (np.isfinite(S) and S > 0):
            continue
        try:
            exp_date = datetime.strptime(e, "%Y-%m-%d").date()
        except ValueError:
            continue
        fix = time(16, 0)
        for sym in g["contractSymbol"]:
            m = SYM_RE.match(str(sym))
            sp = product_spec(m["root"], t) if m else None
            if sp:
                fix = sp[3]
                break
        T = (datetime.combine(exp_date, fix, tzinfo=ET) - ret.to_pydatetime()).total_seconds() / (365 * 86400)
        if T <= 0:
            continue
        h = pd.DataFrame({"type": g["option_type"].to_numpy(),
                          "K": pd.to_numeric(g["strike"], errors="coerce").to_numpy(),
                          "bid": pd.to_numeric(g["bid"], errors="coerce").to_numpy(),
                          "ask": pd.to_numeric(g["ask"], errors="coerce").to_numpy()})
        h = h[(h.bid > 0) & (h.ask >= h.bid)]
        h = h.assign(mid=(h.bid + h.ask) / 2)
        h = h[((h.ask - h.bid) / h.mid <= cfg["parity_max_rel_spread"])
              & ((h.K / S - 1).abs() <= cfg["parity_moneyness"])]
        c = h[h.type == "call"].groupby("K")["mid"].mean()
        p = h[h.type == "put"].groupby("K")["mid"].mean()
        k = c.index.intersection(p.index)
        if len(k) < cfg["parity_min_pairs"]:
            continue
        s_impl = (c[k].values - p[k].values + k.values * np.exp(-P["rate"] * T)) * np.exp(P["q"] * T)
        med = float(np.median(s_impl))
        rel = med / S - 1
        out[(t, e)] = dict(S_implied=med, S_file=S, rel_diff=rel, n_pairs=int(len(k)),
                           misaligned=bool(abs(rel) > cfg["max_spot_misalign"]))
    return out


# ------------------------------------------------------------------ main
def gate1_selection(res, min_days, include_itm):
    """Proposed Gate 1 selection. Adds moneyness, otm, rule flags, approved, hold_reason. Pure function."""
    d = res.copy()
    K = pd.to_numeric(d["strike_num"], errors="coerce")
    S = pd.to_numeric(d["spot_num"], errors="coerce")
    typ = d["option_type"].astype(str).str.lower()
    d["moneyness"] = (K / S).round(5)
    d["otm"] = np.where(typ == "call", K >= S, np.where(typ == "put", K <= S, False))
    d["usable"] = d["status"].isin(["INFER_IV", "READY"])
    d["rule_missing"] = d["usable"] & (d["days_to_expiry"].isna() | K.isna() | S.isna())
    d["rule_near_expiry"] = d["usable"] & ~d["rule_missing"] & (d["days_to_expiry"] < min_days)
    d["rule_itm"] = d["usable"] & ~d["rule_missing"] & (not include_itm) & ~d["otm"]
    d["approved"] = d["usable"] & ~d["rule_missing"] & ~d["rule_near_expiry"] & ~d["rule_itm"]

    def why(r):
        if r["approved"]:
            return ""
        if not r["usable"]:
            rc = r["reason_codes"] if isinstance(r["reason_codes"], str) else ""
            return f"STATUS_{r['status']}" + (f": {rc}" if rc else "")
        parts = []
        if r["rule_missing"]:
            parts.append("RULE_MISSING_VALUE")
        if r["rule_near_expiry"]:
            parts.append(f"RULE_NEAR_EXPIRY(<{min_days:g}d)")
        if r["rule_itm"]:
            parts.append("RULE_IN_THE_MONEY")
        return ";".join(parts)

    d["hold_reason"] = d.apply(why, axis=1)
    return d


def no_rows_diagnosis(d, min_days, include_itm):
    """When no contract passes Gate 1: per ticker, which filter removed the usable rows and how many rows
    each possible change would bring back. Each filter is counted on its own, not as a waterfall."""
    out = []
    for t, g in d.groupby("ticker"):
        u = g[g["usable"] & ~g["rule_missing"]]
        days = pd.to_numeric(u["days_to_expiry"], errors="coerce")
        rec = dict(ticker=t, total_rows=len(g), usable_rows=int(len(u)),
                   blocked_by_min_days=int(u["rule_near_expiry"].sum()),
                   blocked_by_in_the_money=int(u["rule_itm"].sum()),
                   if_min_days_lowered=int((~u["rule_itm"]).sum()),
                   if_itm_included=int((~u["rule_near_expiry"]).sum()),
                   if_both_changed=int(len(u)),
                   rows_at_min_days={f"{x:g}": int(((days >= x) & ~u["rule_itm"]).sum())
                                     for x in (0, 1, 2, 5, 10, 30) if x < min_days},
                   usable_days_min=(round(float(days.min()), 2) if len(u) else None),
                   usable_days_max=(round(float(days.max()), 2) if len(u) else None))
        if not len(u):
            rec["status_counts"] = g["status"].value_counts().to_dict()
        out.append(rec)
    return out


def no_rows_lines(diag, min_days, include_itm):
    L = ["", "## No contract qualifies",
         f"No contract passes the Gate 1 filters (at least {min_days:g} days to expiry; "
         + ("in-the-money included" if include_itm else "out-of-the-money or at-the-money only")
         + "). Each filter is counted on its own below, so you can see which one removed the rows and what a "
           "change would bring back. Nothing will be priced until a filter is changed and Gate 1 is approved again.",
         ""]
    for r in diag:
        if not r["usable_rows"]:
            sc = ", ".join(f"{k} {v}" for k, v in r["status_counts"].items())
            L.append(f"- **{r['ticker']}**: none of {r['total_rows']} contracts has a usable two-sided quote "
                     f"({sc}); the row filters are not the cause. Try another expiry window, or fetch again "
                     "during US market hours when more contracts have a bid.")
            continue
        L.append(f"- **{r['ticker']}**: {r['usable_rows']} contracts have a usable quote "
                 f"(days to expiry {r['usable_days_min']:g} to {r['usable_days_max']:g}). "
                 f"The minimum-days filter removes {r['blocked_by_min_days']}"
                 + ("" if include_itm else f"; the out-of-the-money filter removes {r['blocked_by_in_the_money']}")
                 + ".")
        opts = []
        if r["blocked_by_min_days"] and r["rows_at_min_days"]:
            opts.append("a lower minimum days to expiry (--min-days): "
                        + ", ".join(f"{k} day{'' if k == '1' else 's'} gives {v} rows" for k, v in r["rows_at_min_days"].items()))
        if not include_itm and r["blocked_by_in_the_money"]:
            opts.append(f"include in-the-money contracts (--include-itm): {r['if_itm_included']} rows")
        if r["blocked_by_min_days"] and not include_itm and r["blocked_by_in_the_money"]:
            opts.append(f"both changes: {r['if_both_changed']} rows")
        if opts:
            L.append("  Possible changes: " + "; ".join(opts) + ".")
    return L


def gate1_waterfall(d):
    rows = []
    for t, g in d.groupby("ticker"):
        u = g[g["usable"]]
        after_days = u[~u["rule_near_expiry"] & ~u["rule_missing"]]
        rows.append(dict(ticker=t, total_rows=len(g), not_usable=int((~g["usable"]).sum()), usable=len(u),
                         dropped_near_expiry=int(u["rule_near_expiry"].sum()),
                         dropped_in_the_money=int(after_days["rule_itm"].sum()),
                         dropped_missing_value=int(u["rule_missing"].sum()),
                         approved=int(g["approved"].sum())))
    return pd.DataFrame(rows)


def _pct(x):
    return "MISSING" if x is None or not np.isfinite(x) else f"{x:.2%}"


def _inputs_section(raw_params):
    L = ["## Inputs fetched automatically - approve at Gate 1\n"]
    for t, b in (raw_params.get("tickers") or {}).items():
        rf, dv, ct = b.get("risk_free") or {}, b.get("dividend") or {}, b.get("contract") or {}
        L.append(f"**{t}** ({b.get('currency')})")
        L.append(f"- Risk-free (continuous): {rf.get('value_continuous')} [{rf.get('status')}] "
                 f"source: {rf.get('source', rf.get('reason'))}; as_of: {rf.get('as_of')}; {rf.get('caveat', '')}")
        L.append(f"- Dividend yield (continuous): {dv.get('yield_continuous')} [{dv.get('status')}] "
                 f"source: {dv.get('source', dv.get('reason'))}; proxy: {dv.get('proxy_for_underlying')}; "
                 f"{dv.get('note', '')}")
        L.append(f"- Contract: style={ct.get('exercise_style')}, settlement={ct.get('settlement')}, "
                 f"multiplier={ct.get('multiplier')} ({ct.get('basis')})")
    L.append("")
    return L


def validate(raw: Path, out: Path = None, overrides_path=None, cfg=CONFIG, min_days=None, include_itm=False):
    run, err = find_run_dir(raw)
    if err:
        print("STRUCTURAL FAILURE:", err)
        return 1
    run_label = run.parent.name if run.name == "raw" else run.name       # top-level run folder name for reports
    out = out or ((run.parent / "output" / "1_intake") if run.name == "raw" else Path("outputs/intake") / run.name)
    out.mkdir(parents=True, exist_ok=True)
    report = {"run_folder": run_label, "config": cfg, "fatal": [], "dataset_issues": [],
              "bidask_timestamp_note": "yfinance bid/ask carry no timestamp; treated as retrieval-time quotes.",
              "naive_timestamps_assumed": "UTC"}

    def fail(msgs):
        report["fatal"] = msgs
        (out / "validation_log.json").write_text(json.dumps(report, indent=2, default=str))
        print("STRUCTURAL FAILURE:\n  " + "\n  ".join(msgs))
        return 1

    overrides = None
    if overrides_path:
        try:
            overrides = json.loads(Path(overrides_path).read_text())
            report["overrides_sha256"] = sha256(Path(overrides_path))
        except Exception as e:
            return fail([f"overrides file unreadable: {e}"])

    df, issues, fatal, hashes, notes = load_all(run)
    report.update(input_sha256=hashes, nonempty_notes_files=notes)
    if fatal:
        return fail(fatal)
    tickers = sorted(df["ticker"].unique())
    params, raw_params, p_issues, p_fatal = load_params(run, tickers, overrides, cfg)
    if p_fatal:
        return fail(p_fatal)
    issues += p_issues

    gen = to_utc(raw_params.get("generated_utc"))
    for rt in pd.to_datetime(df["retrieval_time"], utc=True, errors="coerce").dropna().unique():
        if pd.notna(gen) and abs((rt - gen).total_seconds()) / 60 > cfg["log_params_time_tol_min"]:
            issues.append(f"retrieval_time {rt} differs from pricing_params generated_utc {gen} by >{cfg['log_params_time_tol_min']} min")
            break
    report["dataset_issues"] = issues

    align = spot_alignment(df, params, cfg)
    n_mis = sum(v["misaligned"] for v in align.values())
    report["spot_alignment"] = {f"{t}|{e}": v for (t, e), v in align.items()}
    report["spot_alignment_role"] = ("data-timing gate only; not independent verification of prices "
                                     "(Agent D verifies priced outputs with separate code)")
    if n_mis:
        issues.append(f"{n_mis} of {len(align)} European expiries have quotes inconsistent with spot.csv "
                      "(put-call parity): likely fetched outside US market hours; refetch during market hours")
        report["dataset_issues"] = issues
    dup = df["contractSymbol"].duplicated(keep=False).to_numpy()
    recs, derived_rows = [], []
    for i, r in enumerate(df.to_dict("records")):
        status, issues_r, derived = check_row(r, params[r["ticker"]], cfg, bool(dup[i]),
                                              align.get((r["ticker"], r["expiry"])))
        derived.update(status=status, next_action=NEXT_ACTION[status],
                       reason_codes=";".join(c for _, c, _ in issues_r),
                       evidence=" | ".join(f"{c}: {e}" for _, c, e in issues_r))
        derived_rows.append(derived)
        recs.append(issues_r)
    res = pd.concat([df, pd.DataFrame(derived_rows)], axis=1)
    CLEAN_COLS = ["contractSymbol", "ticker", "expiry", "option_type", "series", "exercise_style",
                  "settlement", "multiplier", "strike_num", "spot_num", "T_years", "days_to_expiry",
                  "risk_free_rate", "dividend_yield", "bid_num", "ask_num", "mid", "rel_spread",
                  "status", "vol_route", "approved_vol", "vendor_iv_reference", "reason_codes",
                  "source_folder"]
    res["days_to_expiry"] = (res["T_years"] * 365).round(3)
    n_usable = int(res["status"].isin(["INFER_IV", "READY"]).sum())

    # ---- Gate 1 proposal (rows B and C would price if the human approves)
    min_days = cfg["gate1_min_days"] if min_days is None else min_days
    g1 = gate1_selection(res, min_days, include_itm)
    approved, held = g1[g1["approved"]], g1[~g1["approved"]]
    assert len(approved) + len(held) == len(res) and not approved["contractSymbol"].duplicated().any()
    # Two files only. approved_rows.csv is the Gate 1 handoff (B, C and D record its hash).
    # validated_inputs.csv holds EVERY contract with its status, evidence, `approved` flag and `hold_reason`:
    # usable rows (D's reference legs) are status INFER_IV/READY; held-back rows (E) are approved == False.
    approved[CLEAN_COLS + ["moneyness", "otm"]].to_csv(out / "approved_rows.csv", index=False)
    g1.drop(columns=["rule_missing", "rule_near_expiry", "rule_itm"]).to_csv(out / "validated_inputs.csv", index=False)
    approved_sha = sha256(out / "approved_rows.csv")     # fingerprint the human's Gate 1 approval is bound to
    wf = gate1_waterfall(g1)
    diag = no_rows_diagnosis(g1, min_days, include_itm) if len(approved) == 0 else None
    report["config"] = {**report["config"], "gate1_min_days": min_days, "gate1_include_itm": bool(include_itm)}
    by_type = approved.groupby(["ticker", "option_type"]).size().rename("approved").reset_index()
    # Each held-back row is counted ONCE, under its first (primary) reason, so the counts add up to the
    # held-back total and match reconcile.py section 6. Rows with a second reason are reported separately.
    _reasons = held["hold_reason"].astype(str).str.split(":").str[0].str.split(";")
    held_why = _reasons.str[0].value_counts()
    n_multi = int((_reasons.str.len() > 1).sum())

    L = [f"# Intake review of {run_label} (generated by validate_inputs.py)\n"]
    L += _inputs_section(raw_params)
    if align:
        rels = pd.Series({k: v["rel_diff"] for k, v in align.items()})
        L += ["## Spot vs quotes (data-timing gate using put-call parity, European options only)",
              "_Detects quotes and spot from different times. It is not price verification; "
              "American-style tickers (listed equity/ETF options such as SPY) are not covered. "
              "Per-expiry detail: validation_log.json (spot_alignment)._",
              f"- Expiries checked: {len(align)}; misaligned (>{cfg['max_spot_misalign']:.0%}): {n_mis}; "
              f"median spot gap: {rels.median():+.2%}", ""]
    if "spot_move_pct" in res.columns and res["spot_move_pct"].notna().any():
        L += ["## Spot timing measured during the fetch",
              "_The spot was read just before and just after each chain download. The move between the two "
              "readings is how far the market went while that chain's quotes were being served: a measured "
              "timing uncertainty. The spot used is the midpoint of the two readings._", "```"]
        tim = (res.groupby(["ticker", "expiry"]).agg(move=("spot_move_pct", "first"), secs=("chain_fetch_seconds", "first"),
                                                     src=("spot_source", "first")).reset_index())
        tim["abs_move"] = tim["move"].abs()
        tsum = tim.groupby("ticker").agg(chains=("expiry", "size"), median_abs_move_pct=("abs_move", "median"),
                                         max_abs_move_pct=("abs_move", "max"), longest_download_s=("secs", "max"))
        L += [tsum.round(4).to_string(), "```",
              f"- Spot source: {'; '.join(sorted(tim['src'].dropna().astype(str).unique()))}",
              f"- Chains whose spot moved more than {cfg['spot_move_note_pct']}% during the download: "
              f"{int((tim['abs_move'] > cfg['spot_move_note_pct']).sum())} of {len(tim)} (NOTE SPOT_MOVED_DURING_FETCH)", ""]
    if issues:
        L += ["## Dataset-level issues"] + [f"- {x}" for x in issues] + [""]
    L += ["## Status counts by ticker", "```",
          res.groupby(["ticker", "status"]).size().unstack(fill_value=0).to_string(), "```",
          "\n## Reason codes (ASK / FLAG / EXCLUDE)"]
    rows = [(res.at[k, "ticker"], s, c, res.at[k, "contractSymbol"], res.at[k, "expiry"])
            for k, ir in enumerate(recs) for s, c, _ in ir if s in ("ASK", "FLAG", "EXCLUDE")]
    if rows:
        g = pd.DataFrame(rows, columns=["ticker", "status", "code", "symbol", "expiry"])
        order = {"FLAG": 0, "ASK": 1, "EXCLUDE": 2}
        for (t, s, c), grp in sorted(g.groupby(["ticker", "status", "code"]),
                                     key=lambda kv: (order[kv[0][1]], kv[0][0], kv[0][2])):
            L.append(f"- **{s} {c}** ({t}): {len(grp)} rows over {grp['expiry'].nunique()} expiries. "
                     f"{CODE_HELP.get(c, '')} e.g. {', '.join(grp['symbol'].head(3))}")
    else:
        L.append("_None._")
    notes_c = {}
    for ir in recs:
        for s, c, _ in ir:
            if s == "NOTE":
                notes_c[c] = notes_c.get(c, 0) + 1
    if notes_c:
        L += ["\n## Notes (information only; do not change status)"]
        L += [f"- {c}: {n} rows. {CODE_HELP.get(c, '')}" for c, n in sorted(notes_c.items())]
    L += ["", "## Gate 1 proposal (rows B and C would price)",
          "Rules: (1) status INFER_IV or READY; "
          f"(2) at least {min_days:g} days to expiry; "
          + ("(3) out-of-the-money or at-the-money only (call: strike >= spot, put: strike <= spot)."
             if not include_itm else "(3) in-the-money contracts included."),
          "```", wf.to_string(index=False), "```",
          f"Fingerprint of this proposal: `approved_rows.csv` sha256 `{approved_sha}` "
          "(the Leader records it in gate1_decision.md with the human's approval; the Reviewer checks that B, C "
          "and D priced exactly this file).",
          f"Proposed to price: **{len(approved)}** of {len(res)} rows. Held back: **{len(held)}** "
          "(kept in validated_inputs.csv with approved = False; they stay in the final decision table as unresolved).",
          "```", by_type.to_string(index=False), "```",
          "Why rows are held back (each row counted once, under its first reason; counts sum to the held-back total):",
          "```", held_why.to_string(), "```",
          f"{n_multi} of these rows also have a second reason (for example under 2 days to expiry and in-the-money); "
          "all reasons are kept in validated_inputs.csv (column hold_reason).",
          "Limitations: out-of-the-money only removes the contracts where early exercise matters most for "
          "American-style puts (listed equity/ETF options), so the American-vs-European gap will be small "
          "(--include-itm keeps them); "
          "rows are selected by simple rules, not by a liquidity ranking.",
          ] + (no_rows_lines(diag, min_days, include_itm) if diag else []) + [
          "", "## Questions for the human (Gate 1)",
          "Agent A asks, and re-runs this script with new --min-days / --include-itm if the answer to Q2 is a change:", ""]
    for t, P in params.items():
        dv = ((raw_params.get("tickers") or {}).get(t) or {}).get("dividend") or {}
        L.append(f"- **{t}**: risk-free {_pct(P['rate'])} (continuous, flat for all expiries), dividend yield "
                 f"{_pct(P['q'])}{' (proxy from another ticker)' if dv.get('proxy_for_underlying') else ''}, "
                 f"exercise style {P['style']}, multiplier {int(P['multiplier']) if np.isfinite(P['multiplier']) else 'unknown'}")
    L += ["", "1. **Inputs.** Do you approve the fetched inputs listed above (they are assumptions, with sources "
              "in the section at the top)?",
          (f"2. **Rows.** Do you approve pricing these {len(approved)} of {len(res)} rows? Reply 'approve', or say "
           "what to change (for example a different minimum days to expiry, or include in-the-money contracts)."
           if len(approved) else
           "2. **Rows.** No contract qualifies, so nothing can be priced yet. Which filter do you want to change "
           "(see 'No contract qualifies' above: minimum days to expiry, in-the-money contracts, or a different "
           "expiry window)? Agent A re-runs with the new rules and asks again."),
          f"3. **Unresolved.** {len(held)} rows are held back and will not be priced; they stay in the final "
          "decision table with their reason. Is that acceptable?",
          "4. **Volatility (optional).** Do you want to approve a fixed volatility per ticker? Default: no, "
          "B infers a volatility from each quote.",
          "", "## Output files",
          "- approved_rows.csv: proposed rows for B and C (final only after the human approves)",
          f"- validated_inputs.csv: all {len(res)} rows with status, evidence, `approved` and `hold_reason` "
          f"({n_usable} usable rows have status INFER_IV/READY; {len(held)} held back have approved = False)"]
    (out / "validation_report.md").write_text("\n".join(L) + "\n")

    report["gate1"] = {"rules": {"min_days": min_days, "otm_only": not include_itm,
                                  "otm_definition": "call: strike >= spot; put: strike <= spot"},
                       "rows_proposed": int(len(approved)), "rows_held_back": int(len(held)),
                       "no_rows_diagnosis": diag,
                       "approved_rows_sha256": approved_sha,
                       "waterfall": wf.to_dict("records"), "human_confirmation": "pending"}
    report["n_rows"] = int(len(res))
    report["status_counts"] = res["status"].value_counts().to_dict()
    report["status_by_ticker"] = {t: g["status"].value_counts().to_dict() for t, g in res.groupby("ticker")}
    report["params_used"] = {t: {k: (None if (isinstance(v, float) and np.isnan(v)) else v)
                                 for k, v in p.items()} for t, p in params.items()}
    (out / "validation_log.json").write_text(json.dumps(report, indent=2, default=str))
    print(f"Validated {len(res)} rows from {res['source_folder'].nunique()} folders of {run_label} -> {out}")
    print(res.groupby(["ticker", "status"]).size().unstack(fill_value=0).to_string())
    print(f"Gate 1 proposal: {len(approved)} rows to price, {len(held)} held back (see validation_report.md)")
    if not len(approved):
        print("NO CONTRACT QUALIFIES: do not dispatch B, C or D. Show the 'No contract qualifies' section of "
              "validation_report.md and ask the human which filter to change.")
    return 0


# ------------------------------------------------------------------ self-test
def _write_folder(run, ticker, expiry, rows, spot, spot_ts, retrieval):
    cols = ["contractSymbol", "lastTradeDate", "strike", "lastPrice", "bid", "ask", "change",
            "percentChange", "volume", "openInterest", "impliedVolatility", "inTheMoney",
            "contractSize", "currency"]
    f = run / ticker / expiry
    f.mkdir(parents=True)
    recs = [dict(zip(cols, [s, ltd, k, 1.0, b, a, 0, 0, 1, 1, iv, True, "REGULAR", "USD"]))
            for (s, ltd, k, b, a, iv) in rows]
    df = pd.DataFrame(recs, columns=cols)
    df[df.contractSymbol.str[-9] == "C"].to_csv(f / "chain_calls.csv", index=False)
    df[df.contractSymbol.str[-9] == "P"].to_csv(f / "chain_puts.csv", index=False)
    pd.DataFrame([{"ticker": ticker, "price": spot, "price_timestamp": spot_ts, "interval": "1m",
                   "source": "synthetic"}]).to_csv(f / "spot.csv", index=False)
    (f / "notes.txt").write_text("")
    (f / "retrieval_log.json").write_text(json.dumps({
        "ticker": ticker, "expiry": expiry, "retrieval_time_utc": retrieval,
        "row_counts": {"calls": int((df.contractSymbol.str[-9] == "C").sum()),
                       "puts": int((df.contractSymbol.str[-9] == "P").sum())},
        "currency": "USD", "rate_tenor_warning": False}))


def _params(retrieval, rate=0.0419, rate_status="FETCHED", spy_style="american"):
    rf = ({"source": "synthetic ^IRX", "as_of": "2026-11-19 00:00:00-05:00",
           "value_continuous": rate, "status": "FETCHED"} if rate_status == "FETCHED"
          else {"value_continuous": None, "status": "MISSING", "reason": "synthetic"})
    def blk(style, settle, q, proxy):
        return {"currency": "USD", "risk_free": rf,
                "dividend": {"source": "synthetic", "proxy_for_underlying": proxy,
                             "yield_continuous": q, "status": "FETCHED"},
                "contract": {"exercise_style": style, "settlement": settle, "multiplier": 100,
                             "basis": "synthetic", "contract_size_field": "REGULAR"}}
    return {"generated_utc": retrieval, "generated_by": "fetch_data.py", "run_failures": [],
            "tickers": {"SPY": blk(spy_style, "physical (shares)", 0.011, False),
                        "^SPX": blk("european", "cash", 0.011, True)},
            "all_inputs_fetched": rate_status == "FETCHED"}


def selftest():
    tmp = Path(tempfile.mkdtemp())
    root = tmp / "raw"
    run = root / "INPUT_run20261120T150000Z"
    ret = "2026-11-20T15:00:00+00:00"
    spot_ts = "2026-11-20 09:59:00-05:00"
    fresh, old = "2026-11-20 14:50:00+00:00", "2026-06-12 16:13:09+00:00"
    _write_folder(run, "SPY", "2027-01-15", [
        ("SPY270115C00600000", old,   600.0, 20.0, 20.4, 1e-5),
        ("SPY270115C00500000", fresh, 500.0, 700.0, 705.0, 0.2),
        ("SPY270115C00800000", fresh, 800.0, 0.0, 0.05, 1e-5),
        ("SPY270115C00300000", fresh, 300.0, 0.0, 0.0, 1e-5),
        ("SPY270115P00580000", fresh, 590.0, 8.0, 8.2, 0.2),
        ("SPY270115P00560000", fresh, 560.0, 8.0, 8.2, 0.2),
        ("SPY270115P00540000", fresh, 540.0, 5.0, 5.2, 0.2),       # blank currency -> NOTE, INFER_IV
        ("SPY270115C00310000", fresh, 310.0, 289.6, 289.8, 0.2),   # 0.2 below floor 290: within scaled tol -> INFER_IV
        ("SPY270115C00320000", fresh, 320.0, 278.3, 278.5, 0.2),   # 1.5 below floor 280: real violation -> FLAG
    ], 600.0, spot_ts, ret)
    _pf = run / "SPY" / "2027-01-15" / "chain_puts.csv"
    _d = pd.read_csv(_pf)
    _d["currency"] = _d["currency"].astype(object)
    _d.loc[_d.contractSymbol == "SPY270115P00540000", "currency"] = np.nan
    _d.to_csv(_pf, index=False)
    _write_folder(run, "^SPX", "2027-03-19", [
        ("SPXW270319P06000000", fresh, 6000.0, 150.0, 152.0, np.nan),
        ("SPX270319C06000000",  fresh, 6000.0, 210.0, 212.0, np.nan),
        ("SPXQ270319C06000000", fresh, 6000.0, 210.0, 212.0, np.nan),
    ], 6000.0, spot_ts, ret)
    def pair_rows(exp, S_true):
        T = (datetime.combine(datetime.strptime(exp, "%Y-%m-%d").date(), time(16, 0), tzinfo=ET)
             - datetime.fromisoformat(ret)).total_seconds() / (365 * 86400)
        rows = []
        for K in (5800, 5900, 6000, 6100, 6200):
            Pm = 150.0
            Cm = Pm + S_true * np.exp(-0.011 * T) - K * np.exp(-0.0419 * T)
            ymd = exp[2:4] + exp[5:7] + exp[8:10]
            rows.append((f"SPXW{ymd}C{K*1000:08d}", fresh, float(K), round(Cm - 0.4, 2), round(Cm + 0.4, 2), np.nan))
            rows.append((f"SPXW{ymd}P{K*1000:08d}", fresh, float(K), Pm - 0.4, Pm + 0.4, np.nan))
        return rows
    _write_folder(run, "^SPX", "2027-04-16", pair_rows("2027-04-16", 6200.0), 6000.0, spot_ts, ret)  # misaligned
    _write_folder(run, "^SPX", "2027-05-21", pair_rows("2027-05-21", 6000.0), 6000.0, spot_ts, ret)  # aligned
    pp = run / "pricing_params.json"
    pp.write_text(json.dumps(_params(ret)))

    def status(out):
        r = pd.read_csv(out / "validated_inputs.csv").set_index("contractSymbol")
        return r["status"].to_dict(), r

    # Known answer (v1.2): a contract repeated in the raw chain (rows 2 and 5) stays in the output twice,
    # both copies FLAG / DUPLICATE_CONTRACT, neither proposed for pricing. Nothing is dropped or merged.
    import shutil
    rd = tmp / "dup" / "INPUT_run20261120T150000Z"
    shutil.copytree(run, rd)
    cf = rd / "SPY" / "2027-01-15" / "chain_calls.csv"
    cc = pd.read_csv(cf)
    cc = pd.concat([cc.iloc[:4], cc.iloc[[1]], cc.iloc[4:]], ignore_index=True)    # row 2 repeated as row 5
    cc.to_csv(cf, index=False)
    dsym = cc.loc[1, "contractSymbol"]
    assert validate(rd, tmp / "odup") == 0
    vd = pd.read_csv(tmp / "odup" / "validated_inputs.csv")
    dd = vd[vd.contractSymbol == dsym]
    assert len(dd) == 2 and (dd.status == "FLAG").all() and dd.reason_codes.str.contains("DUPLICATE_CONTRACT").all()
    assert not pd.read_csv(tmp / "odup" / "approved_rows.csv").contractSymbol.eq(dsym).any()

    # 1) fetched params OK; parent folder passed -> latest INPUT_run* is found
    assert validate(root, tmp / "o1") == 0
    s, r = status(tmp / "o1")
    exp = {"SPY270115C00600000": "INFER_IV", "SPY270115C00500000": "FLAG",
           "SPY270115C00800000": "EXCLUDE", "SPY270115C00300000": "EXCLUDE",
           "SPY270115P00580000": "FLAG", "SPY270115P00560000": "INFER_IV",
           "SPY270115P00540000": "INFER_IV",
           "SPY270115C00310000": "INFER_IV", "SPY270115C00320000": "FLAG",
           "SPXW270319P06000000": "INFER_IV", "SPX270319C06000000": "INFER_IV",
           "SPXQ270319C06000000": "ASK"}
    assert {k: s[k] for k in exp} == exp, {k: (exp[k], s[k]) for k in exp if exp[k] != s[k]}
    mis = [v for k, v in s.items() if "270416" in k]
    ali = [v for k, v in s.items() if "270521" in k]
    assert len(mis) == 10 and set(mis) == {"ASK"}, mis
    assert len(ali) == 10 and set(ali) == {"INFER_IV"}, ali
    assert "SPOT_QUOTE_MISALIGNED" in r.loc["SPXW270416C06000000", "reason_codes"]
    assert abs(r.loc["SPXW270416C06000000", "spot_implied_by_parity"] / 6200 - 1) < 1e-3
    assert r.loc["SPX270319C06000000", "series"] == "AM" and r.loc["SPXW270319P06000000", "series"] == "PM"
    assert "STALE_LAST_TRADE" in r.loc["SPY270115C00600000", "reason_codes"]
    assert "BELOW_LOWER_BOUND" in r.loc["SPY270115C00320000", "reason_codes"]
    all1 = pd.read_csv(tmp / "o1" / "validated_inputs.csv")
    cl = all1[all1["status"].isin(["INFER_IV", "READY"])]                 # usable rows (D's reference legs)
    assert len(cl) == int(r["status"].isin(["INFER_IV", "READY"]).sum())
    assert not {"SPY270115C00320000", "SPXQ270319C06000000"} & set(cl["contractSymbol"])
    assert {"spot_num", "strike_num", "T_years", "risk_free_rate", "dividend_yield", "mid", "days_to_expiry",
            "approved", "hold_reason"} <= set(all1.columns)
    ap1 = pd.read_csv(tmp / "o1" / "approved_rows.csv").set_index("contractSymbol")
    hb1 = all1[~all1["approved"].astype(bool)].set_index("contractSymbol")  # held-back rows
    assert len(ap1) + len(hb1) == len(all1) and not set(ap1.index) & set(hb1.index)
    assert set(all1.loc[all1["approved"].astype(bool), "contractSymbol"]) == set(ap1.index)
    assert not (tmp / "o1" / "options_clean.csv").exists() and not (tmp / "o1" / "held_back_rows.csv").exists()
    assert {"SPY270115C00600000", "SPY270115P00560000", "SPY270115P00540000"} <= set(ap1.index)  # ATM call, OTM puts
    assert "RULE_IN_THE_MONEY" in hb1.loc["SPY270115C00310000", "hold_reason"]
    assert hb1.loc["SPY270115C00500000", "hold_reason"].startswith("STATUS_FLAG")
    assert set(ap1["status"]) <= {"INFER_IV", "READY"} and ap1["otm"].all()
    rep1 = (tmp / "o1" / "validation_report.md").read_text()
    assert "Gate 1 proposal" in rep1 and "Questions for the human (Gate 1)" in rep1
    # Gate 1 rule flags: stricter minimum days, then in-the-money allowed
    assert validate(run, tmp / "o8", min_days=100) == 0
    ap8 = pd.read_csv(tmp / "o8" / "approved_rows.csv")
    all8 = pd.read_csv(tmp / "o8" / "validated_inputs.csv")
    hb8 = all8[~all8["approved"].astype(bool)].set_index("contractSymbol")
    assert not (ap8["ticker"] == "SPY").any() and "RULE_NEAR_EXPIRY" in hb8.loc["SPY270115P00560000", "hold_reason"]
    rep8 = (tmp / "o8" / "validation_report.md").read_text()
    log8 = json.loads((tmp / "o8" / "validation_log.json").read_text())
    assert log8["gate1"]["rules"]["min_days"] == 100 and log8["config"]["gate1_min_days"] == 100
    if len(ap8) == 0:                                    # v1.2: nothing qualifies -> explain each filter
        assert "## No contract qualifies" in rep8 and "Which filter do you want to change" in rep8
        assert log8["gate1"]["no_rows_diagnosis"]
    o10 = validate(run, tmp / "o10", min_days=10_000)
    rep10 = (tmp / "o10" / "validation_report.md").read_text()
    assert o10 == 0 and len(pd.read_csv(tmp / "o10" / "approved_rows.csv")) == 0
    assert "## No contract qualifies" in rep10 and "minimum-days filter removes" in rep10
    d10 = json.loads((tmp / "o10" / "validation_log.json").read_text())["gate1"]["no_rows_diagnosis"]
    assert all(r["blocked_by_min_days"] == r["usable_rows"] for r in d10 if r["usable_rows"])
    assert validate(run, tmp / "o9", include_itm=True) == 0
    assert len(pd.read_csv(tmp / "o9" / "approved_rows.csv")) > len(ap1)
    assert "Inputs fetched automatically" in (tmp / "o1" / "validation_report.md").read_text()

    # 2) rate MISSING in fetched params -> nothing invented, unflagged rows become ASK
    pp.write_text(json.dumps(_params(ret, rate_status="MISSING")))
    assert validate(run, tmp / "o2") == 0
    s, _ = status(tmp / "o2")
    assert s["SPY270115C00600000"] == "ASK" and s["SPY270115C00500000"] == "ASK", s
    assert s["SPY270115P00580000"] == "FLAG" and s["SPXQ270319C06000000"] == "ASK"

    # 3) Gate-1 approved volatility override -> READY
    pp.write_text(json.dumps(_params(ret)))
    (tmp / "ov.json").write_text(json.dumps({"approved_volatility": {
        "SPY": {"value": 0.2, "source": "gate1", "as_of": "2026-11-20"}}}))
    assert validate(run, tmp / "o3", tmp / "ov.json") == 0
    s, _ = status(tmp / "o3")
    assert s["SPY270115C00600000"] == "READY" and s["SPXW270319P06000000"] == "INFER_IV"

    # 4) params contradict product spec (SPY said european) -> FLAG
    pp.write_text(json.dumps(_params(ret, spy_style="european")))
    assert validate(run, tmp / "o4") == 0
    s, r = status(tmp / "o4")
    assert s["SPY270115P00560000"] == "FLAG" and "CONTRACT_FACT_CONFLICT" in r.loc["SPY270115P00560000", "reason_codes"]

    # 5) stale rate quote -> ASK
    p = _params(ret); 
    for b in p["tickers"].values():
        b["risk_free"]["as_of"] = "2026-11-01 00:00:00-05:00"
    pp.write_text(json.dumps(p))
    assert validate(run, tmp / "o5") == 0
    s, _ = status(tmp / "o5")
    assert s["SPY270115P00560000"] == "ASK"

    # 6) structural failures: missing params file, then missing spot.csv
    pp.unlink()
    assert validate(run, tmp / "o6") == 1
    pp.write_text(json.dumps(_params(ret)))
    (run / "SPY" / "2027-01-15" / "spot.csv").unlink()
    assert validate(run, tmp / "o7") == 1

    # 7) product-spec rule shared with fetch_data.py: plain ticker -> american, known index roots as listed,
    #    unknown root (other index, or a root that is not the ticker's own) -> ASK / UNKNOWN_ROOT
    assert product_spec("SPY", "SPY")[:3] == ("american", "physical (shares)", "PM")
    assert product_spec("SPXW", "^SPX")[:3] == ("european", "cash", "PM")
    assert product_spec("AAPL", "AAPL") == ("american", "physical (shares)", "PM", time(16, 0))
    assert product_spec("AAPL", "SPY") is None and product_spec("AAPL", "^SPX") is None
    assert product_spec("NDX", "^NDX")[2:] == ("AM", time(9, 30)) and product_spec("NDXP", "^NDX")[2:] == ("PM", time(16, 0))
    assert product_spec("RUT", "^RUT")[2] == "AM" and product_spec("RUTW", "^RUT")[2] == "PM"
    assert product_spec("XSP", "^XSP")[:3] == ("european", "cash", "PM")
    assert product_spec("VIX", "^VIX") is None and product_spec("FOOX", "^FOO") is None
    assert product_spec("ABCDEF", "ABCDEF") is None                          # 6 letters is not a plain 1-5 letter ticker
    root2 = tmp / "raw2" / "INPUT_run20261120T150000Z"
    _write_folder(root2, "AAPL", "2027-01-15", [("AAPL270115P00200000", fresh, 200.0, 5.0, 5.2, 0.3)],
                  210.0, spot_ts, ret)
    _write_folder(root2, "^NDX", "2027-01-15", [("NDXP270115P20000000", fresh, 20000.0, 150.0, 152.0, 0.2)],
                  21000.0, spot_ts, ret)
    _write_folder(root2, "^VIX", "2027-01-15", [("VIXW270115C00020000", fresh, 20.0, 1.0, 1.1, 0.8)],
                  18.0, spot_ts, ret)
    _write_folder(root2, "^FOO", "2027-01-15", [("FOOX270115P00100000", fresh, 100.0, 5.0, 5.2, 0.3)],
                  105.0, spot_ts, ret)
    p2 = _params(ret)
    p2["tickers"]["AAPL"] = json.loads(json.dumps(p2["tickers"]["SPY"]))
    for t_ in ("^NDX", "^VIX", "^FOO"):
        p2["tickers"][t_] = json.loads(json.dumps(p2["tickers"]["^SPX"]))
    (root2 / "pricing_params.json").write_text(json.dumps(p2))
    assert validate(root2, tmp / "o10") == 0
    s, r = status(tmp / "o10")
    assert s["AAPL270115P00200000"] == "INFER_IV", r.loc["AAPL270115P00200000", "reason_codes"]
    assert r.loc["AAPL270115P00200000", "exercise_style"] == "american" and r.loc["AAPL270115P00200000", "series"] == "PM"
    assert s["NDXP270115P20000000"] == "INFER_IV", r.loc["NDXP270115P20000000", "reason_codes"]
    assert r.loc["NDXP270115P20000000", "exercise_style"] == "european" and r.loc["NDXP270115P20000000", "series"] == "PM"
    assert s["VIXW270115C00020000"] == "ASK" and "UNKNOWN_ROOT" in r.loc["VIXW270115C00020000", "reason_codes"]  # VIX not in specs
    assert s["FOOX270115P00100000"] == "ASK" and "UNKNOWN_ROOT" in r.loc["FOOX270115P00100000", "reason_codes"]
    p2["tickers"]["AAPL"]["contract"]["exercise_style"] = "european"         # params contradict the rule -> FLAG
    (root2 / "pricing_params.json").write_text(json.dumps(p2))
    assert validate(root2, tmp / "o11") == 0
    s, r = status(tmp / "o11")
    assert s["AAPL270115P00200000"] == "FLAG" and "CONTRACT_FACT_CONFLICT" in r.loc["AAPL270115P00200000", "reason_codes"]

    print("SELFTEST PASSED")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, default=None,
                    help="top-level run folder from fetch_data.py: reads <run>/raw, writes <run>/output/1_intake")
    ap.add_argument("--raw", type=Path, default=None, help="(old form) raw folder, or parent containing INPUT_run*")
    ap.add_argument("--out", type=Path, default=None, help="default: <run>/output/1_intake")
    ap.add_argument("--overrides", type=Path, default=None, help="optional Gate-1 file with approved_volatility")
    ap.add_argument("--min-days", type=float, default=None, help="Gate 1 rule: minimum days to expiry (default 2)")
    ap.add_argument("--include-itm", action="store_true", help="Gate 1 rule off: keep in-the-money contracts")
    ap.add_argument("--selftest", action="store_true")
    a, _unknown = ap.parse_known_args()   # ignore extra args injected by Jupyter
    if not a.selftest and a.run is None and a.raw is None:
        ap.error("give --run <run folder made by fetch_data.py> (or the old --raw form)")
    _raw = (a.run / "raw") if a.run else a.raw
    _out = a.out or ((a.run / "output" / "1_intake") if a.run else None)
    code = selftest() if a.selftest else validate(_raw, _out, a.overrides,
                                                  min_days=a.min_days, include_itm=a.include_itm)
    if "ipykernel" in sys.modules:
        print("exit code:", code)
    else:
        sys.exit(code)
