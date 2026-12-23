#!/usr/bin/env python3
"""
review.py - the Reviewer (step 5, after Agent E, before Gate 2).

Question it answers: can the human trust what the pipeline just produced?

Every other step trusts the step before it. If a script had a bug, its numbers would flow into the
decision table and nothing downstream would notice. The Reviewer goes back to the RAW files written by
fetch_data.py and checks the pipeline with its OWN code. It imports nothing from the other scripts:
its Black-Scholes formula, implied-vol solver, CRR tree, parity-forward estimator and hold-reason rules
are written again here, on purpose.

Two kinds of check, every result written as PASS / WARN / FAIL / INFO:

  1. Run-level bookkeeping (all rows)
       R1  every raw contract appears exactly once in the decision table
       R2  approved + held back = raw rows, no overlap
       R3  B, C and D each have one row per approved row
       R4  hash chain: B, C, D and E all read the same approved_rows.csv
       R5  category counts in decision_table.csv = reconcile_log.json
       R6  QUOTE_ARBITRAGE rows = D FAIL rows (both directions)
       R7  every priced row's category re-derived from its own columns with E's rules
       R8  every held-back row has a hold reason
       R9  reconcile_summary.md headline numbers agree with the table
       R10 risk-free rate and dividend yield re-derived from pricing_params.json
       R11 parity-implied spot per chain re-estimated from the raw chains vs D's estimate
       R12 spot age (retrieval time minus spot timestamp) per ticker            [INFO / WARN]
       R13 spot measured before and after every chain: midpoint rule holds, size of the move  [WARN if large]
       R14 Gate 1 binding: the sha256 recorded in gate1_decision.md (what the human approved) equals the
           approved_rows.csv that B, C and D priced                    [WARN if no fingerprint was recorded]
       R15 (v1.1) every copied value in the decision table (B/C prices, IVs, errors, statuses; D verdicts;
           quotes) equals the upstream file it came from, for ALL priced rows
       R16 (v1.1) required numerical results exist and are valid: B/C/D outputs and the decision table must
           have finite, non-negative prices and positive IVs wherever the row's status says they were computed
       R17 (v1.1) the spot range the quotes allow (bid-ask parity feasibility) re-derived per chain with the
           Reviewer's own code vs D's value, which decides INPUT_FORWARD_MISMATCH
       R18 (v1.2) B and C applied the row rules the user approved at Gate 1 (minimum days to expiry,
           out-of-the-money only), and every approved row meets them (moneyness recomputed here)

  2. Row-level recomputation on a reproducible sample (seeded; --per-category rows per category)
       S1  bid, ask, strike and spot in the table equal the raw chain files
       S2  time to expiry recomputed from the expiry date and fixing time
       S3  Black-Scholes implied vol of the mid recomputed with a different solver vs C
       S4  C's out-of-sample price recomputed at C's neighbour vol
       S5  B's CRR price recomputed with an independent tree at B's vol
       S6  monotonicity / convexity with the raw neighbouring strikes vs D's verdict   [WARN if different]
       S7  put-call parity (bid-ask feasibility, v1.1 rule) from the raw quotes vs D's verdict [WARN if different]
       H1  held-back rows: the first hold reason reproduced from the raw quote

     S6/S7 use the raw neighbours without D's outlier isolation, so a difference is a WARN to look at,
     not a FAIL. A FAIL means the Reviewer's own calculation contradicts a number the pipeline reported.

Usage
    python scripts/review.py --run runs/<TICKERS>_<UTC time>            # writes <run>/output/5_review/
    python scripts/review.py --run <run> --per-category 3 --seed 7
    python scripts/review.py --selftest
Exit code: 0 = no FAIL (WARN/INFO allowed), 1 = structural failure (missing file), 2 = at least one FAIL.
The Reviewer never edits any input or output of the earlier steps.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

VERSION = "1.2.0"
NY = ZoneInfo("America/New_York")

# Reviewer's own product facts (deliberately not imported from contract_specs.py)
AM_ROOTS = {"SPX", "NDX", "RUT"}                       # fixing at the 09:30 open
KNOWN_INDEX_ROOTS = {"SPX", "SPXW", "NDX", "NDXP", "RUT", "RUTW", "XSP"}

TOL = {
    "price_abs": 1e-4,        # $ per share, own formula vs pipeline number at the same inputs
    "iv_abs": 1e-4,           # 0.01 vol point
    "T_abs": 1e-9,            # years
    "rate_abs": 1e-12,
    "fwd_gap_pp": 0.05,       # percentage points, raw parity-implied spot vs D's
    "quote_abs": 1e-9,
    "strike_check": 0.01,     # $ for monotone / butterfly at bid/ask (same as D)
    "spot_age_warn_min": 5.0,
    "spot_move_warn_pct": 0.05,
}
CATEGORY_ORDER = ["QUOTE_ARBITRAGE", "INPUT_FORWARD_MISMATCH", "MODELS_DISAGREE_WITH_QUOTE", "ONE_MODEL_FLAG",
                  "UNTESTED", "CONSISTENT_D_WARN", "CONSISTENT", "HELD_BACK"]
SYM_RE = re.compile(r"^(?P<root>[A-Z]+)(?P<ymd>\d{6})(?P<cp>[CP])(?P<k>\d{8})$")


# ============================================================================ own maths
def ncdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def bs(S, K, T, r, q, sig, call: bool) -> float:
    if sig <= 0 or T <= 0:
        fwd = S * math.exp(-q * T) - K * math.exp(-r * T)
        return max(fwd, 0.0) if call else max(-fwd, 0.0)
    sq = sig * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sig * sig) * T) / sq
    d2 = d1 - sq
    if call:
        return S * math.exp(-q * T) * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2)
    return K * math.exp(-r * T) * ncdf(-d2) - S * math.exp(-q * T) * ncdf(-d1)


def bs_vega(S, K, T, r, q, sig) -> float:
    sq = sig * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sig * sig) * T) / sq
    return S * math.exp(-q * T) * math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) * math.sqrt(T)


def implied_vol(price, S, K, T, r, q, call, lo=1e-4, hi=5.0, tol=1e-10) -> float:
    """Safeguarded Newton (bisection fallback). A different algorithm from pricing_2.py's pure bisection."""
    f = lambda s: bs(S, K, T, r, q, s, call) - price
    flo, fhi = f(lo), f(hi)
    if not (flo < 0 < fhi):
        return float("nan")
    s = 0.2
    for _ in range(200):
        fs = f(s)
        if abs(fs) < tol:
            return s
        if fs > 0:
            hi = s
        else:
            lo = s
        v = bs_vega(S, K, T, r, q, s)
        step = s - fs / v if v > 1e-12 else None
        s = step if step is not None and lo < step < hi else 0.5 * (lo + hi)
        if hi - lo < 1e-12:
            break
    return s


def crr(S, K, T, r, q, sig, call: bool, american: bool, n: int) -> float:
    """Plain CRR tree written independently of pricing_1.py (node prices rebuilt each step)."""
    dt = T / n
    u = math.exp(sig * math.sqrt(dt))
    d = 1.0 / u
    p = (math.exp((r - q) * dt) - d) / (u - d)
    disc = math.exp(-r * dt)
    j = np.arange(n + 1)
    ST = S * u ** (2 * j - n)
    V = np.maximum(ST - K, 0.0) if call else np.maximum(K - ST, 0.0)
    for i in range(n - 1, -1, -1):
        V = disc * (p * V[1:] + (1 - p) * V[:-1])
        if american:
            Si = S * u ** (2 * np.arange(i + 1) - i)
            V = np.maximum(V, (Si - K) if call else (K - Si))
    return float(V[0])


def parity_spot(chain: pd.DataFrame, S, T, r, q, moneyness=0.10, max_rel_spread=0.20, min_pairs=3) -> float:
    """Median spot implied by C - P = S e^-qT - K e^-rT over liquid near-the-money same-strike pairs."""
    c = chain[chain.cp == "C"].set_index("strike")
    p = chain[chain.cp == "P"].set_index("strike")
    ks = c.index.intersection(p.index)
    vals = []
    for k in ks:
        cb, ca, pb, pa = c.at[k, "bid"], c.at[k, "ask"], p.at[k, "bid"], p.at[k, "ask"]
        if not (cb > 0 and pb > 0 and ca >= cb and pa >= pb):
            continue
        cm, pm = (cb + ca) / 2, (pb + pa) / 2
        if (ca - cb) / cm > max_rel_spread or (pa - pb) / pm > max_rel_spread or abs(k / S - 1) > moneyness:
            continue
        vals.append((cm - pm + k * math.exp(-r * T)) * math.exp(q * T))
    return float(np.median(vals)) if len(vals) >= min_pairs else float("nan")


def strike_violations(side: pd.DataFrame, K, call: bool, american: bool, r, T, tol) -> list[str]:
    """Executable monotone / slope / butterfly violations involving strike K with its raw neighbours.
    side: one ticker/expiry/root/type, two-sided quotes only, sorted by strike."""
    ks = side.strike.to_numpy(float)
    b, a = side.bid.to_numpy(float), side.ask.to_numpy(float)
    i = int(np.searchsorted(ks, K))
    if i >= len(ks) or abs(ks[i] - K) > 1e-9:
        return ["row not in raw two-sided side-chain"]
    D = 1.0 if american else math.exp(-r * T)
    out = []
    for lo, hi in ((i - 1, i), (i, i + 1)):
        if lo < 0 or hi >= len(ks):
            continue
        dK = ks[hi] - ks[lo]
        direction = (b[hi] - a[lo]) if call else (b[lo] - a[hi])
        slope = (b[lo] - a[hi]) if call else (b[hi] - a[lo])
        if direction > tol:
            out.append(f"monotone {ks[lo]:g}->{ks[hi]:g} by {direction:.4f}")
        if slope > dK * D + tol:
            out.append(f"slope {ks[lo]:g}->{ks[hi]:g} {slope:.4f} > {dK * D:.4f}")
    for m in (i - 1, i, i + 1):
        if m - 1 < 0 or m + 1 >= len(ks):
            continue
        w = (ks[m + 1] - ks[m]) / (ks[m + 1] - ks[m - 1])
        credit = b[m] - (w * a[m - 1] + (1 - w) * a[m + 1])
        if credit > tol:
            out.append(f"butterfly {ks[m-1]:g}/{ks[m]:g}/{ks[m+1]:g} credit {credit:.4f}")
    return out


SHA_RE = re.compile(r"approved_rows\.csv[^\n]*?sha256[^0-9a-f\n]*([0-9a-f]{64})", re.IGNORECASE)


def gate1_fingerprint(text: str) -> str | None:
    """The 64-hex sha256 of approved_rows.csv recorded in gate1_decision.md, or None."""
    m = SHA_RE.search(text or "")
    return m.group(1).lower() if m else None


def derive_category(r, cfg) -> str:
    """E's first-match rule, re-implemented from its documented definition (reconcile.md)."""
    b_tested = r["b_status"] == "PRICED" and pd.notna(r["crr_err_hs"])
    c_tested = r["c_loo_status"] in ("LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE", "LOO_OUTSIDE")
    b_off = b_tested and abs(r["crr_err_hs"]) > cfg["model_tol_hs"]
    c_off = r["c_loo_status"] == "LOO_OUTSIDE"
    if r["d_overall"] == "FAIL":
        return "QUOTE_ARBITRAGE"
    if pd.notna(r["spot_gap_pct"]) and abs(r["spot_gap_pct"]) > cfg["fwd_gap_pct"]:
        return "INPUT_FORWARD_MISMATCH"
    if b_off and c_off:
        return "MODELS_DISAGREE_WITH_QUOTE"
    if b_off != c_off:
        return "ONE_MODEL_FLAG"
    if not (b_tested and c_tested):
        return "UNTESTED"
    if r["d_overall"] == "WARN":
        return "CONSISTENT_D_WARN"
    return "CONSISTENT"


def _code_checks(row: dict, cfg: dict) -> dict:
    """The intake reason codes the Reviewer can reproduce from a raw quote, each -> (holds?, evidence)."""
    S, K, bid, ask, T = row["spot"], row["strike"], row["bid"], row["ask"], row["T"]
    call = row["cp"] == "C"
    has_b, has_a = np.isfinite(bid), np.isfinite(ask)
    out = {}
    out["QUOTE_MISSING"] = (not (has_b and has_a), f"bid={bid}, ask={ask}")
    root = row["root"]
    out["UNKNOWN_ROOT"] = (root not in KNOWN_INDEX_ROOTS and root != row["ticker"], f"root {root}")
    if has_b and has_a:
        out["NEGATIVE_QUOTE"] = (bid < 0 or ask < 0, f"bid={bid}, ask={ask}")
        out["CROSSED_QUOTE"] = (bid > ask, f"bid={bid}, ask={ask}")
        out["ZERO_BID"] = (bid == 0, f"bid={bid}, ask={ask}")
        mid = (bid + ask) / 2
        rel = (ask - bid) / mid if mid > 0 else np.inf
        out["WIDE_SPREAD"] = (rel > cfg["max_rel_spread"], f"rel spread {rel:.3f} vs limit {cfg['max_rel_spread']}")
        r_, q_ = row["r"], row["q"]
        if np.isfinite(r_) and np.isfinite(q_) and T > 0:
            dK, fwd = K * math.exp(-r_ * T), S * math.exp(-q_ * T)
            if row["american"]:
                lo = max(S - K, 0.0) if call else max(K - S, 0.0)
            else:
                lo = max(fwd - dK, 0.0) if call else max(dK - fwd, 0.0)
            tol = max(0.01, 0.0005 * S)
            out["BELOW_LOWER_BOUND"] = (ask < lo - tol, f"ask {ask} vs lower bound {lo:.4f} (tol {tol:.4f})")
    return out


STATUS_DEFAULT_CODES = {   # used only when a hold reason carries no codes (older intake)
    "STATUS_ASK": ("UNKNOWN_ROOT", "QUOTE_MISSING"),
    "STATUS_EXCLUDE": ("ZERO_BID", "WIDE_SPREAD"),
    "STATUS_FLAG": ("CROSSED_QUOTE", "BELOW_LOWER_BOUND", "NEGATIVE_QUOTE"),
}


def hold_reason_holds(reason: str, row: dict, cfg: dict) -> tuple[bool | None, str]:
    """Reproduce the FIRST hold reason of a held-back row from its raw quote. None = cannot judge.
    `reason` is the full hold_reason text, e.g. "STATUS_ASK: QUOTE_MISSING;NEAR_EXPIRY" or
    "RULE_NEAR_EXPIRY(<2d);RULE_IN_THE_MONEY". For a STATUS_* reason, the codes after the colon say WHICH
    problem intake found; only the codes the Reviewer can check are judged (PASS if at least one is
    reproduced, FAIL if none is), and a reason with no checkable code is INFO, never FAIL."""
    head, _, tail = reason.partition(":")
    first = head.split(";")[0].strip()
    S, K, T = row["spot"], row["strike"], row["T"]
    call = row["cp"] == "C"
    if first.startswith("RULE_IN_THE_MONEY"):
        itm = (K < S) if call else (K > S)
        return itm, f"{'call' if call else 'put'} K={K:g}, S={S:.2f}"
    if first.startswith("RULE_NEAR_EXPIRY"):
        return T * 365 < cfg["min_days"], f"{T * 365:.2f} days to expiry"
    if first.startswith("STATUS_"):
        checks = _code_checks(row, cfg)
        codes = [c.strip() for c in tail.split(";") if c.strip()] or list(STATUS_DEFAULT_CODES.get(first, ()))
        judged = [(c, checks[c]) for c in codes if c in checks]
        if not judged:
            return None, f"{first} codes {codes or 'none'}: none checkable by the Reviewer"
        held = [f"{c} ({ev})" for c, (ok, ev) in judged if ok]
        if held:
            return True, "; ".join(held)
        return False, "not reproduced: " + "; ".join(f"{c} ({ev})" for c, (_, ev) in judged)
    return None, "reason not checked by the Reviewer"


# ============================================================================ loading
def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_raw(run: Path) -> pd.DataFrame:
    frames = []
    for tdir in sorted(p for p in (run / "raw").iterdir() if p.is_dir()):
        for edir in sorted(p for p in tdir.iterdir() if p.is_dir()):
            spot = pd.read_csv(edir / "spot.csv")
            log = json.loads((edir / "retrieval_log.json").read_text())
            for cp, fn in (("C", "chain_calls.csv"), ("P", "chain_puts.csv")):
                d = pd.read_csv(edir / fn)
                if d.empty:
                    continue
                frames.append(pd.DataFrame({
                    "id": d["contractSymbol"].astype(str), "ticker": tdir.name, "expiry": edir.name, "cp": cp,
                    "strike": pd.to_numeric(d["strike"], errors="coerce"),
                    "bid": pd.to_numeric(d["bid"], errors="coerce"), "ask": pd.to_numeric(d["ask"], errors="coerce"),
                    "spot": float(spot["price"].iloc[0]), "spot_ts": str(spot["price_timestamp"].iloc[0]),
                    "retrieval": log["retrieval_time_utc"],
                    "spot_move_pct": (float(spot["spot_move_pct"].iloc[0]) if "spot_move_pct" in spot.columns
                                      and pd.notna(spot["spot_move_pct"].iloc[0]) else np.nan),
                    "before_price": (float(spot["before_price"].iloc[0]) if "before_price" in spot.columns
                                     and pd.notna(spot["before_price"].iloc[0]) else np.nan),
                    "after_price": (float(spot["after_price"].iloc[0]) if "after_price" in spot.columns
                                    and pd.notna(spot["after_price"].iloc[0]) else np.nan)}))
    raw = pd.concat(frames, ignore_index=True)
    raw["root"] = raw["id"].str.extract(r"^([A-Z]+)")[0]
    return raw


def year_frac(expiry: str, root: str, retrieval: str) -> float:
    fix = time(9, 30) if root in AM_ROOTS else time(16, 0)
    exp_dt = datetime.combine(datetime.strptime(expiry, "%Y-%m-%d").date(), fix, tzinfo=NY)
    ret = datetime.fromisoformat(retrieval)
    if ret.tzinfo is None:
        ret = ret.replace(tzinfo=timezone.utc)
    return (exp_dt - ret).total_seconds() / (365 * 86400)


# ============================================================================ v1.1 consistency checks
def _feq(a, b, rtol=1e-9, atol=1e-10) -> bool:
    """Equal numbers (NaN == NaN), or equal strings."""
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        sa = "" if (a is None or (isinstance(a, float) and math.isnan(a))) else str(a)
        sb = "" if (b is None or (isinstance(b, float) and math.isnan(b))) else str(b)
        return sa == sb
    if (math.isnan(fa) and math.isnan(fb)) or fa == fb:      # fa == fb also covers +/-inf
        return True
    if not (math.isfinite(fa) and math.isfinite(fb)):
        return False
    return abs(fa - fb) <= atol + rtol * max(abs(fa), abs(fb))


# decision-table column -> (upstream frame, upstream column)
TABLE_SOURCES = {
    "crr_model_price": ("B", "model_price"), "crr_iv_mid": ("B", "iv_mid"),
    "crr_err_hs": ("B", "error_half_spreads"), "b_status": ("B", "b_status"),
    "early_ex_premium": ("B", "early_ex_premium"),
    "bs_model_price": ("C", "model_price_per_share"), "bs_iv_mid": ("C", "iv_mid"),
    "bs_err_hs": ("C", "model_err_in_half_spreads"), "c_loo_status": ("C", "loo_status"),
    "c_forward_check": ("C", "forward_check"),
    "d_overall": ("D", "overall_result"), "d_failed_checks": ("D", "failed_checks"),
    "d_warned_checks": ("D", "warned_checks"),
    "bid": ("A", "bid_num"), "ask": ("A", "ask_num"), "strike": ("A", "strike_num"), "spot": ("A", "spot_num"),
}


def table_vs_upstream(E: pd.DataFrame, up: dict) -> list[str]:
    """R15: every priced row's copied values equal the upstream files. up = {"A","B","C","D": frame indexed by id}."""
    bad = []
    P = E[E.priced.astype(str).str.lower() == "true"]
    for col, (src, ucol) in TABLE_SOURCES.items():
        if col not in P.columns:
            bad.append(f"decision table has no column {col}")
            continue
        U = up.get(src)
        if U is None or ucol not in U.columns:
            bad.append(f"{src} output has no column {ucol}")
            continue
        for rid, val in zip(P["id"], P[col]):
            if rid not in U.index:
                bad.append(f"{rid}: missing from {src} output")
                continue
            if not _feq(val, U.at[rid, ucol]):
                bad.append(f"{rid}: {col} = {val} in table but {U.at[rid, ucol]} in {src}")
    return bad


def _bad_num(x, positive=False) -> bool:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return True
    return (not math.isfinite(v)) or (v <= 0 if positive else v < 0)


def gate1_rule_use(vlog: dict, crr_rep: dict, bs_rep: dict, A: pd.DataFrame) -> list[str]:
    """R18: B and C applied the row rules the user approved at Gate 1, and every approved row meets them.
    Moneyness is recomputed here from strike and spot, not read from Agent A's otm column."""
    rules = (vlog.get("gate1") or {}).get("rules") or {}
    if "min_days" not in rules:
        return ["validation_log.json has no gate1.rules record"]
    want = (float(rules["min_days"]), bool(rules.get("otm_only", True)))
    bad = []
    for who, rep in (("B", crr_rep), ("C", bs_rep)):
        got = rep.get("gate1_rules_applied")
        if not got:
            bad.append(f"{who} report has no gate1_rules_applied")
        elif (float(got.get("min_days", -1)), bool(got.get("otm_only"))) != want:
            bad.append(f"{who} applied min_days={got.get('min_days')}, otm_only={got.get('otm_only')} "
                       f"but Gate 1 approved min_days={want[0]:g}, otm_only={want[1]}")
    days = pd.to_numeric(A["days_to_expiry"], errors="coerce")
    K, S = (pd.to_numeric(A[c], errors="coerce") for c in ("strike_num", "spot_num"))
    call = A["option_type"].astype(str).str.lower().eq("call")
    otm = np.where(call, K >= S, K <= S)
    n_days = int((~(days >= want[0])).sum())
    if n_days:
        bad.append(f"{n_days} approved rows under {want[0]:g} days to expiry")
    if want[1] and int((~otm).sum()):
        bad.append(f"{int((~otm).sum())} approved rows in the money although Gate 1 approved out-of-the-money only")
    return bad


def required_outputs(E: pd.DataFrame, B: pd.DataFrame, C: pd.DataFrame, D: pd.DataFrame) -> list[str]:
    """R16: results that a row's own status says were computed must exist and be valid."""
    bad = []
    for r in B.itertuples(index=False):
        st = str(r.b_status)
        if st not in ("PRICED", "IV_ONLY", "NO_IV", "SKIPPED"):
            bad.append(f"B {r.id}: unknown b_status '{st}'")
        if st in ("PRICED", "IV_ONLY") and _bad_num(r.iv_mid, positive=True):
            bad.append(f"B {r.id}: status {st} but iv_mid = {r.iv_mid}")
        if st == "PRICED":
            if _bad_num(r.model_price):
                bad.append(f"B {r.id}: PRICED but model_price = {r.model_price}")
            if _bad_num(r.vol_used, positive=True):
                bad.append(f"B {r.id}: PRICED but vol_used = {r.vol_used}")
            # error in half-spreads is +/-inf only for a zero-width quote (bid = ask): allowed there
            try:
                e = float(r.error_half_spreads)
                hs = float(getattr(r, "half_spread", float("nan")))
                if math.isnan(e) or (math.isinf(e) and not hs == 0.0):
                    bad.append(f"B {r.id}: PRICED but error_half_spreads = {r.error_half_spreads}")
            except (TypeError, ValueError):
                bad.append(f"B {r.id}: PRICED but error_half_spreads missing")
    for r in C.itertuples(index=False):
        if str(r.iv_status) == "IV_SOLVED" and _bad_num(r.iv_mid, positive=True):
            bad.append(f"C {r.contractSymbol}: IV_SOLVED but iv_mid = {r.iv_mid}")
        if str(r.loo_status) in ("LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE", "LOO_OUTSIDE"):
            if _bad_num(r.model_price_per_share):
                bad.append(f"C {r.contractSymbol}: {r.loo_status} but model price = {r.model_price_per_share}")
            if _bad_num(r.loo_vol, positive=True):
                bad.append(f"C {r.contractSymbol}: {r.loo_status} but loo_vol = {r.loo_vol}")
    for r in D.itertuples(index=False):
        if str(r.overall_result) not in ("PASS", "WARN", "FAIL", "NOT_TESTED"):
            bad.append(f"D {r.contractSymbol}: overall_result '{r.overall_result}'")
    P = E[E.priced.astype(str).str.lower() == "true"]
    for col, pos in (("crr_model_price", False), ("bs_model_price", False), ("crr_iv_mid", True), ("bs_iv_mid", True)):
        if col not in P.columns:
            bad.append(f"decision table: column {col} missing")
            continue
        v = pd.to_numeric(P[col], errors="coerce")
        neg = P[(v < 0) | (pos & (v == 0)) | np.isinf(v)]
        for rid, x in zip(neg["id"], neg[col]):
            bad.append(f"table {rid}: invalid {col} = {x}")
    for col in ("category", "d_overall"):
        if col in P.columns and P[col].isna().any():
            bad.append(f"decision table: {int(P[col].isna().sum())} priced rows without {col}")
    return bad


def pair_range(cb, ca, pb, pa, K, T, r, q, american: bool):
    """Spot range for which some prices inside both bid/ask spreads satisfy parity (own code)."""
    lo, hi = cb - pa, ca - pb
    dr, dq = math.exp(-r * T), math.exp(-q * T)
    if american:            # S e^-qT - K <= C - P <= S - K e^-rT
        return lo + K * dr, (hi + K) / dq
    return (lo + K * dr) / dq, (hi + K * dr) / dq


def largest_overlap(ranges):
    """Own implementation: the range covered by the most ranges. Coverage is evaluated at every endpoint
    and at every midpoint between consecutive endpoints. Returns (a, b, count), or None if two separate
    ranges tie for the most."""
    if not ranges:
        return None
    ends = sorted({x for lo, hi in ranges for x in (lo, hi)})
    cand = []
    for i, x in enumerate(ends):
        cand.append(x)
        if i + 1 < len(ends):
            cand.append((x + ends[i + 1]) / 2)
    cov = [sum(lo <= x <= hi for lo, hi in ranges) for x in cand]
    best = max(cov)
    idx = [i for i, c in enumerate(cov) if c == best]
    if idx[-1] - idx[0] + 1 != len(idx):          # a lower-coverage point between two best groups
        return None
    return cand[idx[0]], cand[idx[-1]], best


def chain_ranges(chain: pd.DataFrame, S, T, r, q, american, moneyness=0.10, max_rel_spread=0.20) -> list:
    """(lo, hi, strike) for liquid near-the-money two-sided pairs of one raw chain."""
    c = chain[chain.cp == "C"].set_index("strike")
    p = chain[chain.cp == "P"].set_index("strike")
    out = []
    for k in c.index.intersection(p.index):
        cb, ca, pb, pa = c.at[k, "bid"], c.at[k, "ask"], p.at[k, "bid"], p.at[k, "ask"]
        if not (cb > 0 and pb > 0 and ca >= cb and pa >= pb):
            continue
        cm, pm = (cb + ca) / 2, (pb + pa) / 2
        if (ca - cb) / cm > max_rel_spread or (pa - pb) / pm > max_rel_spread or abs(k / S - 1) > moneyness:
            continue
        lo, hi = pair_range(cb, ca, pb, pa, k, T, r, q, american)
        out.append((lo, hi, float(k)))
    return out


def parity_verdict(row_range, S, others, min_pairs=3, tol_in=None, tol_ch=None):
    """v1.1 parity rule: FAIL only if this pair cannot meet the largest consistent group of OTHER pairs;
    WARN if the Gate-1 spot is outside this pair's range; else PASS."""
    tol_in = 0.01 + 0.0005 * S if tol_in is None else tol_in
    tol_ch = 0.01 + 0.0002 * S if tol_ch is None else tol_ch
    lo, hi = row_range
    g = largest_overlap([(a, b) for a, b, _ in others])
    if g is not None and g[2] >= min_pairs and (hi < g[0] - tol_ch or lo > g[1] + tol_ch):
        return "FAIL"
    if not (lo - tol_in <= S <= hi + tol_in):
        return "WARN"
    return "PASS"


# ============================================================================ review
class Recorder:
    def __init__(self):
        self.rows = []

    def add(self, check, scope, result, detail, expected="", actual="", diff=None, tol=None):
        self.rows.append(dict(check=check, scope=scope, result=result, expected=expected, actual=actual,
                              diff=diff, tolerance=tol, detail=detail))

    def cmp(self, check, scope, expected, actual, tol, label):
        if expected is None or actual is None or not (np.isfinite(expected) and np.isfinite(actual)):
            self.add(check, scope, "INFO", f"{label}: not comparable (missing value)", expected, actual)
            return
        d = abs(expected - actual)
        self.add(check, scope, "PASS" if d <= tol else "FAIL", label, f"{expected:.10g}", f"{actual:.10g}", d, tol)


def review(run: Path, out: Path, per_category: int = 2, seed: int | None = None) -> int:
    o = run / "output"
    need = {"pricing_params": run / "raw" / "pricing_params.json",
            "approved": o / "1_intake" / "approved_rows.csv", "validated": o / "1_intake" / "validated_inputs.csv",
            "vlog": o / "1_intake" / "validation_log.json",
            "crr": o / "2_pricing" / "CRR_prices.csv", "crr_rep": o / "2_pricing" / "CRR_report.json",
            "bs": o / "2_pricing" / "BS_prices.csv", "bs_rep": o / "2_pricing" / "BS_report.json",
            "d": o / "3_check" / "checks_D.csv", "d_log": o / "3_check" / "checks_D_log.json",
            "table": o / "4_reconcile" / "decision_table.csv", "e_log": o / "4_reconcile" / "reconcile_log.json",
            "e_sum": o / "4_reconcile" / "reconcile_summary.md"}
    missing = [str(p) for p in need.values() if not p.exists()]
    if missing:
        print("STRUCTURAL FAILURE: missing", *missing, sep="\n  ")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    rd = lambda k: pd.read_csv(need[k], low_memory=False)
    js = lambda k: json.loads(need[k].read_text())
    params, vlog, crr_rep, bs_rep, d_log, e_log = (js(k) for k in
                                                   ("pricing_params", "vlog", "crr_rep", "bs_rep", "d_log", "e_log"))
    A, V, B, C, Dd, E = (rd(k) for k in ("approved", "validated", "crr", "bs", "d", "table"))
    if "approved" in V.columns:
        H = V[~V["approved"].astype(str).str.lower().isin(["true", "1"])]
    else:                                   # intake written before held_back_rows.csv was merged in
        H = pd.read_csv(o / "1_intake" / "held_back_rows.csv", low_memory=False)
    raw = load_raw(run)
    rec = Recorder()
    ecfg = e_log.get("config", {"model_tol_hs": 2.0, "fwd_gap_pct": 0.1})
    vcfg = vlog.get("config", {})
    hcfg = {"min_days": float(((vlog.get("gate1") or {}).get("rules") or {}).get("min_days",
                                                                                  vcfg.get("gate1_min_days", 2.0))),
            "max_rel_spread": float(vcfg.get("max_rel_spread", 0.5))}

    # ---------------------------------------------------------------- R1-R3 row conservation
    raw_ids, tab_ids = set(raw.id), set(E.id)
    rec.add("R1", "run", "PASS" if (raw_ids == tab_ids and not E.id.duplicated().any()
                                    and len(raw) == len(E)) else "FAIL",
            f"raw contracts {len(raw)}, decision table rows {len(E)}, missing {len(raw_ids - tab_ids)}, "
            f"extra {len(tab_ids - raw_ids)}, duplicate ids {int(E.id.duplicated().sum())}", len(raw), len(E))
    a_ids, h_ids = set(A.contractSymbol), set(H.contractSymbol)
    rec.add("R2", "run", "PASS" if (len(A) + len(H) == len(raw) and not a_ids & h_ids) else "FAIL",
            f"approved {len(A)} + held back {len(H)} = {len(A) + len(H)} vs raw {len(raw)}; overlap {len(a_ids & h_ids)}",
            len(raw), len(A) + len(H))
    for name, ids in (("B CRR_prices", set(B.id)), ("C BS_prices", set(C.contractSymbol)),
                      ("D checks_D", set(Dd.contractSymbol))):
        rec.add("R3", "run", "PASS" if ids == a_ids else "FAIL",
                f"{name}: {len(ids)} ids vs {len(a_ids)} approved; missing {len(a_ids - ids)}, extra {len(ids - a_ids)}",
                len(a_ids), len(ids))

    # ---------------------------------------------------------------- R4 hash chain
    h = sha256(need["approved"])
    seen = {"B": (crr_rep.get("input_sha256") or {}).get("approved_rows.csv"), "C": bs_rep.get("input_sha256"),
            "D": (d_log.get("inputs_sha256") or {}).get("approved_rows.csv"),
            "E": (e_log.get("inputs_sha256") or {}).get("approved_rows.csv")}
    for k, v in seen.items():
        rec.add("R4", "run", "PASS" if v == h else "FAIL", f"{k} recorded approved_rows.csv sha256",
                h[:16], (v or "none")[:16])

    # ---------------------------------------------------------------- R14 Gate 1 binding
    g1p = o / "1_intake" / "gate1_decision.md"
    if not g1p.exists():
        rec.add("R14", "run", "WARN", "gate1_decision.md not found: no record of what the human approved")
    else:
        fp = gate1_fingerprint(g1p.read_text())
        if fp is None:
            rec.add("R14", "run", "WARN", "gate1_decision.md records the approval but no approved_rows.csv sha256 "
                    "(written before approvals were bound to a fingerprint)")
        else:
            rec.add("R14", "run", "PASS" if fp == h else "FAIL",
                    "approved_rows.csv the human approved at Gate 1 (gate1_decision.md) vs the file B, C and D priced"
                    + ("" if fp == h else ": the rows priced are NOT the rows the human approved"), fp[:16], h[:16])

    # ---------------------------------------------------------------- R5-R8 categories
    got = E.category.value_counts().to_dict()
    logc = {k: int(v) for k, v in (e_log.get("category_counts") or {}).items()}
    rec.add("R5", "run", "PASS" if got == logc else "FAIL", "category counts: decision_table.csv vs reconcile_log.json",
            json.dumps(logc, sort_keys=True), json.dumps(got, sort_keys=True))
    dfail = set(Dd.loc[Dd.overall_result == "FAIL", "contractSymbol"])
    qa = set(E.loc[E.category == "QUOTE_ARBITRAGE", "id"])
    rec.add("R6", "run", "PASS" if dfail == qa else "FAIL",
            f"D FAIL rows {len(dfail)} vs QUOTE_ARBITRAGE rows {len(qa)}; D FAIL not QA {len(dfail - qa)}, "
            f"QA not D FAIL {len(qa - dfail)}", len(dfail), len(qa))
    P = E[E.priced.astype(str).str.lower() == "true"].copy()
    nogap = P.spot_gap_pct.isna()
    der = P[~nogap].apply(lambda r: derive_category(r, ecfg), axis=1)
    bad = P[~nogap][der != P[~nogap].category]
    rec.add("R7", "run", "PASS" if bad.empty else "FAIL",
            f"{len(der)} priced rows re-derived with E's rules, {len(bad)} disagree"
            + (f" (e.g. {bad.id.iloc[0]}: table {bad.category.iloc[0]}, reviewer {der[bad.index[0]]})" if len(bad) else "")
            + f"; {int(nogap.sum())} rows have no chain parity estimate (E used a C/B fallback) and were not re-derived",
            len(der), len(der) - len(bad))
    HB = E[E.category == "HELD_BACK"]
    empty = HB.a_hold_reason.isna() | (HB.a_hold_reason.astype(str).str.strip() == "")
    rec.add("R8", "run", "PASS" if not empty.any() and len(HB) == len(H) else "FAIL",
            f"held-back rows {len(HB)} (intake {len(H)}), {int(empty.sum())} without a hold reason", len(H), len(HB))

    # ---------------------------------------------------------------- R9 summary text
    txt = need["e_sum"].read_text()
    m_int = re.search(r"Integrity: \*\*(\w+)\*\*", txt)
    ok_txt = (m_int.group(1) == "OK") if m_int else None
    rec.add("R9", "run", "PASS" if ok_txt == bool(e_log.get("integrity_ok")) else "FAIL",
            "integrity line in reconcile_summary.md vs reconcile_log.json", e_log.get("integrity_ok"), ok_txt)
    m_rows = re.search(r"Rows: (\d+) = (\d+) priced .*? \+ (\d+) held back", txt)
    if m_rows:
        n, pz, hb = map(int, m_rows.groups())
        rec.add("R9", "run", "PASS" if (n, pz, hb) == (len(E), len(P), len(HB)) else "FAIL",
                "summary 'Rows:' line vs decision table", f"{len(E)}={len(P)}+{len(HB)}", f"{n}={pz}+{hb}")
    m_acc = re.search(r"accept the (\d+) CONSISTENT", txt)
    if m_acc:
        n_ok = int(E.category.isin(["CONSISTENT", "CONSISTENT_D_WARN", "UNTESTED"]).sum())
        rec.add("R9", "run", "PASS" if int(m_acc.group(1)) == n_ok else "FAIL",
                "Gate 2 acceptance count in the summary vs table", n_ok, int(m_acc.group(1)))

    # ---------------------------------------------------------------- R10 inputs
    for t, blk in (params.get("tickers") or {}).items():
        rf, dv = blk.get("risk_free") or {}, blk.get("dividend") or {}
        rows_t = A[A.ticker == t]
        if rows_t.empty:
            continue
        if rf.get("raw_quote_percent") is not None:
            rec.cmp("R10", f"run:{t}", math.log(1 + rf["raw_quote_percent"] / 100),
                    float(rows_t.risk_free_rate.iloc[0]), TOL["rate_abs"],
                    f"{t} continuous rate = ln(1 + ^IRX {rf['raw_quote_percent']:.4f}%/100)")
        if dv.get("ttm_dividends_per_share") is not None and dv.get("spot_used"):
            rec.cmp("R10", f"run:{t}", math.log(1 + dv["ttm_dividends_per_share"] / dv["spot_used"]),
                    float(rows_t.dividend_yield.iloc[0]), TOL["rate_abs"],
                    f"{t} continuous dividend yield = ln(1 + {dv['ttm_dividends_per_share']:.3f}/{dv['spot_used']:.2f})")
        if rows_t.risk_free_rate.nunique() > 1 or rows_t.dividend_yield.nunique() > 1:
            rec.add("R10", f"run:{t}", "FAIL", f"{t}: more than one r or q value in approved rows")

    # ---------------------------------------------------------------- R11 parity-implied spot per chain
    rq = {t: (float(g.risk_free_rate.iloc[0]), float(g.dividend_yield.iloc[0])) for t, g in A.groupby("ticker")}
    d_fwd = {(f["ticker"], f["expiry"], f["series"]): f["spot_gap_pct"] for f in d_log.get("chain_forwards", [])}
    series_of = {"SPX": "AM", "NDX": "AM", "RUT": "AM"}
    raw2 = raw[(raw.bid > 0) & (raw.ask >= raw.bid)]
    for (t, e, root), g in raw2.groupby(["ticker", "expiry", "root"]):
        if t not in rq:
            continue
        S = float(g.spot.iloc[0])
        T = year_frac(e, root, g.retrieval.iloc[0])
        if T <= 0:
            continue
        r_, q_ = rq[t]
        s_hat = parity_spot(g, S, T, r_, q_)
        key = (t, e, series_of.get(root, "PM"))
        if not np.isfinite(s_hat) or key not in d_fwd:
            continue
        mine = 100 * (s_hat / S - 1)
        rec.cmp("R11", f"chain:{t}|{e}|{root}", d_fwd[key], mine, TOL["fwd_gap_pp"],
                f"parity-implied spot gap % (D vs Reviewer from raw chain, root {root})")

    # ---------------------------------------------------------------- R17 bid-ask feasible spot range per chain
    d_out = {(f["ticker"], f["expiry"], f["series"]): f.get("spot_outside_feasible_pct")
             for f in d_log.get("chain_forwards", [])}
    fgap = float(ecfg.get("fwd_gap_pct", 0.1))
    if not any(v is not None for v in d_out.values()):
        rec.add("R17", "run", "INFO", "D log has no bid-ask feasibility field (checks.py before v1.1); R17 not run")
    for (t, e, root), g in raw2.groupby(["ticker", "expiry", "root"]):
        key = (t, e, series_of.get(root, "PM"))
        if t not in rq or d_out.get(key) is None:
            continue
        S = float(g.spot.iloc[0])
        T = year_frac(e, root, g.retrieval.iloc[0])
        if T <= 0:
            continue
        r_, q_ = rq[t]
        rng_ = largest_overlap([(a, b) for a, b, _ in chain_ranges(g, S, T, r_, q_, american=(root == t))])
        dv = d_out[key]
        if rng_ is None or rng_[2] < 3 or (isinstance(dv, float) and math.isnan(dv)):
            rec.add("R17", f"chain:{t}|{e}|{root}", "INFO",
                    f"feasible spot range not comparable (Reviewer group {rng_}, D {dv})", dv, "")
            continue
        tol = 0.01 + 0.0002 * S
        dist = max(rng_[0] - tol - S, S - (rng_[1] + tol), 0.0)
        mine = 100 * (1.0 if S < rng_[0] else -1.0) * dist / S
        same_call = (abs(mine) > fgap) == (abs(float(dv)) > fgap)
        diff = abs(mine - float(dv))
        rec.add("R17", f"chain:{t}|{e}|{root}", "PASS" if same_call and diff <= TOL["fwd_gap_pp"] else "WARN",
                f"Gate-1 spot outside the bid-ask feasible range, % (D vs Reviewer; mismatch above {fgap}%)"
                + ("" if same_call else " - the mismatch decision differs (D uses only usable, non-outlier quotes)"),
                f"{float(dv):.4f}", f"{mine:.4f}", diff, TOL["fwd_gap_pp"])

    # ---------------------------------------------------------------- R12 spot age, R13 spot move
    chains = raw.groupby(["ticker", "expiry"]).first().reset_index()
    chains["age_min"] = (pd.to_datetime(chains.retrieval, utc=True, format="ISO8601")
                         - pd.to_datetime(chains.spot_ts, utc=True, format="ISO8601")).dt.total_seconds() / 60
    for t, g in chains.groupby("ticker"):
        age = float(g.age_min.max())
        rec.add("R12", f"run:{t}", "WARN" if age > TOL["spot_age_warn_min"] else "INFO",
                f"{t} oldest spot timestamp is {age:.1f} min before its chain's retrieval time "
                f"(median {g.age_min.median():.1f} min over {len(g)} chains; Yahoo quotes carry no timestamp)",
                "", f"{age:.1f} min")
        mv = g.spot_move_pct.dropna()
        if len(mv):
            # midpoint rule: the spot used must sit between the before and after readings
            mid_ok = ((g.spot - (g.before_price + g.after_price) / 2).abs() <= 1e-6 * g.spot).all()
            rec.add("R13", f"run:{t}", "PASS" if mid_ok else "FAIL",
                    f"{t} spot used = midpoint of the readings before and after each chain ({len(g)} chains)")
            big = (mv.abs() > TOL["spot_move_warn_pct"]).sum()
            rec.add("R13", f"run:{t}", "WARN" if big else "INFO",
                    f"{t} spot move while a chain downloaded: median |move| {mv.abs().median():.4f}%, max "
                    f"{mv.abs().max():.4f}%; {big} of {len(mv)} chains above {TOL['spot_move_warn_pct']}%",
                    "", f"{mv.abs().max():.4f}%")
        else:
            rec.add("R13", f"run:{t}", "INFO", f"{t}: no before/after spot readings in this run (older fetch_data.py)")

    # ---------------------------------------------------------------- R15 table vs upstream, R16 required outputs
    up = {"A": A.drop_duplicates("contractSymbol").set_index("contractSymbol"),
          "B": B.drop_duplicates("id").set_index("id"),
          "C": C.drop_duplicates("contractSymbol").set_index("contractSymbol"),
          "D": Dd.drop_duplicates("contractSymbol").set_index("contractSymbol")}
    bad15 = table_vs_upstream(E, up)
    rec.add("R15", "run", "PASS" if not bad15 else "FAIL",
            f"{len(TABLE_SOURCES)} copied columns x {int((E.priced.astype(str).str.lower() == 'true').sum())} priced "
            f"rows compared with A/B/C/D outputs: {len(bad15)} differences"
            + (f" (e.g. {'; '.join(bad15[:3])})" if bad15 else ""), 0, len(bad15))
    bad16 = required_outputs(E, B, C, Dd)
    rec.add("R16", "run", "PASS" if not bad16 else "FAIL",
            f"required numerical results present and valid in B, C, D and the decision table: {len(bad16)} problems"
            + (f" (e.g. {'; '.join(bad16[:3])})" if bad16 else ""), 0, len(bad16))

    bad18 = gate1_rule_use(vlog, crr_rep, bs_rep, A)
    rules18 = (vlog.get("gate1") or {}).get("rules") or {}
    rec.add("R18", "run", "PASS" if not bad18 else "FAIL",
            f"B and C applied the Gate-1 rules the user approved (min_days={rules18.get('min_days')}, "
            f"otm_only={rules18.get('otm_only')}) and every approved row meets them: {len(bad18)} problems"
            + (f" ({'; '.join(bad18[:3])})" if bad18 else ""), 0, len(bad18))

    # ---------------------------------------------------------------- sample
    seed = seed if seed is not None else int(hashlib.sha256(run.name.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    sample = []
    for cat in CATEGORY_ORDER[:-1]:
        ids = sorted(P.loc[P.category == cat, "id"])
        sample += [(cat, i) for i in rng.choice(ids, size=min(per_category, len(ids)), replace=False)] if ids else []
    HB2 = HB.assign(first=HB.a_hold_reason.astype(str).str.split(":").str[0].str.split(";").str[0])
    for reason in sorted(HB2["first"].unique()):
        ids = sorted(HB2.loc[HB2["first"] == reason, "id"])
        sample += [("HELD_BACK", i) for i in rng.choice(ids, size=min(per_category, len(ids)), replace=False)]

    rawi, Ai, Bi, Ci, Di, Ei = (raw.set_index("id"), A.set_index("contractSymbol"), B.set_index("id"),
                                C.set_index("contractSymbol"), Dd.set_index("contractSymbol"), E.set_index("id"))
    n_tree = int((crr_rep.get("config") or {}).get("n_steps", 200))
    sides = {k: g.sort_values("strike") for k, g in raw2.groupby(["ticker", "expiry", "root", "cp"])}

    for cat, i in sample:
        rw, er = rawi.loc[i], Ei.loc[i]
        scope = f"row:{i}"
        call, root = rw.cp == "C", rw.root
        T = year_frac(rw.expiry, root, rw.retrieval)
        if cat == "HELD_BACK":
            full_reason = str(er.a_hold_reason)
            reason = full_reason.split(":")[0].split(";")[0]
            r_, q_ = rq.get(rw.ticker, (np.nan, np.nan))
            ok, why = hold_reason_holds(full_reason, dict(spot=rw.spot, strike=rw.strike, bid=rw.bid, ask=rw.ask, T=T,
                                                     cp=rw.cp, r=r_, q=q_, root=root, ticker=rw.ticker,
                                                     american=root == rw.ticker), hcfg)
            rec.add("H1", scope, "INFO" if ok is None else ("PASS" if ok else "FAIL"),
                    f"[{cat}] hold reason '{reason}' reproduced from raw quote: {why}", reason, why)
            continue
        a, b, c, d = Ai.loc[i], Bi.loc[i], Ci.loc[i], Di.loc[i]
        S, K, r_, q_ = float(rw.spot), float(rw.strike), float(a.risk_free_rate), float(a.dividend_yield)
        american = str(a.exercise_style).lower() == "american"
        mid = (rw.bid + rw.ask) / 2
        # S1 quotes
        same = all(abs(x - y) <= TOL["quote_abs"] for x, y in
                   ((rw.bid, er.bid), (rw.ask, er.ask), (rw.strike, er.strike), (rw.spot, er.spot)))
        rec.add("S1", scope, "PASS" if same else "FAIL", f"[{cat}] bid/ask/strike/spot in table equal raw chain files",
                f"{rw.bid}/{rw.ask}/{rw.strike:g}/{rw.spot:.4f}", f"{er.bid}/{er.ask}/{er.strike:g}/{er.spot:.4f}")
        # S2 time
        rec.cmp("S2", scope, T, float(a.T_years), TOL["T_abs"],
                f"[{cat}] years to {'09:30' if root in AM_ROOTS else '16:00'} NY fixing on {rw.expiry}")
        # S3 BS implied vol (own solver)
        iv = implied_vol(mid, S, K, T, r_, q_, call)
        rec.cmp("S3", scope, float(c.iv_mid), iv, TOL["iv_abs"], f"[{cat}] Black-Scholes IV of mid {mid:.4f}")
        # S4 C's out-of-sample price at C's neighbour vol
        if pd.notna(c.loo_vol) and pd.notna(c.model_price_per_share):
            rec.cmp("S4", scope, float(c.model_price_per_share), bs(S, K, T, r_, q_, float(c.loo_vol), call),
                    TOL["price_abs"], f"[{cat}] BS price at C's neighbour vol {float(c.loo_vol):.4f}")
        # S5 B's CRR price at B's vol (own tree, same n)
        if pd.notna(b.vol_used) and pd.notna(b.model_price):
            mine = crr(S, K, T, r_, q_, float(b.vol_used), call, american, n_tree)
            rec.cmp("S5", scope, float(b.model_price), mine, TOL["price_abs"],
                    f"[{cat}] CRR ({'American' if american else 'European'}, n={n_tree}) at B's vol {float(b.vol_used):.4f}")
        # S6 strike checks against raw neighbours
        side = sides.get((rw.ticker, rw.expiry, root, rw.cp))
        if side is not None:
            viol = strike_violations(side, K, call, american, r_, T, TOL["strike_check"])
            d_strike_fail = any(x in str(d.failed_checks) for x in ("monotone", "convex"))
            mine_fail = bool(viol) and viol != ["row not in raw two-sided side-chain"]
            rec.add("S6", scope, "PASS" if mine_fail == d_strike_fail else "WARN",
                    f"[{cat}] raw-neighbour strike checks: {'; '.join(viol) if viol else 'no executable violation'}"
                    f" | D strike verdict: {'FAIL' if d_strike_fail else 'no strike FAIL'}"
                    + ("" if mine_fail == d_strike_fail else " (D isolates outlier quotes first; look at this row)"),
                    "FAIL" if d_strike_fail else "no FAIL", "FAIL" if mine_fail else "no FAIL")
        # S7 put-call parity, v1.1 rule (bid-ask feasibility), European equality / American bounds
        other = rawi[(rawi.ticker == rw.ticker) & (rawi.expiry == rw.expiry) & (rawi.root == root)
                     & (rawi.cp != rw.cp) & (abs(rawi.strike - K) < 1e-9)]
        dps = str(d.parity_status) if pd.notna(d.parity_status) else "NA"
        if len(other) and other.bid.iloc[0] > 0 and other.ask.iloc[0] >= other.bid.iloc[0]:
            o_ = other.iloc[0]
            cb, ca, pb, pa = (rw.bid, rw.ask, o_.bid, o_.ask) if call else (o_.bid, o_.ask, rw.bid, rw.ask)
            rr = pair_range(cb, ca, pb, pa, K, T, r_, q_, american)
            g = raw2[(raw2.ticker == rw.ticker) & (raw2.expiry == rw.expiry) & (raw2.root == root)]
            others = [x for x in chain_ranges(g, S, T, r_, q_, american) if abs(x[2] - K) > 1e-9]
            mine = parity_verdict(rr, S, others)
            rec.add("S7", scope, "PASS" if mine == dps else ("INFO" if dps == "NA" else "WARN"),
                    f"[{cat}] {'American bounds' if american else 'European'} parity: bid/ask allow spot "
                    f"[{rr[0]:.2f}, {rr[1]:.2f}], Gate-1 spot {S:.2f}: Reviewer {mine}, D {dps}"
                    + ("" if mine == dps or dps == "NA" else " (D uses only usable, non-outlier quotes)"), dps, mine)
        else:
            rec.add("S7", scope, "INFO", f"[{cat}] no two-sided raw parity partner; D parity {dps}", dps, "NA")

    # ---------------------------------------------------------------- write
    res = pd.DataFrame(rec.rows)
    res.to_csv(out / "review_checks.csv", index=False)
    counts = res.result.value_counts().reindex(["PASS", "WARN", "FAIL", "INFO"], fill_value=0)
    verdict = "FAIL" if counts["FAIL"] else ("PASS with warnings" if counts["WARN"] else "PASS")
    L = [f"# Reviewer - independent review of {run.name} (review.py v{VERSION})", "",
         f"- Verdict: **{verdict}** ({counts['PASS']} PASS, {counts['WARN']} WARN, {counts['FAIL']} FAIL, "
         f"{counts['INFO']} INFO)",
         f"- Sample: {len(sample)} rows ({per_category} per category and per hold reason), seed {seed}",
         "- The Reviewer re-reads the raw chain files and uses its own code (Black-Scholes, implied-vol solver, "
         "CRR tree, parity forward, hold-reason rules). It imports nothing from the other scripts and changes "
         "nothing.", "",
         "## 1. Run-level checks", "",
         "| Check | Scope | Result | Detail |", "|---|---|---|---|"]
    for r in res[~res.scope.str.startswith("row:") & (res.check != "R11")].itertuples():
        L.append(f"| {r.check} | {r.scope} | {r.result} | {str(r.detail).replace('|', '/')} |")
    r11 = res[res.check == "R11"]
    if len(r11):
        L += ["", f"R11 parity-implied spot, Reviewer vs D: {int((r11.result == 'PASS').sum())} of {len(r11)} "
              f"chains within {TOL['fwd_gap_pp']} percentage points; largest difference "
              f"{pd.to_numeric(r11['diff']).max():.4f} pp."]
        if (r11.result != "PASS").any():
            L += [f"- {r.scope}: {r.detail} D {r.expected} vs Reviewer {r.actual}"
                  for r in r11[r11.result != "PASS"].itertuples()]
    L += ["", "## 2. Sampled rows (recomputed from the raw files)", "",
          "| Check | Row | Result | Expected (pipeline) | Reviewer | Detail |", "|---|---|---|---|---|---|"]
    for r in res[res.scope.str.startswith("row:")].itertuples():
        L.append(f"| {r.check} | `{r.scope[4:]}` | {r.result} | {r.expected} | {r.actual} | "
                 f"{str(r.detail).replace('|', '/')} |")
    L += ["", "## How to read this",
          "- **FAIL**: the Reviewer's own calculation contradicts a number or count the pipeline reported. "
          "Do not accept the run at Gate 2 until it is explained.",
          "- **WARN**: a difference that has a known innocent cause (D's outlier isolation, a stale spot). Look at it.",
          "- **INFO**: context only.",
          "- PASS shows the pipeline did what it says with the inputs it was given: counts conserved, every "
          "copied value equal to its source, required results present and valid, and the sampled rows recomputed "
          "with independent code. It does not show that the inputs (spot, rate, dividend) are right, that a "
          "quote is tradable, or that a model price is a fair value.", "",
          "## Limitations",
          "- Recalculation (S3-S7) uses a sample; the run-level checks R1-R17 cover all rows.",
          "- Same raw snapshot as the pipeline: the Reviewer cannot detect a wrong Yahoo quote, only a wrong "
          "calculation or a broken handoff.",
          "- S6/S7 use raw neighbours without outlier isolation, so they can differ from D for legitimate reasons."]
    (out / "review_summary.md").write_text("\n".join(L) + "\n")
    (out / "review_log.json").write_text(json.dumps({
        "script": "review.py", "version": VERSION, "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "run": run.name, "seed": seed, "per_category": per_category, "tolerances": TOL,
        "inputs_sha256": {k: sha256(p) for k, p in need.items()},
        "counts": counts.to_dict(), "verdict": verdict, "sample": [i for _, i in sample]}, indent=2, default=str))
    print(f"Reviewer: {verdict} - {counts.to_dict()} -> {out}")
    return 2 if counts["FAIL"] else 0


# ============================================================================ self-test
def selftest() -> int:
    ok = []
    t = lambda name, cond: ok.append((name, bool(cond))) or print(f"[{'PASS' if cond else 'FAIL'}] {name}")
    t("BS Lecture 15 call 10.4506", abs(bs(100, 100, 1, .05, 0, .2, True) - 10.4506) < 1e-3)
    t("BS Lecture 15 put 5.5735", abs(bs(100, 100, 1, .05, 0, .2, False) - 5.5735) < 1e-3)
    S, K, T, r, q = 7200.0, 7300.0, 0.05, 0.041, 0.0105
    t("BS put-call parity with dividends",
      abs(bs(S, K, T, r, q, .15, True) - bs(S, K, T, r, q, .15, False) - (S * math.exp(-q * T) - K * math.exp(-r * T))) < 1e-8)
    t("IV round trip (call, put, deep OTM)",
      all(abs(implied_vol(bs(S, k, T, r, q, .22, c), S, k, T, r, q, c) - .22) < 1e-7
          for k in (6500, 7300, 8000) for c in (True, False)))
    t("IV impossible price -> nan", math.isnan(implied_vol(2 * S, S, K, T, r, q, True)))
    t("European CRR n=1000 -> BS (10.45)", abs(crr(100, 100, 1, .05, 0, .2, True, False, 1000) - 10.4506) < 0.01)
    t("American put >= European put", crr(90, 100, 1, .05, 0, .2, False, True, 400) > bs(90, 100, 1, .05, 0, .2, False))
    t("no-dividend American call = European call",
      abs(crr(100, 100, 1, .05, 0, .2, True, True, 300) - crr(100, 100, 1, .05, 0, .2, True, False, 300)) < 1e-9)
    # parity forward recovers a known spot (quotes made at S_true, file spot differs)
    S_true, S_file = 7300.0, 7290.0
    rows = []
    for k in np.arange(6800, 7801, 25.0):
        for c in (True, False):
            px = bs(S_true, k, T, r, q, .16, c)
            rows.append(dict(cp="C" if c else "P", strike=k, bid=px * .995, ask=px * 1.005))
    ch = pd.DataFrame(rows)
    t("parity spot recovers the quotes' spot", abs(parity_spot(ch, S_file, T, r, q) - S_true) < 0.5)
    # strike checks: clean chain none, injected butterfly credit found
    side = ch[ch.cp == "C"].sort_values("strike").reset_index(drop=True)
    t("clean side-chain: no violation", strike_violations(side, 7300.0, True, False, r, T, 0.01) == [])
    bump = side.copy()
    j = bump.index[bump.strike == 7300.0][0]
    bump.loc[j, ["bid", "ask"]] *= 1.5
    t("overpriced middle strike: butterfly credit found",
      any("butterfly" in v for v in strike_violations(bump, 7300.0, True, False, r, T, 0.01)))
    # category rule
    base = dict(b_status="PRICED", crr_err_hs=0.5, c_loo_status="LOO_INSIDE", d_overall="PASS", spot_gap_pct=0.02)
    cfg = {"model_tol_hs": 2.0, "fwd_gap_pct": 0.1}
    cases = [({}, "CONSISTENT"), ({"d_overall": "WARN"}, "CONSISTENT_D_WARN"),
             ({"d_overall": "FAIL", "spot_gap_pct": 0.5}, "QUOTE_ARBITRAGE"),
             ({"spot_gap_pct": -0.2, "crr_err_hs": 9}, "INPUT_FORWARD_MISMATCH"),
             ({"crr_err_hs": 5, "c_loo_status": "LOO_OUTSIDE"}, "MODELS_DISAGREE_WITH_QUOTE"),
             ({"crr_err_hs": 5}, "ONE_MODEL_FLAG"), ({"c_loo_status": "LOO_EDGE"}, "UNTESTED"),
             ({"crr_err_hs": 2.0}, "CONSISTENT")]
    t("category rule (8 cases)", all(derive_category({**base, **o}, cfg) == e for o, e in cases))
    # hold reasons
    hc = {"min_days": 2.0, "max_rel_spread": 0.5}
    row = dict(spot=100.0, strike=90.0, bid=10.5, ask=10.7, T=0.1, cp="C", r=.04, q=0., root="SPY", ticker="SPY",
               american=True)
    t("hold reason ITM call reproduced", hold_reason_holds("RULE_IN_THE_MONEY", row, hc)[0] is True)
    t("hold reason ITM wrong side rejected", hold_reason_holds("RULE_IN_THE_MONEY", {**row, "strike": 110.0}, hc)[0] is False)
    t("hold reason zero bid reproduced", hold_reason_holds("STATUS_EXCLUDE", {**row, "bid": 0.0}, hc)[0] is True)
    t("hold reason near expiry reproduced", hold_reason_holds("RULE_NEAR_EXPIRY(<2d)", {**row, "T": 1 / 365}, hc)[0] is True)
    t("hold reason unknown root reproduced",
      hold_reason_holds("STATUS_ASK", {**row, "root": "SPXO", "ticker": "^SPX"}, hc)[0] is True)
    t("hold reason unknown root reproduced (with code)",
      hold_reason_holds("STATUS_ASK: UNKNOWN_ROOT", {**row, "root": "SPXO", "ticker": "^SPX"}, hc)[0] is True)
    # the Dec 10 case: a known root with a one-sided quote is STATUS_ASK: QUOTE_MISSING, not an error
    t("hold reason missing bid reproduced (SPY261222C00734000 case)",
      hold_reason_holds("STATUS_ASK: QUOTE_MISSING;NEAR_EXPIRY", {**row, "bid": float("nan"), "ask": 2.99}, hc)[0] is True)
    t("hold reason missing quote not claimed when both sides exist",
      hold_reason_holds("STATUS_ASK: QUOTE_MISSING", row, hc)[0] is False)
    t("ASK reason the Reviewer cannot check -> INFO, not FAIL",
      hold_reason_holds("STATUS_ASK: RATE_MISSING", row, hc)[0] is None)
    t("FLAG above upper bound (not checkable) -> INFO, not FAIL",
      hold_reason_holds("STATUS_FLAG: ABOVE_UPPER_BOUND", row, hc)[0] is None)
    t("EXCLUDE wide spread reproduced (with code)",
      hold_reason_holds("STATUS_EXCLUDE: WIDE_SPREAD", {**row, "bid": 1.0, "ask": 3.0}, hc)[0] is True)
    t("hold reason below lower bound reproduced", hold_reason_holds("STATUS_FLAG", {**row, "ask": 8.0, "bid": 7.9}, hc)[0] is True)
    t("year fraction: SPX AM fixes 6.5 h before SPXW PM",
      abs((year_frac("2026-12-18", "SPXW", "2026-12-04T15:00:00+00:00")
           - year_frac("2026-12-18", "SPX", "2026-12-04T15:00:00+00:00")) * 365 * 24 - 6.5) < 1e-9)
    fp = "ab" * 32
    t("gate1 fingerprint parsed", gate1_fingerprint(f"- approved_rows.csv sha256: `{fp}`\n") == fp)
    t("gate1 without fingerprint -> None", gate1_fingerprint("- User approved: inputs\n") is None)
    # ---- v1.1 regression tests: the professor's tampering cases must FAIL
    def mini():
        A_ = pd.DataFrame({"contractSymbol": ["X1", "X2"], "bid_num": [1.0, 2.0], "ask_num": [1.2, 2.2],
                           "strike_num": [100.0, 105.0], "spot_num": [102.0, 102.0]})
        B_ = pd.DataFrame({"id": ["X1", "X2"], "b_status": ["PRICED", "IV_ONLY"], "iv_mid": [0.2, 0.25],
                           "vol_used": [0.21, np.nan], "model_price": [1.15, np.nan],
                           "error_half_spreads": [0.5, np.nan], "early_ex_premium": [0.0, np.nan]})
        C_ = pd.DataFrame({"contractSymbol": ["X1", "X2"], "iv_status": ["IV_SOLVED", "IV_SOLVED"],
                           "iv_mid": [0.2, 0.25], "loo_status": ["LOO_INSIDE", "LOO_EDGE"],
                           "loo_vol": [0.21, np.nan], "model_price_per_share": [1.12, np.nan],
                           "model_err_in_half_spreads": [0.3, np.nan], "forward_check": ["OK", "OK"]})
        D_ = pd.DataFrame({"contractSymbol": ["X1", "X2"], "overall_result": ["PASS", "WARN"],
                           "failed_checks": [np.nan, np.nan], "warned_checks": [np.nan, "parity"]})
        E_ = pd.DataFrame({"id": ["X1", "X2"], "priced": [True, True], "category": ["CONSISTENT", "UNTESTED"],
                           "crr_model_price": [1.15, np.nan], "crr_iv_mid": [0.2, 0.25], "crr_err_hs": [0.5, np.nan],
                           "b_status": ["PRICED", "IV_ONLY"], "early_ex_premium": [0.0, np.nan],
                           "bs_model_price": [1.12, np.nan], "bs_iv_mid": [0.2, 0.25], "bs_err_hs": [0.3, np.nan],
                           "c_loo_status": ["LOO_INSIDE", "LOO_EDGE"], "c_forward_check": ["OK", "OK"],
                           "d_overall": ["PASS", "WARN"], "d_failed_checks": [np.nan, np.nan],
                           "d_warned_checks": [np.nan, "parity"], "bid": [1.0, 2.0], "ask": [1.2, 2.2],
                           "strike": [100.0, 105.0], "spot": [102.0, 102.0]})
        return A_, B_, C_, D_, E_
    def r15(A_, B_, C_, D_, E_):
        return table_vs_upstream(E_, {"A": A_.set_index("contractSymbol"), "B": B_.set_index("id"),
                                      "C": C_.set_index("contractSymbol"), "D": D_.set_index("contractSymbol")})
    # R18 (v1.2): both pricers must apply the Gate-1 rules the user approved
    vl_ = {"gate1": {"rules": {"min_days": 1.0, "otm_only": True}}}
    ok_ = {"gate1_rules_applied": {"min_days": 1.0, "otm_only": True}}
    A18 = pd.DataFrame({"days_to_expiry": [1.7, 5.0], "strike_num": [101.0, 99.0], "spot_num": [100.0, 100.0],
                        "option_type": ["call", "put"]})
    t("R18 both pricers on approved rules: no problems", not gate1_rule_use(vl_, ok_, ok_, A18))
    old_ = {"gate1_rules_applied": {"min_days": 2.0, "otm_only": True}}
    t("R18 pricer on the old 2-day rule: FAIL", any("B applied" in x for x in gate1_rule_use(vl_, old_, ok_, A18)))
    t("R18 pricer without a rules record: FAIL", any("C report" in x for x in gate1_rule_use(vl_, ok_, {}, A18)))
    t("R18 approved row under min days: FAIL",
      any("under 1 days" in x for x in gate1_rule_use(vl_, ok_, ok_, A18.assign(days_to_expiry=[0.5, 5.0]))))
    t("R18 ITM row under OTM-only rule: FAIL",
      any("in the money" in x for x in gate1_rule_use(vl_, ok_, ok_, A18.assign(strike_num=[99.0, 99.0]))))
    A_, B_, C_, D_, E_ = mini()
    t("R15/R16 clean mini run: no problems", not r15(A_, B_, C_, D_, E_) and not required_outputs(E_, B_, C_, D_))
    A_, B_, C_, D_, E_ = mini(); E_["crr_model_price"] = -E_["crr_model_price"]; E_["bs_model_price"] *= -1
    t("REGRESSION: negative model prices in the decision table -> R15 and R16 FAIL",
      bool(r15(A_, B_, C_, D_, E_)) and bool(required_outputs(E_, B_, C_, D_)))
    A_, B_, C_, D_, E_ = mini(); E_.loc[0, "crr_model_price"] = 9.99
    t("REGRESSION: a table price that differs from B -> R15 FAIL", bool(r15(A_, B_, C_, D_, E_)))
    A_, B_, C_, D_, E_ = mini(); E_.loc[0, "d_overall"] = "PASS"; D_.loc[0, "overall_result"] = "FAIL"
    t("REGRESSION: a D verdict changed in the table -> R15 FAIL", bool(r15(A_, B_, C_, D_, E_)))
    A_, B_, C_, D_, E_ = mini(); B_.loc[0, "model_price"] = np.nan; E_.loc[0, "crr_model_price"] = np.nan
    t("REGRESSION: PRICED row with its CRR price missing (B and table) -> R16 FAIL",
      bool(required_outputs(E_, B_, C_, D_)))
    A_, B_, C_, D_, E_ = mini(); C_.loc[0, "model_price_per_share"] = np.nan; E_.loc[0, "bs_model_price"] = np.nan
    t("REGRESSION: tested BS row with its price missing -> R16 FAIL", bool(required_outputs(E_, B_, C_, D_)))
    A_, B_, C_, D_, E_ = mini(); B_.loc[0, "iv_mid"] = 0.0; E_.loc[0, "crr_iv_mid"] = 0.0
    t("REGRESSION: zero implied vol on a PRICED row -> R16 FAIL", bool(required_outputs(E_, B_, C_, D_)))
    A_, B_, C_, D_, E_ = mini(); B_["half_spread"] = [0.0, 0.05]
    B_.loc[0, "error_half_spreads"] = float("inf"); E_.loc[0, "crr_err_hs"] = float("inf")
    t("zero-width quote (bid = ask): infinite half-spread error accepted",
      not r15(A_, B_, C_, D_, E_) and not required_outputs(E_, B_, C_, D_))
    A_, B_, C_, D_, E_ = mini(); B_["half_spread"] = [0.1, 0.05]; B_.loc[0, "error_half_spreads"] = float("inf")
    t("REGRESSION: infinite error with a non-zero spread -> R16 FAIL", bool(required_outputs(E_, B_, C_, D_)))
    A_, B_, C_, D_, E_ = mini(); B_ = B_.iloc[:1]
    t("REGRESSION: a priced row missing from B -> R15 FAIL", bool(r15(A_, B_, C_, D_, E_)))
    # ---- v1.1 parity rule (own implementation)
    t("largest overlap: common range found", largest_overlap([(1, 3), (2, 4), (2.5, 5)])[:3] == (2.5, 3, 3))
    t("largest overlap: two equal separate groups -> None", largest_overlap([(1, 2), (3, 4)]) is None)
    oth = [(99.0, 101.0, 1.0), (99.5, 101.5, 2.0), (99.8, 100.6, 3.0)]
    t("parity: mid off but bid/ask band meets the others -> not FAIL",
      parity_verdict((100.4, 102.0), 100.5, oth) == "PASS")
    t("parity: band disjoint from the others -> FAIL", parity_verdict((103.0, 104.0), 100.0, oth) == "FAIL")
    t("parity: Gate-1 spot outside the band, others agree -> WARN (input diagnostic)",
      parity_verdict((100.2, 100.5), 100.0, oth, tol_in=0.01) == "WARN")
    rngA = pair_range(5.0, 5.2, 6.0, 6.2, 100.0, 0.5, 0.05, 0.0, american=True)
    rngE = pair_range(5.0, 5.2, 6.0, 6.2, 100.0, 0.5, 0.05, 0.0, american=False)
    t("American parity range contains the European one (early exercise allowed)",
      rngA[0] <= rngE[0] + 1e-12 and rngA[1] >= rngE[1] - 1e-12)
    n_ok = sum(x for _, x in ok)
    print(f"\n{n_ok}/{len(ok)} tests passed")
    return 0 if n_ok == len(ok) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, help="top-level run folder (reads raw/ and output/1..4, writes output/5_review)")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--per-category", type=int, default=2)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--selftest", action="store_true")
    a, _ = ap.parse_known_args()
    if a.selftest:
        sys.exit(selftest())
    if a.run is None:
        ap.error("--run is required (or --selftest)")
    sys.exit(review(a.run, a.out or a.run / "output" / "5_review", a.per_category, a.seed))
