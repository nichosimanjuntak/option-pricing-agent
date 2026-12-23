#!/usr/bin/env python3
"""
pricing_2.py - Agent C: Black-Scholes-Merton pricer (Lecture 15). Runs in parallel with Agent B (CRR).

INPUT   Agent A's run folder (or approved_rows.csv inside it):
          approved_rows.csv     rows proposed at Gate 1 (spot, strike, T, r, q, bid/ask/mid, style ...)
          validation_log.json   gate1.human_confirmation
        Approved rows only. Held-back rows are not read here; Agent E carries them to the decision table.

GATE    Pricing starts only after Gate 1. The script refuses to run unless the log says
        gate1.human_confirmation == "approved" OR the agent passes --gate1-approved after the human
        approves in conversation. Which one was used is recorded in BS_report.json.

MODEL   European exercise, continuous r and q, T in years to the fixing time (from Agent A):
          call = S e^{-qT} N(d1) - K e^{-rT} N(d2),   put = K e^{-rT} N(-d2) - S e^{-qT} N(-d1)
          d1 = [ln(S/K) + (r - q + sigma^2/2) T] / (sigma sqrt T),   d2 = d1 - sigma sqrt T
        exercise_style_model is always "european" and is written next to the contract's own style.
        For American contracts (e.g. SPY) the BS value is a lower bound; approved rows are out-of-the-money, where the
        early-exercise premium is small, but it is not zero.

THREE RESULTS, deliberately kept apart:
  1) CALIBRATION   iv_bid / iv_mid / iv_ask by bisection -> IV interval; Greeks at iv_mid.
                   Pricing a contract at its own iv_mid returns its mid by construction: not evidence.
  2) FORWARD CHECK per expiry: the highest OTM put and lowest OTM call must have about the same IV
                   (put-call parity). A jump (FORWARD_MISMATCH) means spot / dividend do not match the
                   quotes, e.g. spot fetched at another moment. Reported only; inputs are never changed.
  3) OUT-OF-SAMPLE (leave-one-out across strikes)
                   For each contract, take the iv_mid of the nearest strike below and above it in the same
                   ticker / expiry / series (its own strike excluded), interpolate linearly in log-moneyness
                   ln(K/F), and price the contract at that volatility. Its own quote is never used, so
                   "model price inside bid/ask" is real evidence. Tolerance: the IV half-widths of the
                   contract and its neighbours (their mids are uncertain by their spreads).
                   Local smile outliers (> 1 vol point beyond tolerance away from both neighbours) are
                   removed from the neighbour pool so one bad quote does not fail its neighbours too.
                   No extrapolation: edge of the strike grid -> LOO_EDGE, not a guess.

OUTPUT  (default: written next to approved_rows.csv)
  BS_prices.csv      one row per approved contract (none dropped): inputs, IV interval, Greeks,
                     out-of-sample price and verdict, caveats
  BS_summary.md      counts and tables for Agent E / Gate 2
  BS_report.json     config, gate evidence, input hash, counts
        <run>/output/1_intake/ input -> <run>/output/2_pricing/ (next to CRR_prices.csv); else --out

Usage
  python pricing_2.py --run runs/SPY_SPX_20261126T005500Z --gate1-approved      # top-level run folder
  python pricing_2.py --run runs/SPY_SPX_20261126T005500Z/output/1_intake/approved_rows.csv --out some/folder
  python pricing_2.py --selftest
Exit code: 0 done, 1 structural failure, 2 Gate 1 not approved.
"""
import argparse, hashlib, json, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from scipy.special import ndtr as N
except Exception:   # scipy missing OR built for another numpy (ValueError: dtype size changed)
    import math
    _erfc = np.frompyfunc(math.erfc, 1, 1)

    def N(x):
        """Standard normal CDF via the standard library; erfc keeps deep-OTM tails accurate."""
        return np.asarray(0.5 * _erfc(-np.asarray(x, float) / math.sqrt(2.0)), dtype=float)

CONFIG = {
    "iv_lo": 1e-4, "iv_hi": 5.0,        # bisection bracket (Agent A's iv_max is 5.0)
    "iv_iters": 100,                    # halvings; bracket width 5 / 2^100
    "iv_price_tol": 1e-8,               # quote must exceed the sigma->0 value by this to have an IV
    "loo_max_gap_rel": 0.02,            # (K_above - K_below) / S above this -> LOO_SPARSE (not evidence)
    "vendor_iv_gap_note": 0.05,         # |iv_mid - Yahoo IV| above this -> NOTE only
    "atm_iv_gap_flag": 0.02,            # |ATM put IV - ATM call IV| above this -> FORWARD_MISMATCH
    "atm_max_gap_rel": 0.01,            # ATM put/call strikes further apart than this -> NOT_TESTABLE
    "loo_outlier_passes": 5,
    "loo_outlier_min_excess": 0.01,     # IV gap must exceed tolerance by 1 vol point to count as an outlier            # rounds of removing local smile outliers from the neighbour pool
}
REQ = ["contractSymbol", "ticker", "expiry", "option_type", "series", "exercise_style", "multiplier",
       "strike_num", "spot_num", "T_years", "risk_free_rate", "dividend_yield",
       "bid_num", "ask_num", "mid", "status", "approved_vol", "days_to_expiry", "otm"]
PRICEABLE = {"INFER_IV", "READY"}

IV_HELP = {
    "IV_SOLVED": "IV found at bid, mid and ask (IV interval).",
    "IV_PARTIAL": "IV found at mid; bid or ask is outside the European price range.",
    "NO_IV": "Mid is outside the European price range for any volatility; no IV forced.",
    "INPUT_ERROR": "A numeric input (S, K, T, r, q, quote) is missing or invalid.",
}
LOO_HELP = {
    "LOO_INSIDE": "Price from neighbouring strikes' volatility lies inside this contract's bid/ask.",
    "LOO_WITHIN_QUOTE_NOISE": "Outside this contract's bid/ask, but the IV gap is within the combined "
                              "IV half-widths of this quote and its neighbours: consistent given spreads.",
    "LOO_OUTSIDE": "Price from neighbouring strikes' volatility is outside bid/ask by more than quote noise: "
                   "smile kink, stale/odd quote, or model limit. Agent D/E should look.",
    "LOO_BOUNDARY": "Neighbours are a put and a call in an expiry whose ATM put/call IVs disagree "
                    "(FORWARD_MISMATCH); interpolating across that jump is not evidence.",
    "LOO_SPARSE": "Neighbouring strikes too far apart for a fair interpolation; not used as evidence.",
    "LOO_EDGE": "No usable neighbour on one side (edge of strike grid); not extrapolated.",
    "LOO_NA": "No own IV, so no out-of-sample test.",
}


# ------------------------------------------------------------------ model
def _d1d2(S, K, T, r, q, sig):
    sq = sig * np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sig ** 2) * T) / sq
    return d1, d1 - sq


def bs_price(S, K, T, r, q, sig, is_call):
    d1, d2 = _d1d2(S, K, T, r, q, sig)
    dfq, dfr = np.exp(-q * T), np.exp(-r * T)
    return np.where(is_call, S * dfq * N(d1) - K * dfr * N(d2), K * dfr * N(-d2) - S * dfq * N(-d1))


def bs_greeks(S, K, T, r, q, sig, is_call):
    """delta, gamma per share; vega per 1.00 vol; theta per year; rho per 1.00 rate."""
    d1, d2 = _d1d2(S, K, T, r, q, sig)
    dfq, dfr = np.exp(-q * T), np.exp(-r * T)
    pdf = np.exp(-0.5 * d1 ** 2) / np.sqrt(2 * np.pi)
    sq = sig * np.sqrt(T)
    decay = -S * dfq * pdf * sig / (2 * np.sqrt(T))
    return dict(
        delta=np.where(is_call, dfq * N(d1), dfq * (N(d1) - 1)),
        gamma=dfq * pdf / (S * sq),
        vega=S * dfq * pdf * np.sqrt(T),
        theta=np.where(is_call, decay - r * K * dfr * N(d2) + q * S * dfq * N(d1),
                       decay + r * K * dfr * N(-d2) - q * S * dfq * N(-d1)),
        rho=np.where(is_call, K * T * dfr * N(d2), -K * T * dfr * N(-d2)))


def implied_vol(price, S, K, T, r, q, is_call, cfg=CONFIG):
    """Vectorised bisection (Lecture 15: one-variable root finding). The BS price rises with sigma,
    so a root exists iff price(lo) < target < price(hi); elsewhere nan, never a forced value."""
    price = np.asarray(price, float)
    lo = np.full(price.shape, cfg["iv_lo"])
    hi = np.full(price.shape, cfg["iv_hi"])
    ok = np.isfinite(price) & (price > bs_price(S, K, T, r, q, lo, is_call) + cfg["iv_price_tol"]) \
        & (price < bs_price(S, K, T, r, q, hi, is_call))
    for _ in range(cfg["iv_iters"]):
        m = 0.5 * (lo + hi)
        above = bs_price(S, K, T, r, q, m, is_call) > price
        hi, lo = np.where(above, m, hi), np.where(above, lo, m)
    return np.where(ok, 0.5 * (lo + hi), np.nan)


# ------------------------------------------------------------------ leave-one-out across strikes
GROUP = ["ticker", "expiry", "series"]


def atm_gap(df, iv, cfg=CONFIG):
    """Forward-consistency diagnostic per ticker/expiry/series, from approved (OTM) rows only.
    In a European world a call and a put at the same strike have the same IV (put-call parity), so the
    highest-strike OTM put and the lowest-strike OTM call should meet at the money. A jump there means
    spot, rate or dividend do not match the quotes (e.g. spot taken at a different moment, or a discrete
    dividend). Reported, never corrected."""
    rows = []
    K, S = df["strike_num"].to_numpy(float), df["spot_num"].to_numpy(float)
    typ = df["option_type"].astype(str).str.lower().to_numpy()
    for key, idx in df.groupby(GROUP, dropna=False).indices.items():
        idx = np.asarray(idx)
        idx = idx[np.isfinite(iv[idx])]
        p, c = idx[typ[idx] == "put"], idx[typ[idx] == "call"]
        rec = dict(zip(GROUP, key), atm_put_strike=np.nan, atm_call_strike=np.nan,
                   atm_put_iv=np.nan, atm_call_iv=np.nan, atm_iv_gap=np.nan, forward_check="NOT_TESTABLE")
        if len(p) and len(c):
            ip, ic = p[np.argmax(K[p])], c[np.argmin(K[c])]
            rec.update(atm_put_strike=K[ip], atm_call_strike=K[ic], atm_put_iv=iv[ip], atm_call_iv=iv[ic],
                       atm_iv_gap=iv[ip] - iv[ic])
            if (K[ic] - K[ip]) / S[ip] <= cfg["atm_max_gap_rel"]:
                rec["forward_check"] = "FORWARD_MISMATCH" if abs(iv[ip] - iv[ic]) > cfg["atm_iv_gap_flag"] else "OK"
        rows.append(rec)
    return pd.DataFrame(rows)


def loo_vol(df, iv, x, hw, cfg=CONFIG, pool=None):
    """For each row: neighbour below/above in strike within ticker/expiry/series, own strike excluded,
    both with a finite iv. Linear interpolation in x = ln(K/F) of the neighbours' iv_mid and of their IV
    half-widths (their own quote uncertainty). pool: rows allowed to serve as neighbours.
    Returns vol, half-width, K_below, K_above, mixed, idx_below, idx_above, status."""
    n = len(df)
    vol, nhw, kb, ka = (np.full(n, np.nan) for _ in range(4))
    mixed = np.zeros(n, bool)
    ib, ia = np.full(n, -1), np.full(n, -1)
    pool = np.ones(n, bool) if pool is None else pool
    status = np.full(n, "LOO_NA", dtype=object)
    K, S = df["strike_num"].to_numpy(float), df["spot_num"].to_numpy(float)
    typ = df["option_type"].astype(str).str.lower().to_numpy()
    for _, idx in df.groupby(GROUP, dropna=False).indices.items():
        idx = np.asarray(idx)
        good = idx[np.isfinite(iv[idx]) & pool[idx]]
        if not len(good):
            continue
        good = good[np.argsort(K[good], kind="stable")]
        gk = K[good]
        for i in idx:
            if not np.isfinite(iv[i]):
                continue
            below = good[gk < K[i]]
            above = good[gk > K[i]]
            if not len(below) or not len(above):
                status[i] = "LOO_EDGE"
                continue
            b, a = below[-1], above[0]
            ib[i], ia[i] = b, a
            kb[i], ka[i] = K[b], K[a]
            w = (x[i] - x[b]) / (x[a] - x[b])
            vol[i] = iv[b] + w * (iv[a] - iv[b])
            hb, ha = (hw[b] if np.isfinite(hw[b]) else 0.0), (hw[a] if np.isfinite(hw[a]) else 0.0)
            nhw[i] = hb + w * (ha - hb)
            mixed[i] = typ[a] != typ[b]
            status[i] = "LOO_SPARSE" if (K[a] - K[b]) / S[i] > cfg["loo_max_gap_rel"] else "OK"
    return vol, nhw, kb, ka, mixed, ib, ia, status


def robust_loo(df, iv, x, hw, cfg=CONFIG):
    """Leave-one-out with outlier screening. A single bad quote would also make its two neighbours fail,
    because it is used to predict them. So: find rows whose IV gap beyond tolerance is a local maximum
    (larger than both neighbours'), stop using them as neighbours, recompute; repeat up to
    cfg['loo_outlier_passes'] times. Outliers are still tested themselves, against clean neighbours."""
    n = len(df)
    pool = np.ones(n, bool)
    for _ in range(cfg["loo_outlier_passes"]):
        vol, nhw, kb, ka, mixed, ib, ia, st = loo_vol(df, iv, x, hw, cfg, pool)
        excess = np.abs(iv - vol) - (np.nan_to_num(hw) + np.nan_to_num(nhw))
        ex = np.where(np.isfinite(excess), excess, -np.inf)
        nb = lambda j: np.where(j >= 0, ex[np.clip(j, 0, n - 1)], -np.inf)
        new = (st == "OK") & (ex > cfg["loo_outlier_min_excess"]) & (ex >= nb(ib)) & (ex >= nb(ia)) & pool
        if not new.any():
            break
        pool &= ~new
    vol, nhw, kb, ka, mixed, ib, ia, st = loo_vol(df, iv, x, hw, cfg, pool)
    return vol, nhw, kb, ka, mixed, st, ~pool


# ------------------------------------------------------------------ pricing
def price_frame(df, cfg=CONFIG):
    d = df.reset_index(drop=True)
    num = lambda c: pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    S, K, T = num("spot_num"), num("strike_num"), num("T_years")
    r, q, appr = num("risk_free_rate"), num("dividend_yield"), num("approved_vol")
    bid, ask, mid, mult = num("bid_num"), num("ask_num"), num("mid"), num("multiplier")
    is_call = (d["option_type"].astype(str).str.lower() == "call").to_numpy()
    style = d["exercise_style"].astype(str).str.lower().to_numpy()
    american = style == "american"

    ok = np.isfinite(S + K + T + r + q + bid + ask + mid) & (S > 0) & (K > 0) & (T > 0) & (ask >= bid) & (bid >= 0)
    Sw, Kw, Tw = np.where(ok, S, 1.0), np.where(ok, K, 1.0), np.where(ok, T, 1.0)
    rw, qw = np.where(ok, r, 0.0), np.where(ok, q, 0.0)
    fwd = Sw * np.exp((rw - qw) * Tw)
    x = np.log(Kw / fwd)

    with np.errstate(all="ignore"):
        ivb = implied_vol(np.where(ok, bid, np.nan), Sw, Kw, Tw, rw, qw, is_call, cfg)
        ivm = implied_vol(np.where(ok, mid, np.nan), Sw, Kw, Tw, rw, qw, is_call, cfg)
        iva = implied_vol(np.where(ok, ask, np.nan), Sw, Kw, Tw, rw, qw, is_call, cfg)
        floor = np.where(ok, bs_price(Sw, Kw, Tw, rw, qw, np.full(len(d), cfg["iv_lo"]), is_call), np.nan)

        has = ok & np.isfinite(ivm)
        g = {k: np.where(has, v, np.nan)
             for k, v in bs_greeks(Sw, Kw, Tw, rw, qw, np.where(has, ivm, 0.2), is_call).items()}

        own_hw = (iva - ivb) / 2
        lv, nhw, kb, ka, mixed, lst, outlier = robust_loo(d, np.where(ok, ivm, np.nan), x, own_hw, cfg)
        lhas = np.isfinite(lv) & (lv > 0)
        lp = np.where(lhas, bs_price(Sw, Kw, Tw, rw, qw, np.where(lhas, lv, 0.2), is_call), np.nan)
        half = (ask - bid) / 2
        err = lp - mid
        inside = lhas & (lp >= bid) & (lp <= ask)

        # optional Gate-1 approved volatility (READY rows): priced at that vol, compared with the quote
        ready = ok & (d["status"].astype(str).to_numpy() == "READY") & np.isfinite(appr)
        ap = np.where(ready, bs_price(Sw, Kw, Tw, rw, qw, np.where(ready, appr, 0.2), is_call), np.nan)

    iv_status = np.where(~ok, "INPUT_ERROR", np.where(~np.isfinite(ivm), "NO_IV",
                np.where(np.isfinite(ivb) & np.isfinite(iva), "IV_SOLVED", "IV_PARTIAL")))
    fwd_tab = atm_gap(d, np.where(ok, ivm, np.nan), cfg)
    fchk = d[GROUP].merge(fwd_tab[GROUP + ["forward_check", "atm_iv_gap"]], on=GROUP, how="left")
    mismatch = (fchk["forward_check"] == "FORWARD_MISMATCH").to_numpy()
    tol = np.nan_to_num(own_hw) + np.nan_to_num(nhw)
    within = np.abs(ivm - lv) <= tol
    loo_status = np.where(lst != "OK", lst,
                 np.where(mixed & mismatch, "LOO_BOUNDARY",
                 np.where(inside, "LOO_INSIDE",
                 np.where(within, "LOO_WITHIN_QUOTE_NOISE", "LOO_OUTSIDE"))))

    vendor = pd.to_numeric(d.get("vendor_iv_reference"), errors="coerce").to_numpy(float) \
        if "vendor_iv_reference" in d else np.full(len(d), np.nan)
    caveats = []
    for i in range(len(d)):
        c = []
        if american[i]:
            c.append("american contract priced as european: BS is a lower bound (small for OTM)")
        if iv_status[i] == "IV_PARTIAL":
            c.append(f"bid {bid[i]:.4f} at/below European sigma->0 value {floor[i]:.4f}"
                     if not np.isfinite(ivb[i]) else "ask above European max")
        if iv_status[i] == "NO_IV":
            c.append(f"mid {mid[i]:.4f} vs European sigma->0 value {floor[i]:.4f}")
        if outlier[i]:
            c.append("smile outlier: IV breaks from both neighbours; not used as a neighbour for others "
                     "(check quote; Agent D strike monotonicity/convexity)")
        if mismatch[i]:
            c.append(f"expiry FORWARD_MISMATCH: ATM put/call IV gap {fchk['atm_iv_gap'].iloc[i]:+.3f}; "
                     "spot/dividend inconsistent with quotes, IVs biased (puts up, calls down if spot too high)")
        if np.isfinite(vendor[i]) and np.isfinite(ivm[i]) and abs(ivm[i] - vendor[i]) > cfg["vendor_iv_gap_note"]:
            c.append(f"NOTE iv_mid {ivm[i]:.3f} vs Yahoo IV {vendor[i]:.3f} (vendor convention differs)")
        caveats.append("; ".join(c))

    out = pd.DataFrame({
        "method": "Black-Scholes-Merton",
        "exercise_style_contract": style,
        "exercise_style_model": "european",
        "iv_status": iv_status,
        # calibration (reproduces own quote by construction)
        "iv_bid": ivb, "iv_mid": ivm, "iv_ask": iva, "iv_interval_width": iva - ivb,
        "calib_price_per_share": np.where(has, mid, np.nan),
        "european_floor_per_share": floor,
        "delta": g["delta"], "gamma": g["gamma"], "vega_per_1pct": g["vega"] / 100,
        "theta_per_day": g["theta"] / 365, "rho_per_1pct": g["rho"] / 100,
        # out-of-sample (own quote never used)
        "forward_check": fchk["forward_check"].to_numpy(),
        "expiry_atm_iv_gap": fchk["atm_iv_gap"].to_numpy(),
        "loo_status": loo_status,
        "loo_inside_own_bidask": np.where(lhas, inside, None),
        "loo_vol_tolerance": np.where(lhas, tol, np.nan),
        "smile_outlier": outlier,
        "loo_k_below": kb, "loo_k_above": ka, "loo_vol": lv,
        "model_price_per_share": lp,
        "model_price_per_contract": lp * mult,
        "model_minus_mid": err,
        "model_err_in_half_spreads": np.where(half > 0, err / half, np.nan),
        "vol_err_iv_mid_minus_loo": ivm - lv,
        # Gate-1 approved volatility route (only if supplied)
        "approved_vol_price_per_share": ap,
        "approved_vol_inside_bidask": np.where(ready, (ap >= bid) & (ap <= ask), None),
        "iv_next_action": [IV_HELP[s] for s in iv_status],
        "loo_next_action": [LOO_HELP[s] for s in loo_status],
        "bs_caveat": caveats,
    })
    return pd.concat([d, out], axis=1), fwd_tab


# ------------------------------------------------------------------ run
def find_input(path: Path):
    """Accept approved_rows.csv itself, its run folder, or any parent (e.g. outputs/ or outputs/intake/):
    then the newest INPUT_run* folder found anywhere below it is used."""
    if path.is_file():
        return path, None
    if not path.is_dir():
        return None, f"folder not found: {path.resolve()}"
    if (path / "output" / "1_intake" / "approved_rows.csv").exists():      # top-level run folder from fetch_data.py
        return path / "output" / "1_intake" / "approved_rows.csv", None
    if (path / "approved_rows.csv").exists():
        return path / "approved_rows.csv", None
    found = [f for f in path.rglob("approved_rows.csv") if f.parent.name.startswith("INPUT_run")] \
        or list(path.rglob("approved_rows.csv"))
    if found:
        return sorted(found, key=lambda f: f.parent.name)[-1], None
    return None, f"no approved_rows.csv at or under {path.resolve()}"


NO_ROWS = "NO ROWS TO PRICE: approved_rows.csv is empty - no contract passed the Gate-1 filters. Show the human the 'No contract qualifies' section of validation_report.md and ask which filter to change; Agent A then re-runs validate_inputs.py."


def gate1_rules(log: dict) -> dict:
    """The row rules the user approved at Gate 1, as recorded by Agent A in validation_log.json
    (gate1.rules). Falls back to the default only for old logs without that record."""
    rules = (log.get("gate1") or {}).get("rules") or {}
    if "min_days" in rules:
        return {"min_days": float(rules["min_days"]), "otm_only": bool(rules.get("otm_only", True)),
                "source": "validation_log.json gate1.rules (approved at Gate 1)"}
    return {"min_days": float((log.get("config") or {}).get("gate1_min_days", 2.0)), "otm_only": True,
            "source": "default (validation_log.json has no gate1.rules)"}


def rule_mismatch(df: pd.DataFrame, rules: dict) -> str:
    """Empty string if every approved row satisfies the approved Gate-1 rules, else a short reason.
    A mismatch means approved_rows.csv was not regenerated after a rule change: price nothing."""
    days = pd.to_numeric(df["days_to_expiry"], errors="coerce")
    otm = df["otm"].astype(str).str.lower().isin(["true", "1"])
    bad = []
    n_days = int((~(days >= rules["min_days"])).sum())
    if n_days:
        bad.append(f"{n_days} rows under {rules['min_days']:g} days to expiry")
    if rules["otm_only"] and int((~otm).sum()):
        bad.append(f"{int((~otm).sum())} in-the-money rows although the rules say out-of-the-money only")
    return "; ".join(bad)


def default_out(csv: Path) -> Path:
    """<run>/output/1_intake/approved_rows.csv -> <run>/output/2_pricing/ (next to Agent B's CRR files).
    Old layout outputs/intake/<run> -> outputs/pricing/<run>. Any other layout: the folder of approved_rows.csv."""
    run_dir = csv.parent
    if run_dir.name == "1_intake" and run_dir.parent.name == "output":
        return run_dir.parent / "2_pricing"
    if run_dir.parent.name == "intake":
        return run_dir.parent.parent / "pricing" / run_dir.name
    return run_dir


def gate1_evidence(run_dir: Path, cli_flag: bool):
    log = run_dir / "validation_log.json"
    state = None
    if log.exists():
        try:
            state = (json.loads(log.read_text()).get("gate1") or {}).get("human_confirmation")
        except json.JSONDecodeError:
            state = "unreadable"
    if str(state).lower() == "approved":
        return True, "validation_log.json gate1.human_confirmation=approved"
    if cli_flag:
        return True, f"--gate1-approved passed by agent after human approval (log says {state!r})"
    return False, f"validation_log.json gate1.human_confirmation={state!r} and --gate1-approved not passed"


def run(inp: Path, out: Path = None, gate1_approved=False, cfg=CONFIG):
    csv, err = find_input(inp)
    if err:
        print("STRUCTURAL FAILURE:", err)
        return 1
    ok, gate_note = gate1_evidence(csv.parent, gate1_approved)
    if not ok:
        print("GATE 1 NOT APPROVED - nothing priced.", gate_note)
        print("Ask the human to approve validation_report.md, then rerun with --gate1-approved.")
        return 2
    df = pd.read_csv(csv)
    problems = [f"missing columns {[c for c in REQ if c not in df.columns]}"] if any(c not in df.columns for c in REQ) else []
    if not problems:
        if df["contractSymbol"].duplicated().any():
            problems.append(f"duplicate contractSymbol: {df.loc[df.contractSymbol.duplicated(), 'contractSymbol'].head(3).tolist()}")
        bad = sorted(set(df["status"].astype(str)) - PRICEABLE)
        if bad:
            problems.append(f"approved_rows.csv contains non-priceable status {bad}; Agent A must hold these back")
    if problems:
        print("STRUCTURAL FAILURE:", "; ".join(problems))
        return 1
    if len(df) == 0:
        print(NO_ROWS)
        return 1
    log_p = csv.parent / "validation_log.json"
    rules = gate1_rules(json.loads(log_p.read_text()) if log_p.exists() else {})
    mism = rule_mismatch(df, rules)
    if mism:
        print("STRUCTURAL FAILURE: approved_rows.csv does not match the approved Gate-1 rules "
              f"({mism}); Agent A must re-run validate_inputs.py with the approved rules")
        return 1

    out = out or default_out(csv)
    out.mkdir(parents=True, exist_ok=True)
    res, fwd_tab = price_frame(df, cfg)
    assert len(res) == len(df), "row count changed"          # nothing dropped
    res.to_csv(out / "BS_prices.csv", index=False)

    sha = hashlib.sha256(csv.read_bytes()).hexdigest()
    by = lambda col: res.groupby(["ticker", col]).size().unstack(fill_value=0)
    tested = res[res["loo_status"].isin(["LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE", "LOO_OUTSIDE"])]
    _rd = csv.resolve().parent
    _label = _rd.parent.parent.name if (_rd.name == "1_intake" and _rd.parent.name == "output") else _rd.name
    L = [f"# Agent C - Black-Scholes pricing of {_label} (pricing_2.py)\n",
         f"- Input: `{csv.name}` sha256 `{sha[:16]}...`, {len(df)} approved rows (all kept)",
         f"- Gate 1: {gate_note}",
         "- Model: Black-Scholes-Merton, European exercise, continuous r and q from Agent A "
         f"(r={res['risk_free_rate'].median():.4%}, q={res['dividend_yield'].median():.4%}).\n",
         "## 1. Calibration: implied volatility from each quote", "```", by("iv_status").to_string(), "```"]
    iv = res[np.isfinite(res["iv_mid"])].assign(
        side=lambda z: np.where(z["option_type"] == "call", "call (K>=S)", "put (K<=S)"))
    if len(iv):
        s = iv.groupby(["ticker", "expiry", "side"]).agg(
            n=("iv_mid", "size"), iv_min=("iv_mid", "min"), iv_median=("iv_mid", "median"),
            iv_max=("iv_mid", "max"), median_iv_width=("iv_interval_width", "median"))
        L += ["Calibration reproduces each quote by construction; it describes the smile, it is not evidence.",
              "```", s.round(4).to_string(), "```"]
    L += ["", "## 2. Forward consistency (ATM put IV vs ATM call IV, per expiry)",
          "Put-call parity implies equal call and put IVs at the same strike. A jump at the money means spot, "
          "rate or dividend do not match the quotes. Reported only: inputs are never changed here.",
          "```", fwd_tab.groupby(["ticker", "forward_check"]).size().unstack(fill_value=0).to_string(), "```"]
    bad = fwd_tab[fwd_tab["forward_check"] == "FORWARD_MISMATCH"]
    if len(bad):
        L += ["```", bad[GROUP + ["atm_put_strike", "atm_call_strike", "atm_put_iv", "atm_call_iv",
                                 "atm_iv_gap"]].round(4).to_string(index=False), "```",
              f"**Finding:** {len(bad)} expiries ({', '.join(sorted(bad['ticker'].unique()))}) fail. Their IVs and "
              "Greeks are biased; send back to Agent A / Gate 1 (spot timing or discrete dividend)."]
    L += ["", "## 3. Out-of-sample: price from neighbouring strikes' volatility (own quote unused)",
          "```", by("loo_status").to_string(), "```"]
    if len(tested):
        t = tested.groupby("ticker").agg(
            tested=("loo_status", "size"),
            inside_bidask=("loo_status", lambda z: (z == "LOO_INSIDE").mean()),
            consistent_incl_noise=("loo_status", lambda z: z.isin(["LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE"]).mean()),
            median_abs_err_half_spreads=("model_err_in_half_spreads", lambda z: z.abs().median()),
            median_abs_vol_err=("vol_err_iv_mid_minus_loo", lambda z: z.abs().median()))
        L += ["```", t.round(4).to_string(), "```",
              "inside_bidask: model price inside this contract's own bid/ask (strict). "
              "consistent_incl_noise: also counts IV gaps within the combined IV half-widths of the contract "
              "and its two neighbours, since the neighbours' mids are themselves uncertain by their spreads."]
        n_out = int(res["smile_outlier"].sum())
        L += ["", f"Smile outliers (IV > 1 vol point beyond tolerance away from both neighbours; removed from the neighbour pool so they do "
              f"not fail their neighbours too): {n_out} rows, by ticker "
              f"{res.groupby('ticker')['smile_outlier'].sum().astype(int).to_dict()}."]
        tested = tested[tested["loo_status"] == "LOO_OUTSIDE"]
        worst = tested.reindex(tested["model_err_in_half_spreads"].abs().sort_values(ascending=False).index).head(10)
        L += ["", "Largest out-of-sample misses (for Agent D / E):", "```",
              worst[["contractSymbol", "strike_num", "bid_num", "ask_num", "model_price_per_share",
                     "model_err_in_half_spreads", "iv_mid", "loo_vol", "loo_vol_tolerance"]].round(4).to_string(index=False), "```"]
    n_am = int((res["exercise_style_contract"] == "american").sum())
    L += ["", "## Limitations",
          f"- {n_am} rows are American priced as European: BS is a lower bound. Approved rows are OTM, "
          "where the early-exercise premium is small; compare with Agent B's CRR price.",
          "- Constant volatility per contract; flat 3M T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); "
          "discrete dividend dates ignored.",
          "- Out-of-sample test is local (nearest strikes only) and uses one untimestamped Yahoo snapshot; "
          "a pass means the quote fits its neighbours, not that it is a fair or tradable price.",
          "- LOO_EDGE / LOO_SPARSE / LOO_BOUNDARY rows are untested, not failed.",
          "- Yahoo quotes across strikes are not synchronised; part of LOO_OUTSIDE can be quote timing noise.",
          "", "## Status meanings"] + [f"- **{k}**: {v}" for k, v in {**IV_HELP, **LOO_HELP}.items()]
    (out / "BS_summary.md").write_text("\n".join(L) + "\n")

    report = {"generated_utc": datetime.now(timezone.utc).isoformat(), "generated_by": "pricing_2.py",
              "agent": "C", "method": "Black-Scholes-Merton (european)", "input_csv": str(csv),
              "input_sha256": sha, "gate1": gate_note, "gate1_rules_applied": rules, "config": cfg, "n_rows_in": len(df),
              "n_rows_out": len(res), "iv_status_counts": res["iv_status"].value_counts().to_dict(),
              "loo_status_counts": res["loo_status"].value_counts().to_dict(),
              "forward_check": fwd_tab.to_dict("records")}
    (out / "BS_report.json").write_text(json.dumps(report, indent=2, default=str))
    print(f"Priced {len(res)} approved rows from {csv} -> {out}")
    print(by("iv_status").to_string())
    print(by("loo_status").to_string())
    return 0


# ------------------------------------------------------------------ self-test
def selftest():
    # 1) Lecture 15 benchmark: S=K=100, T=1, r=5%, sigma=20%, no dividends -> C=10.45, P=5.57
    assert abs(float(bs_price(100, 100, 1, .05, 0, .2, True)) - 10.4506) < 1e-3
    assert abs(float(bs_price(100, 100, 1, .05, 0, .2, False)) - 5.5735) < 1e-3

    # 2) put-call parity with dividends
    S, K, T, r, q, s = 7197.0, 7000.0, 0.05, 0.041, 0.0105, 0.15
    lhs = bs_price(S, K, T, r, q, s, True) - bs_price(S, K, T, r, q, s, False)
    assert abs(lhs - (S * np.exp(-q * T) - K * np.exp(-r * T))) < 1e-8

    # 3) IV round trip incl. short-dated deep OTM; impossible prices -> nan
    Ks = np.array([6000, 6800, 7200, 7600, 8200.0])
    for call in (True, False):
        iv = implied_vol(bs_price(S, Ks, T, r, q, .22, call), S, Ks, T, r, q, np.full(5, call))
        assert np.allclose(iv, .22, atol=1e-6), iv
    assert np.isnan(implied_vol(np.array([2 * S]), S, K, T, r, q, np.array([True])))[0]

    # 4) Greeks vs finite differences
    g, h = bs_greeks(S, K, T, r, q, s, False), 1e-4
    fd = lambda f: (f(h) - f(-h)) / (2 * h)
    assert abs(g["delta"] - fd(lambda e: bs_price(S + e, K, T, r, q, s, False))) < 1e-5
    assert abs(g["vega"] - fd(lambda e: bs_price(S, K, T, r, q, s + e, False))) < 1e-3
    assert abs(g["theta"] + fd(lambda e: bs_price(S, K, T + e, r, q, s, False))) < 1e-2

    # 5) end-to-end: smooth smile -> LOO inside; one bumped quote -> LOO_OUTSIDE; edges untested
    def chain(ticker="^SPX", style="european", S=7197.0, step=25.0):
        rows = []
        for k in np.arange(S - 300, S + 301, step):
            k = round(k / step) * step
            call = k >= S
            F = S * np.exp((r - q) * T)
            vol = 0.15 + 0.6 * np.log(k / F) ** 2 - 0.3 * np.log(k / F)     # smooth skewed smile
            m = float(bs_price(S, k, T, r, q, vol, call))
            rows.append(dict(contractSymbol=f"{ticker}{'C' if call else 'P'}{int(k)}", ticker=ticker,
                             expiry="2026-12-18", option_type="call" if call else "put", series="PM",
                             exercise_style=style, multiplier=100, strike_num=k, spot_num=S, T_years=T,
                             risk_free_rate=r, dividend_yield=q, bid_num=m * 0.97, ask_num=m * 1.03, mid=m,
                             status="INFER_IV", approved_vol=np.nan, vendor_iv_reference=vol,
                             days_to_expiry=T * 365, otm=True))
        return rows
    rows = chain()
    bump = len(rows) // 2 + 3
    rows[bump]["mid"] *= 1.4; rows[bump]["bid_num"] *= 1.4; rows[bump]["ask_num"] *= 1.4
    tmp = Path(tempfile.mkdtemp())
    run_dir = tmp / "INPUT_runX"; run_dir.mkdir()
    pd.DataFrame(rows).to_csv(run_dir / "approved_rows.csv", index=False)
    (run_dir / "validation_log.json").write_text(json.dumps({"gate1": {"human_confirmation": "pending"}}))

    assert run(tmp) == 2                                         # gate not approved -> refuse
    assert not (run_dir / "BS_prices.csv").exists()
    assert run(tmp, gate1_approved=True) == 0
    r_ = pd.read_csv(run_dir / "BS_prices.csv")
    assert len(r_) == len(rows)
    ls = r_["loo_status"].tolist()
    assert ls[0] == ls[-1] == "LOO_EDGE", ls
    assert ls[bump] == "LOO_OUTSIDE", ls[bump]
    # the bad quote is an outlier and no longer contaminates its neighbours: every other interior row passes
    assert bool(r_.loc[bump, "smile_outlier"]) and r_["smile_outlier"].sum() == 1
    clean = [i for i in range(1, len(rows) - 1) if i != bump]
    assert all(ls[i] in ("LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE") for i in clean), [(i, ls[i]) for i in clean if ls[i] != "LOO_INSIDE"]
    assert (r_["iv_status"] == "IV_SOLVED").all()
    assert np.allclose(r_["calib_price_per_share"], r_["mid"])
    assert (r_["forward_check"] == "OK").all()
    # v1.2: C uses the Gate-1 rules the user approved (gate1.rules), refuses a file that does not match them,
    #       and stops cleanly when nothing was approved
    log2 = {"gate1": {"human_confirmation": "approved", "rules": {"min_days": 1.0, "otm_only": True}}}
    (run_dir / "validation_log.json").write_text(json.dumps(log2))
    short = pd.DataFrame(rows).assign(days_to_expiry=1.7)
    short.to_csv(run_dir / "approved_rows.csv", index=False)
    assert run(tmp, gate1_approved=True) == 0
    assert json.loads((run_dir / "BS_report.json").read_text())["gate1_rules_applied"]["min_days"] == 1.0
    log2["gate1"]["rules"]["min_days"] = 2.0
    (run_dir / "validation_log.json").write_text(json.dumps(log2))
    assert run(tmp, gate1_approved=True) == 1                    # 1.7-day rows under a 2-day rule
    short.assign(otm=False).to_csv(run_dir / "approved_rows.csv", index=False)
    log2["gate1"]["rules"] = {"min_days": 1.0, "otm_only": True}
    (run_dir / "validation_log.json").write_text(json.dumps(log2))
    assert run(tmp, gate1_approved=True) == 1                    # ITM rows under an OTM-only rule
    pd.DataFrame(rows).iloc[0:0].to_csv(run_dir / "approved_rows.csv", index=False)
    assert run(tmp, gate1_approved=True) == 1                    # nothing approved
    pd.DataFrame(rows).to_csv(run_dir / "approved_rows.csv", index=False)
    (run_dir / "validation_log.json").write_text(json.dumps({"gate1": {"human_confirmation": "pending"}}))

    # 5b) spot 0.3% too high vs the quotes (the SPY case): ATM put/call IV jump -> FORWARD_MISMATCH,
    #     boundary rows not used as evidence, inputs untouched
    rows2 = chain(ticker="SPY", style="american", S=720.0, step=1.0)
    df2 = pd.DataFrame(rows2).assign(spot_num=720.0 * 1.003)
    r2, tab2 = price_frame(df2)
    assert (tab2["forward_check"] == "FORWARD_MISMATCH").all(), tab2
    assert tab2["atm_iv_gap"].iloc[0] > 0.02
    assert (r2["loo_status"] == "LOO_BOUNDARY").sum() >= 1
    assert np.allclose(r2["spot_num"], 720.0 * 1.003)                    # no silent fix

    # 6) log says approved -> runs without the flag; bad status in approved rows -> structural failure
    (run_dir / "validation_log.json").write_text(json.dumps({"gate1": {"human_confirmation": "approved"}}))
    assert run(run_dir) == 0
    bad = pd.DataFrame(rows); bad.loc[0, "status"] = "FLAG"; bad.to_csv(run_dir / "approved_rows.csv", index=False)
    assert run(run_dir) == 1
    print("SELFTEST PASSED")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", "--input", dest="run", type=Path, default=None,
                    help="top-level run folder from fetch_data.py (reads <run>/output/1_intake), or approved_rows.csv, "
                         "or an intake folder")
    ap.add_argument("--out", type=Path, default=None, help="default: <run>/output/2_pricing")
    ap.add_argument("--gate1-approved", action="store_true",
                    help="pass only after the human approved Gate 1 in conversation")
    ap.add_argument("--selftest", action="store_true")
    a, unknown = ap.parse_known_args()   # Jupyter injects extra args; ignore those silently
    if unknown and "ipykernel" not in sys.modules:
        print(f"WARNING: ignoring unrecognised arguments {unknown} (use --run / --input, --out, "
              "--gate1-approved, --selftest)")
    if not a.selftest and a.run is None:
        ap.error("give --run <run folder made by fetch_data.py>")
    code = selftest() if a.selftest else run(a.run, a.out, a.gate1_approved)
    if "ipykernel" in sys.modules:
        print("exit code:", code)
    else:
        sys.exit(code)
