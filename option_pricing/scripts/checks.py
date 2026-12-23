#!/usr/bin/env python3
"""
checks.py  -  Agent D (independent no-arbitrage checker)
==========================================================
Options Pricing with AI Agents - step 5.

What it does
------------
Checks every Gate-1-approved row against model-free no-arbitrage conditions
(Lectures 14-15), using MARKET QUOTES ONLY. It never reads Agent B / C outputs
(CRR_prices.csv, BS_prices.csv), so its verdict is independent of both pricers.

Inputs (from Agent A's run folder)
    approved_rows.csv  - the rows that B and C price (the rows judged here)
    validated_inputs.csv - its usable rows (status INFER_IV/READY), used ONLY as
                         reference legs: the in-the-money partner for
                         put-call parity and the neighbouring strikes for
                         monotonicity / convexity. Approved rows are all
                         out-of-the-money, so these partners are not in
                         approved_rows.csv itself.

Checks per approved row (same ticker, expiry, series, option type)
    C1 BOUNDS      quote sanity and price bounds
                   European call: max(Se^-qT - Ke^-rT, 0) <= C <= Se^-qT
                   European put : max(Ke^-rT - Se^-qT, 0) <= P <= Ke^-rT
                   American call: max(S-K, Se^-qT - Ke^-rT, 0) <= C <= S
                   American put : max(K-S, Ke^-rT - Se^-qT, 0) <= P <= K
    C2 MONOTONE    strike monotonicity and slope, with each adjacent strike
                   calls fall in K, puts rise in K, and
                   |price change| <= (K_hi - K_lo) * D,  D = e^-rT (Eur), 1 (Amer)
    C3 CONVEX      butterfly / convexity in strike (Lecture 15 midpoint rule,
                   general weights for uneven strikes):
                   V(K2) <= w V(K1) + (1-w) V(K3),  w = (K3-K2)/(K3-K1)
    C4 PARITY      European: C - P = Se^-qT - Ke^-rT
                   American: Se^-qT - K <= C - P <= S - Ke^-rT
                   Bid-ask feasibility (v1.1): each call/put pair gives the
                   range of spots for which SOME prices inside its bid/ask
                   satisfy parity. FAIL only if a pair's range cannot meet the
                   range shared by the largest consistent group of other
                   liquid pairs in the chain (an executable box spread).
                   The Gate-1 spot outside the pair's range is a WARN
                   (input/timing diagnostic). Mid-implied forwards are reported
                   as diagnostics only and never produce a FAIL.

Outlier isolation (before C2/C3)
    In each strike chain the quote involved in the most executable
    violations is removed repeatedly until the chain is arbitrage-free, then
    any removed quote that fits back without a violation is re-admitted.
    The removed quotes are flagged outlier_quote=True (FAIL). Every other row
    is checked against the nearest clean strikes, so a good quote is not
    failed because its neighbour is bad. A partner that is an outlier makes
    parity NA for the row instead of FAIL.

Verdict rules
    FAIL  violation is executable at bid/ask (buy at ask, sell at bid) by more
          than the tolerance -> a real arbitrage signal or a bad quote.
    WARN  only the mid prices violate (by more than mid_spread_frac x the
          row's spread), or parity fails with the Gate-1 inputs but passes
          against the chain-implied forward/spot (the r/q/spot assumptions
          are suspect, not the quote).
    PASS  every check that could be run passed.
    NA    the check could not be run (no partner / neighbour); reason given.
    overall_result = FAIL > WARN > PASS; NOT_TESTED if every check is NA.

Outputs (to --out-dir; default: <run>/output/3_check when run with --run <run folder>)
    checks_D.csv          one row per approved contract with each check's
                          status, numbers and evidence
    checks_D_summary.md   counts and the worst failures, for Agent E / Gate 2
    checks_D_log.json     config, input hashes, data-integrity findings

Usage
    python scripts/checks.py --run runs/SPY_SPX_20261126T005500Z
        -> reads runs/<...>/output/1_intake, writes runs/<...>/output/3_check/
    python scripts/checks.py --run-dir <intake folder>      # old explicit form
    python checks.py --run-dir RUN --tol-abs 0.01 --tol-rel-spot 0.0005
    python checks.py --self-test        # built-in synthetic tests, no data needed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT_VERSION = "1.2.0"

REQUIRED_COLS = [
    "contractSymbol", "ticker", "expiry", "option_type", "series",
    "exercise_style", "strike_num", "spot_num", "T_years",
    "risk_free_rate", "dividend_yield", "bid_num", "ask_num",
]
FORBIDDEN_INPUT_HINTS = ("crr_prices", "bs_prices", "pricing_1", "pricing_2")
CHAIN_KEY = ["ticker", "expiry", "series"]          # one option chain
SIDE_KEY = CHAIN_KEY + ["option_type"]              # one side of a chain


# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------
@dataclass
class Config:
    tol_abs: float = 0.01            # one tick: absolute tolerance, $/share
    tol_rel_spot: float = 0.0005     # bounds and input-parity: + this * S
                                     # (same value as Agent A's bound_tol_rel_spot)
    tol_chain_rel_spot: float = 0.0002   # chain-implied parity: + this * S
    fwd_min_pairs: int = 3           # pairs needed for a chain-implied forward
    fwd_moneyness: float = 0.10      # |K/S - 1| <= this for forward pairs
    fwd_max_rel_spread: float = 0.20 # both legs' rel. spread <= this
    max_neighbour_gap_rel: float = 0.10  # ignore neighbours > 10% of S away
    mid_spread_frac: float = 0.5     # mid-only breach must exceed this share
                                     # of the row's bid-ask spread to WARN

    def tol(self, S: float) -> float:
        return self.tol_abs + self.tol_rel_spot * S

    def tol_mid(self, spread: float) -> float:
        return self.tol_abs + self.mid_spread_frac * max(spread, 0.0)

    def tol_chain(self, S: float) -> float:
        return self.tol_abs + self.tol_chain_rel_spot * S


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fnum(x, nd=4):
    """Short number formatting for evidence strings."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "nan"
    return f"{x:.{nd}f}"


def worst(statuses):
    """Combine check statuses: FAIL > WARN > PASS > NA."""
    order = {"FAIL": 3, "WARN": 2, "PASS": 1, "NA": 0}
    s = max(statuses, key=lambda v: order[v]) if statuses else "NA"
    return s


USABLE_STATUS = {"INFER_IV", "READY"}


def load_inputs(run_dir: Path):
    """approved_rows.csv (rows judged) and the usable rows of validated_inputs.csv (reference legs).
    Older intake folders still have options_clean.csv; it is used only if validated_inputs.csv has no
    `approved` column (written before the two files were merged)."""
    for p in (run_dir / "approved_rows.csv", run_dir / "validated_inputs.csv"):
        if any(h in p.name.lower() for h in FORBIDDEN_INPUT_HINTS):
            raise SystemExit(f"Refusing pricer output as input: {p}")
        if not p.exists():
            raise SystemExit(f"Missing input file: {p}")
    approved = pd.read_csv(run_dir / "approved_rows.csv")
    allrows = pd.read_csv(run_dir / "validated_inputs.csv", low_memory=False)
    if "approved" not in allrows.columns and (run_dir / "options_clean.csv").exists():
        return approved, pd.read_csv(run_dir / "options_clean.csv"), "options_clean.csv"
    clean = allrows.loc[allrows["status"].isin(USABLE_STATUS),
                        [c for c in approved.columns if c in allrows.columns]].reset_index(drop=True)
    return approved, clean, "validated_inputs.csv"


def validate_frame(df: pd.DataFrame, name: str) -> list[str]:
    """Data-integrity checks on an input frame. Returns problems (fatal)."""
    problems = []
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        problems.append(f"{name}: missing columns {missing}")
        return problems
    if df["contractSymbol"].duplicated().any():
        problems.append(f"{name}: duplicate contractSymbol rows")
    num = ["strike_num", "spot_num", "T_years", "risk_free_rate",
           "dividend_yield", "bid_num", "ask_num"]
    bad = df[num].apply(pd.to_numeric, errors="coerce").isna().any(axis=1)
    if bad.any():
        problems.append(f"{name}: {int(bad.sum())} rows with non-numeric "
                        f"or missing inputs")
    if (df["T_years"] <= 0).any():
        problems.append(f"{name}: rows with T_years <= 0")
    if (df["spot_num"] <= 0).any() or (df["strike_num"] <= 0).any():
        problems.append(f"{name}: rows with non-positive spot or strike")
    if not set(df["option_type"].str.lower()) <= {"call", "put"}:
        problems.append(f"{name}: option_type not in {{call, put}}")
    if not set(df["exercise_style"].str.lower()) <= {"american", "european"}:
        problems.append(f"{name}: exercise_style not american/european "
                        f"(Gate 1 should have held these back)")
    return problems


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["option_type"] = df["option_type"].str.lower()
    df["exercise_style"] = df["exercise_style"].str.lower()
    df["series"] = df["series"].fillna("NA")
    df["mid_chk"] = 0.5 * (df["bid_num"] + df["ask_num"])   # own mid, not A's
    df["disc_r"] = np.exp(-df["risk_free_rate"] * df["T_years"])
    df["disc_q"] = np.exp(-df["dividend_yield"] * df["T_years"])
    return df


# --------------------------------------------------------------------------
# C1 bounds
# --------------------------------------------------------------------------
def check_bounds(row, cfg: Config):
    S, K = row.spot_num, row.strike_num
    Dr, Dq = row.disc_r, row.disc_q
    bid, ask, mid = row.bid_num, row.ask_num, row.mid_chk
    tol = cfg.tol(S)
    amer = row.exercise_style == "american"

    if bid < 0 or ask <= 0:
        return "FAIL", np.nan, np.nan, f"non-positive quote bid={bid} ask={ask}"
    if bid > ask + 1e-12:
        return "FAIL", np.nan, np.nan, f"crossed quote bid={bid} > ask={ask}"

    if row.option_type == "call":
        lb = max(S * Dq - K * Dr, 0.0)
        if amer:
            lb = max(lb, S - K)
        ub = S if amer else S * Dq
    else:
        lb = max(K * Dr - S * Dq, 0.0)
        if amer:
            lb = max(lb, K - S)
        ub = K if amer else K * Dr

    if ask < lb - tol:
        return "FAIL", lb, ub, (f"ask {fnum(ask)} below lower bound {fnum(lb)} "
                                f"(tol {fnum(tol)})")
    if bid > ub + tol:
        return "FAIL", lb, ub, (f"bid {fnum(bid)} above upper bound {fnum(ub)} "
                                f"(tol {fnum(tol)})")
    tm = tol + cfg.mid_spread_frac * (ask - bid)
    if mid < lb - tm or mid > ub + tm:
        return "WARN", lb, ub, (f"mid {fnum(mid)} outside [{fnum(lb)}, "
                                f"{fnum(ub)}] but bid/ask straddles it")
    return "PASS", lb, ub, f"{fnum(lb)} <= quote <= {fnum(ub)}"


# --------------------------------------------------------------------------
# C2 monotonicity / slope with adjacent strikes
# --------------------------------------------------------------------------
def pair_monotone(lo, hi, cfg: Config, S: float, spread: float = 0.0):
    """lo, hi: rows at strikes K_lo < K_hi on the same side of one chain.
    Returns (status, message)."""
    dK = hi.strike_num - lo.strike_num
    D = 1.0 if lo.exercise_style == "american" else lo.disc_r
    slope_cap = dK * D
    tol = cfg.tol_abs
    msgs, status = [], "PASS"

    if lo.option_type == "call":
        # C(K_lo) >= C(K_hi): violated if we can sell K_hi above buying K_lo
        dir_exec = hi.bid_num - lo.ask_num
        dir_mid = hi.mid_chk - lo.mid_chk
        # C(K_lo) - C(K_hi) <= dK*D
        slope_exec = lo.bid_num - hi.ask_num
        slope_mid = lo.mid_chk - hi.mid_chk
        name_dir = "call rises with strike"
    else:
        # P(K_hi) >= P(K_lo)
        dir_exec = lo.bid_num - hi.ask_num
        dir_mid = lo.mid_chk - hi.mid_chk
        slope_exec = hi.bid_num - lo.ask_num
        slope_mid = hi.mid_chk - lo.mid_chk
        name_dir = "put falls with strike"

    if dir_exec > tol:
        status = "FAIL"
        msgs.append(f"{name_dir} by {fnum(dir_exec)} at bid/ask "
                    f"(K {lo.strike_num:g}->{hi.strike_num:g})")
    elif dir_mid > cfg.tol_mid(spread):
        status = worst([status, "WARN"])
        msgs.append(f"{name_dir} at mid by {fnum(dir_mid)} "
                    f"(K {lo.strike_num:g}->{hi.strike_num:g})")

    if slope_exec > slope_cap + tol:
        status = "FAIL"
        msgs.append(f"price gap {fnum(slope_exec)} > dK*D {fnum(slope_cap)} "
                    f"at bid/ask (K {lo.strike_num:g}->{hi.strike_num:g})")
    elif slope_mid > slope_cap + cfg.tol_mid(spread):
        status = worst([status, "WARN"])
        msgs.append(f"mid gap {fnum(slope_mid)} > dK*D {fnum(slope_cap)} "
                    f"(K {lo.strike_num:g}->{hi.strike_num:g})")
    return status, "; ".join(msgs)


# --------------------------------------------------------------------------
# C3 convexity (butterfly)
# --------------------------------------------------------------------------
def triplet_convex(k1, k2, k3, cfg: Config, spread: float = 0.0):
    """Middle row k2 between k1 < k2 < k3. Returns (status, slack_exec, msg).
    slack_exec > 0 means an executable butterfly credit (arbitrage)."""
    w = (k3.strike_num - k2.strike_num) / (k3.strike_num - k1.strike_num)
    # sell 1 middle at bid, buy w of K1 and (1-w) of K3 at ask
    slack_exec = k2.bid_num - (w * k1.ask_num + (1 - w) * k3.ask_num)
    slack_mid = k2.mid_chk - (w * k1.mid_chk + (1 - w) * k3.mid_chk)
    strikes = f"K {k1.strike_num:g}/{k2.strike_num:g}/{k3.strike_num:g}, w={w:.3f}"
    if slack_exec > cfg.tol_abs:
        return "FAIL", slack_exec, (f"butterfly credit {fnum(slack_exec)} at "
                                    f"bid/ask ({strikes})")
    if slack_mid > cfg.tol_mid(spread):
        return "WARN", slack_exec, (f"mid convexity breach {fnum(slack_mid)}, "
                                    f"not executable ({strikes})")
    return "PASS", slack_exec, f"convex ({strikes}, mid slack {fnum(slack_mid)})"


# --------------------------------------------------------------------------
# outlier isolation: which quote in a side-chain causes the violations?
# --------------------------------------------------------------------------
def _violation_counts(K, b, a, m, kind, D, cfg: Config, S):
    """Executable violations among adjacent pairs and consecutive triplets.
    Returns (count per index, kink per index)."""
    n = len(K)
    cnt = np.zeros(n, dtype=int)
    if n < 2:
        return cnt, np.zeros(n)
    tol = cfg.tol_abs
    dK = np.diff(K)
    ok_gap = dK <= cfg.max_neighbour_gap_rel * S
    if kind == "call":
        v_dir = b[1:] - a[:-1] > tol
        v_slope = b[:-1] - a[1:] > dK * D + tol
    else:
        v_dir = b[:-1] - a[1:] > tol
        v_slope = b[1:] - a[:-1] > dK * D + tol
    vp = (v_dir | v_slope) & ok_gap
    cnt[:-1] += vp
    cnt[1:] += vp
    kink = np.zeros(n)
    if n >= 3:
        w = (K[2:] - K[1:-1]) / (K[2:] - K[:-2])
        ok3 = ok_gap[:-1] & ok_gap[1:]
        vt = (b[1:-1] - (w * a[:-2] + (1 - w) * a[2:]) > tol) & ok3
        cnt[:-2] += vt
        cnt[1:-1] += vt
        cnt[2:] += vt
        kink[1:-1] = np.abs(m[1:-1] - (w * m[:-2] + (1 - w) * m[2:]))
    return cnt, kink


def find_outliers(side: pd.DataFrame, cfg: Config) -> set:
    """Greedy: repeatedly drop the quote involved in the most executable
    violations (tie-break: largest kink vs its neighbours' interpolation)
    until the side-chain is free of monotonicity/slope/convexity arbitrage.
    Approximates the smallest set of bad quotes."""
    if len(side) < 2:
        return set()
    kind = side["option_type"].iloc[0]
    D = 1.0 if side["exercise_style"].iloc[0] == "american" else \
        float(side["disc_r"].iloc[0])
    S = float(side["spot_num"].iloc[0])
    idx = np.arange(len(side))
    K = side["strike_num"].to_numpy(float)
    b = side["bid_num"].to_numpy(float)
    a = side["ask_num"].to_numpy(float)
    m = side["mid_chk"].to_numpy(float)
    removed = []
    for _ in range(len(side) // 2):
        cnt, kink = _violation_counts(K[idx], b[idx], a[idx], m[idx],
                                      kind, D, cfg, S)
        if cnt.max() == 0:
            break
        order = np.lexsort((-kink, -cnt))   # most violations, then biggest kink
        j = order[0]
        removed.append(idx[j])
        idx = np.delete(idx, j)
    # re-admission: put back any removed quote the clean chain can absorb
    # without a violation (undoes greedy over-removal), smallest kink first
    for r_ in sorted(removed, key=lambda z: abs(m[z])):
        trial = np.sort(np.append(idx, r_))
        cnt, _ = _violation_counts(K[trial], b[trial], a[trial], m[trial],
                                   kind, D, cfg, S)
        if cnt.max() == 0:
            idx = trial
            removed.remove(r_)
    return set(side["contractSymbol"].iloc[removed])


# --------------------------------------------------------------------------
# C4 parity
# --------------------------------------------------------------------------
def pair_spot_interval(c_bid, c_ask, p_bid, p_ask, K, Dr, Dq, style):
    """Range of spot values S for which SOME prices inside the call and put
    bid-ask spreads satisfy put-call parity at strike K (bid-ask feasibility).
      European: C - P = S e^-qT - K e^-rT
                -> S in [(lo + K Dr)/Dq, (hi + K Dr)/Dq]
      American: S e^-qT - K <= C - P <= S - K e^-rT   (early exercise allowed)
                -> S in [lo + K Dr, (hi + K)/Dq]
    with lo = C_bid - P_ask and hi = C_ask - P_bid."""
    lo, hi = c_bid - p_ask, c_ask - p_bid
    if style == "european":
        return (lo + K * Dr) / Dq, (hi + K * Dr) / Dq
    return lo + K * Dr, (hi + K) / Dq


def consensus(intervals):
    """intervals: list of (lo, hi, strike). Returns the spot range shared by
    the largest number of pairs: (a, b, n_agree, n_total), or None if there is
    no unique largest group (two separate groups of the same size).
    1-D Helly: a group of intervals has a common point iff it has a common
    range, so every pair in the group is mutually consistent at its bid/ask."""
    n = len(intervals)
    if n == 0:
        return None
    ev = sorted([(lo, 0) for lo, hi, _ in intervals] +
                [(hi, 1) for lo, hi, _ in intervals])   # opens before closes
    best, cur, segs, start = 0, 0, [], None
    for x, kind in ev:
        if kind == 0:
            cur += 1
            if cur > best:
                best, segs, start = cur, [], x
            elif cur == best:
                start = x
        else:
            if cur == best and start is not None:
                segs.append((start, x))
                start = None
            cur -= 1
    if not segs:
        return None
    if len(segs) > 1 and segs[-1][0] - segs[0][1] > 1e-9:
        return None                   # two separate equally large groups
    return segs[0][0], segs[-1][1], best, n


def chain_pairs(ref: pd.DataFrame, cfg: Config) -> dict:
    """Per chain: list of (S_lo, S_hi, strike) bid-ask-feasible spot ranges
    from liquid near-the-money call/put pairs, plus the mid-implied spots
    (diagnostic only)."""
    calls = ref[ref["option_type"] == "call"]
    puts = ref[ref["option_type"] == "put"]
    m = calls.merge(puts, on=CHAIN_KEY + ["strike_num"], suffixes=("_c", "_p"))
    out = {}
    if m.empty:
        return out
    S = m["spot_num_c"]
    rs_c = (m["ask_num_c"] - m["bid_num_c"]) / m["mid_chk_c"]
    rs_p = (m["ask_num_p"] - m["bid_num_p"]) / m["mid_chk_p"]
    keep = ((m["strike_num"] / S - 1).abs() <= cfg.fwd_moneyness) & \
           (rs_c <= cfg.fwd_max_rel_spread) & (rs_p <= cfg.fwd_max_rel_spread)
    m = m[keep]
    for key, g in m.groupby(CHAIN_KEY):
        iv, mids = [], []
        for r in g.itertuples(index=False):
            lo, hi = pair_spot_interval(r.bid_num_c, r.ask_num_c, r.bid_num_p,
                                        r.ask_num_p, r.strike_num, r.disc_r_c,
                                        r.disc_q_c, r.exercise_style_c)
            iv.append((lo, hi, r.strike_num))
            mids.append((r.mid_chk_c - r.mid_chk_p + r.strike_num * r.disc_r_c)
                        / r.disc_q_c)
        out[key] = dict(intervals=iv, s_mid=float(np.median(mids)),
                        s_file=float(g["spot_num_c"].iloc[0]),
                        style=g["exercise_style_c"].iloc[0])
    return out


def chain_feasibility(pairs: dict, cfg: Config) -> list:
    """Per-chain diagnostic for Agent E: is the Gate-1 spot inside the spot
    range that the largest consistent group of pairs allows?"""
    rows = []
    for key, d in pairs.items():
        cons = consensus(d["intervals"])
        S = d["s_file"]
        rec = {**dict(zip(CHAIN_KEY, key)), "pairs": len(d["intervals"]),
               "parity_basis": ("European equality" if d["style"] == "european"
                                else "American bounds (early exercise allowed)"),
               "spot_file": S, "spot_implied": d["s_mid"],
               "spot_gap_pct": 100 * (d["s_mid"] / S - 1),   # mid-based, diagnostic
               "feasible_lo": np.nan, "feasible_hi": np.nan, "n_agree": 0,
               "spot_outside_feasible_pct": np.nan}
        if cons is not None and cons[2] >= cfg.fwd_min_pairs:
            a, b, k, n = cons
            tol = cfg.tol_chain(S)
            dist = max(a - tol - S, S - (b + tol), 0.0)
            sign = 1.0 if S < a else -1.0
            rec.update(feasible_lo=a, feasible_hi=b, n_agree=k,
                       spot_outside_feasible_pct=100 * sign * dist / S)
        rows.append(rec)
    return rows


def check_parity(row, partner, pairs_chain, cfg: Config):
    """Parity for one approved row, judged by bid-ask feasibility.
    FAIL  only if this pair's bid-ask spot range cannot meet the range shared
          by the largest consistent group of OTHER pairs in the chain: then a
          box spread against one of those pairs is executable at bid/ask.
    WARN  the Gate-1 spot lies outside this pair's feasible range (input or
          timing diagnostic, not a quote problem), or no consistent group
          exists to attribute an inconsistency to this pair.
    PASS  feasible with the other pairs and with the Gate-1 spot."""
    res = dict(parity_status="NA", parity_partner="", parity_theory=np.nan,
               parity_band_lo=np.nan, parity_band_hi=np.nan,
               parity_resid_mid=np.nan, parity_chain_resid_mid=np.nan,
               parity_s_lo=np.nan, parity_s_hi=np.nan, parity_evidence="")
    if partner is None:
        res["parity_evidence"] = "no same-strike partner in the usable rows"
        return res
    c, p = (row, partner) if row.option_type == "call" else (partner, row)
    S, K = row.spot_num, row.strike_num
    Dr, Dq = row.disc_r, row.disc_q
    lo, hi = c.bid_num - p.ask_num, c.ask_num - p.bid_num
    mid = c.mid_chk - p.mid_chk
    s_lo, s_hi = pair_spot_interval(c.bid_num, c.ask_num, p.bid_num, p.ask_num,
                                    K, Dr, Dq, row.exercise_style)
    if row.exercise_style == "european":
        theo = S * Dq - K * Dr
    else:
        theo = 0.5 * ((S * Dq - K) + (S - K * Dr))
    res.update(parity_partner=partner.contractSymbol, parity_band_lo=lo,
               parity_band_hi=hi, parity_theory=theo, parity_resid_mid=mid - theo,
               parity_s_lo=s_lo, parity_s_hi=s_hi)
    tol_in = cfg.tol(S)
    tol_ch = cfg.tol_chain(S)
    band = f"[{fnum(s_lo, 2)}, {fnum(s_hi, 2)}]"

    cons = None
    if pairs_chain:
        others = [t for t in pairs_chain["intervals"] if t[2] != K]
        cons = consensus(others)
        if cons is not None and cons[2] < cfg.fwd_min_pairs:
            cons = None
    if cons is not None:
        a, b, k, n = cons
        res["parity_chain_resid_mid"] = (mid + K * Dr) / Dq - 0.5 * (a + b) \
            if row.exercise_style == "european" else np.nan
        if s_hi < a - tol_ch or s_lo > b + tol_ch:
            res["parity_status"] = "FAIL"
            res["parity_evidence"] = (
                f"bid/ask allow spot {band} only; {k} of {n} other pairs agree "
                f"on [{fnum(a, 2)}, {fnum(b, 2)}] (tol {fnum(tol_ch)}): a box "
                f"spread with one of them is executable at bid/ask")
            return res
    if not (s_lo - tol_in <= S <= s_hi + tol_in):
        res["parity_status"] = "WARN"
        res["parity_evidence"] = (
            f"Gate-1 spot {fnum(S, 2)} outside the range {band} this pair's "
            f"bid/ask allow: input/timing diagnostic, not a quote failure"
            + ("" if cons is not None else "; no consistent group of other "
               "pairs to test the quote itself"))
        return res
    res["parity_status"] = "PASS"
    res["parity_evidence"] = (f"bid/ask allow spot {band}, contains Gate-1 spot "
                              f"{fnum(S, 2)}" + ("" if cons is None else
                              f" and meets the range of {cons[2]} other pairs"))
    return res


# --------------------------------------------------------------------------
# main engine
# --------------------------------------------------------------------------
def run_checks(approved: pd.DataFrame, clean: pd.DataFrame, cfg: Config):
    log = {"integrity": []}
    approved = prepare(approved)
    clean = prepare(clean)

    # reference set = usable quotes; make sure every approved row is in it
    missing = ~approved["contractSymbol"].isin(clean["contractSymbol"])
    if missing.any():
        log["integrity"].append(
            f"{int(missing.sum())} approved rows not in the usable rows; "
            f"added to the reference set")
        clean = pd.concat([clean, approved.loc[missing, clean.columns]],
                          ignore_index=True)

    # consistency of approved rows with the reference copy
    j = approved.merge(clean, on="contractSymbol", suffixes=("", "_ref"))
    for col in ["bid_num", "ask_num", "strike_num", "spot_num", "T_years"]:
        diff = (j[col] - j[col + "_ref"]).abs() > 1e-9
        if diff.any():
            log["integrity"].append(
                f"{int(diff.sum())} approved rows differ from the usable rows "
                f"in {col}; approved values used")

    # one spot / r / q per chain expected
    for key, g in clean.groupby(CHAIN_KEY):
        for col in ["spot_num", "risk_free_rate", "dividend_yield", "T_years"]:
            if g[col].nunique() > 1:
                log["integrity"].append(f"chain {key}: {col} not unique")

    # index reference sides by key, sorted by strike
    sides = {k: g.sort_values("strike_num").reset_index(drop=True)
             for k, g in clean.groupby(SIDE_KEY)}
    for k, g in sides.items():
        if g["strike_num"].duplicated().any():
            log["integrity"].append(f"{k}: duplicate strikes; first kept")
            sides[k] = g.drop_duplicates("strike_num").reset_index(drop=True)

    # isolate outlier quotes per side-chain (reference set, all strikes)
    outliers = set()
    for k, g in sides.items():
        outliers |= find_outliers(g, cfg)
    log["n_outlier_quotes_reference"] = len(outliers)
    clean_sides = {k: g[~g["contractSymbol"].isin(outliers)]
                     .reset_index(drop=True) for k, g in sides.items()}

    pairs = chain_pairs(clean[~clean["contractSymbol"].isin(outliers)], cfg)
    log["chain_forwards"] = chain_feasibility(pairs, cfg)

    out_rows = []
    for row in approved.itertuples(index=False):
        rec = {"contractSymbol": row.contractSymbol, "ticker": row.ticker,
               "expiry": row.expiry, "series": row.series,
               "option_type": row.option_type,
               "exercise_style": row.exercise_style,
               "strike": row.strike_num, "spot": row.spot_num,
               "T_years": row.T_years, "bid": row.bid_num,
               "ask": row.ask_num, "mid": row.mid_chk}
        S = row.spot_num

        # C1
        st, lb, ub, ev = check_bounds(row, cfg)
        rec.update(bounds_status=st, bound_lower=lb, bound_upper=ub,
                   bounds_evidence=ev)

        skey = (row.ticker, row.expiry, row.series, row.option_type)
        is_outlier = row.contractSymbol in outliers
        rec["outlier_quote"] = is_outlier
        # neighbours come from the outlier-free side-chain, so a good quote
        # is not failed because the adjacent strike is a bad quote
        side = clean_sides[skey]
        strikes = side["strike_num"].to_numpy()
        gap_cap = cfg.max_neighbour_gap_rel * S
        i_lo = int(np.searchsorted(strikes, row.strike_num, side="left")) - 1
        i_hi = int(np.searchsorted(strikes, row.strike_num, side="right"))
        nb_lo = side.iloc[i_lo] if (i_lo >= 0 and row.strike_num -
                                    strikes[i_lo] <= gap_cap) else None
        nb_hi = side.iloc[i_hi] if (i_hi < len(side) and strikes[i_hi] -
                                    row.strike_num <= gap_cap) else None
        # outliers skipped between this row and the neighbours used
        full = sides[skey]
        lo_k = nb_lo.strike_num if nb_lo is not None else row.strike_num
        hi_k = nb_hi.strike_num if nb_hi is not None else row.strike_num
        skipped = full[(full["strike_num"] > lo_k) & (full["strike_num"] < hi_k)
                       & full["contractSymbol"].isin(outliers)
                       & (full["contractSymbol"] != row.contractSymbol)]
        rec["skipped_outlier_neighbours"] = ";".join(skipped["contractSymbol"])
        me_row = row

        # C2
        m_stats, m_msgs, m_nbs = [], [], []
        for lo_, hi_ in ((nb_lo, me_row), (me_row, nb_hi)):
            if lo_ is None or hi_ is None:
                continue
            s, msg = pair_monotone(lo_, hi_, cfg, S,
                                   row.ask_num - row.bid_num)
            m_stats.append(s)
            if msg:
                m_msgs.append(msg)
        if nb_lo is not None:
            m_nbs.append(nb_lo.contractSymbol)
        if nb_hi is not None:
            m_nbs.append(nb_hi.contractSymbol)
        rec["monotone_status"] = worst(m_stats) if m_stats else "NA"
        rec["monotone_neighbours"] = ";".join(m_nbs)
        rec["monotone_evidence"] = ("; ".join(m_msgs) if m_msgs else
                                    ("monotone and slope-bounded vs "
                                     f"{len(m_stats)} neighbour(s)"
                                     if m_stats else
                                     "no adjacent strike within range"))

        # C3  as middle strike, then as a wing of each neighbour's butterfly
        #     (an underpriced quote only shows up as a wing)
        c_stats, c_msgs, slack = [], [], np.nan
        if nb_lo is not None and nb_hi is not None:
            st3, slack, msg = triplet_convex(nb_lo, me_row, nb_hi, cfg,
                                             row.ask_num - row.bid_num)
            c_stats.append(st3); c_msgs.append("middle: " + msg)
        nb_lo2 = side.iloc[i_lo - 1] if (nb_lo is not None and i_lo - 1 >= 0 and
                 nb_lo.strike_num - strikes[i_lo - 1] <= gap_cap) else None
        nb_hi2 = side.iloc[i_hi + 1] if (nb_hi is not None and i_hi + 1 < len(side)
                 and strikes[i_hi + 1] - nb_hi.strike_num <= gap_cap) else None
        for trip in ((nb_lo2, nb_lo, me_row), (me_row, nb_hi, nb_hi2)):
            if any(t is None for t in trip):
                continue
            st3, sl3, msg = triplet_convex(*trip, cfg,
                                           row.ask_num - row.bid_num)
            c_stats.append(st3)
            if st3 != "PASS":
                c_msgs.append("wing: " + msg)
        if c_stats:
            rec.update(convex_status=worst(c_stats), convex_slack_exec=slack,
                       convex_evidence="; ".join(c_msgs))
        else:
            rec.update(convex_status="NA", convex_slack_exec=np.nan,
                       convex_evidence="needs two strikes within range")

        # C4
        other = "put" if row.option_type == "call" else "call"
        oside = sides.get((row.ticker, row.expiry, row.series, other))
        partner = None
        if oside is not None:
            hit = oside[oside["strike_num"] == row.strike_num]
            if len(hit):
                partner = hit.iloc[0]
        pch = pairs.get((row.ticker, row.expiry, row.series))
        if partner is not None and partner.contractSymbol in outliers:
            rec.update(check_parity(row, None, pch, cfg))
            rec["parity_partner"] = partner.contractSymbol
            rec["parity_evidence"] = ("partner quote is an outlier in its own "
                                      "strike chain; parity not judged")
        else:
            rec.update(check_parity(row, partner, pch, cfg))
        if is_outlier:
            # make sure the outlier verdict is visible even if the checks
            # against cleaned neighbours happen to fall inside tolerance
            if rec["monotone_status"] != "FAIL" and rec["convex_status"] != "FAIL":
                rec["monotone_status"] = "FAIL"
                rec["monotone_evidence"] = ("outlier: removing this quote is "
                                            "needed to make the strike chain "
                                            "arbitrage-free; " +
                                            rec["monotone_evidence"])

        statuses = [rec["bounds_status"], rec["monotone_status"],
                    rec["convex_status"], rec["parity_status"]]
        tested = [s for s in statuses if s != "NA"]
        rec["n_checks_run"] = len(tested)
        rec["overall_result"] = worst(tested) if tested else "NOT_TESTED"
        failed = [n for n, s in zip(["bounds", "monotone", "convex", "parity"],
                                    statuses) if s == "FAIL"]
        warned = [n for n, s in zip(["bounds", "monotone", "convex", "parity"],
                                    statuses) if s == "WARN"]
        rec["failed_checks"] = ";".join(failed)
        rec["warned_checks"] = ";".join(warned)
        out_rows.append(rec)

    res = pd.DataFrame(out_rows)
    return res, log


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------
def write_summary(res: pd.DataFrame, log: dict, cfg: Config, path: Path,
                  run_name: str):
    L = [f"# Agent D independent no-arbitrage checks: {run_name}",
         "",
         f"_checks.py v{SCRIPT_VERSION}. Inputs: approved_rows.csv (rows "
         f"judged) and the usable rows of validated_inputs.csv (reference legs only). Agent B and C "
         f"outputs are not read._",
         "",
         "## Overall result per approved row"]
    ct = pd.crosstab(res["ticker"], res["overall_result"], margins=True)
    L += ["```", ct.to_string(), "```", "", "## Status by check"]
    rows = []
    for chk in ["bounds", "monotone", "convex", "parity"]:
        vc = res[f"{chk}_status"].value_counts()
        rows.append({"check": chk, **{k: int(vc.get(k, 0))
                                      for k in ["PASS", "WARN", "FAIL", "NA"]}})
    L += ["```", pd.DataFrame(rows).to_string(index=False), "```", ""]

    L += ["## Status by check and ticker"]
    for chk in ["bounds", "monotone", "convex", "parity"]:
        L += [f"**{chk}**", "```",
              pd.crosstab(res["ticker"], res[f"{chk}_status"]).to_string(),
              "```"]
    L.append("")

    fails = res[res["overall_result"] == "FAIL"]
    L.append(f"## Failures ({len(fails)} rows)")
    if len(fails):
        L.append("Executable at bid/ask beyond tolerance. Most severe first "
                 "(up to 25):")
        f = fails.copy()
        f["sev"] = f["convex_slack_exec"].fillna(0).clip(lower=0)
        f = f.sort_values(["sev"], ascending=False).head(25)
        for r in f.itertuples(index=False):
            ev = [getattr(r, f"{c}_evidence") for c in
                  r.failed_checks.split(";") if c]
            L.append(f"- `{r.contractSymbol}` [{r.failed_checks}]: "
                     + " | ".join(ev))
    else:
        L.append("None.")
    L.append("")

    n_out = int(res["outlier_quote"].sum())
    n_skip = int((res["skipped_outlier_neighbours"] != "").sum())
    L += ["## Outlier quotes",
          f"- {n_out} approved rows are outlier quotes: removing them is "
          f"needed to make their strike chain arbitrage-free (greedy "
          f"isolation over the usable rows). {log.get('n_outlier_quotes_reference', 0)}"
          f" outliers in the whole reference set.",
          f"- {n_skip} approved rows were checked against the next clean "
          f"strike because an adjacent quote was an outlier "
          f"(column skipped_outlier_neighbours).", ""]

    cf = pd.DataFrame(log.get("chain_forwards", []))
    if len(cf):
        g = cf.groupby("ticker")
        L += ["## Gate-1 spot vs the spot range the quotes allow",
              "_Per chain, the spot range shared by the largest group of "
              "liquid near-the-money call/put pairs at their bid/ask (European "
              "parity equality; American parity bounds, which allow early "
              "exercise). `outside_pct` is how far the Gate-1 spot lies outside "
              "that range (0 = inside). `mid_gap_pct` is the mid-implied spot "
              "gap, shown as a diagnostic only. A steady outside gap means the "
              "spot (or q) input does not match the quotes; it is not a quote "
              "failure._", "```",
              pd.DataFrame({"chains": g.size(),
                            "chains_outside": g["spot_outside_feasible_pct"]
                                .apply(lambda x: int((x.abs() > 0).sum())),
                            "median_outside_pct": g["spot_outside_feasible_pct"].median(),
                            "median_mid_gap_pct": g["spot_gap_pct"].median()})
                .round(3).to_string(), "```", ""]

    nt = res[res["parity_status"] == "NA"]
    L += ["## Coverage gaps",
          f"- Parity not run for {len(nt)} rows (no same-strike partner in "
          f"the usable rows, usually because the in-the-money leg was "
          f"excluded by Agent A).",
          f"- Convexity not run for {int((res['convex_status']=='NA').sum())}"
          f" rows (edge of the usable strike range or neighbour > "
          f"{cfg.max_neighbour_gap_rel:.0%} of spot away).",
          f"- Rows with no check at all: "
          f"{int((res['overall_result']=='NOT_TESTED').sum())}.", ""]

    if log["integrity"]:
        L += ["## Input integrity findings"] + [f"- {m}" for m in
                                               log["integrity"]] + [""]

    L += ["## How to read this (for Agent E)",
          "- FAIL: a violation tradable at the quoted bid/ask by more than "
          "the tolerance. Treat the quote as unreliable; B/C prices for the "
          "row should not be trusted without review.",
          "- WARN: mid prices break the rule (by more than "
          f"{cfg.mid_spread_frac} x the row's spread) but bid/ask does not, or "
          "the Gate-1 spot lies outside the range this pair's bid/ask allow "
          "(an input/timing diagnostic, not a quote failure). Parity is a FAIL "
          "only when the pair's bid/ask band cannot meet the band shared by "
          "the largest consistent group of other pairs (an executable box "
          "spread). Usable, but mention in limitations.",
          "- PASS: every check that could be run passed. It shows the quote "
          "is arbitrage-consistent with its neighbours, not that a model "
          "price is right.",
          "",
          "## Limitations",
          "- Checks rely on one untimestamped Yahoo snapshot; legs may be "
          "quoted at slightly different moments.",
          "- The American parity inequality and bounds use a continuous "
          "dividend yield (trailing yield; an ETF proxy for an index); discrete ex-dates are not "
          "modelled.",
          "- Tolerances: "
          f"{cfg.tol_abs} + {cfg.tol_rel_spot}*S for bounds and input parity, "
          f"{cfg.tol_abs} for strike checks, {cfg.tol_abs} + "
          f"{cfg.tol_chain_rel_spot}*S for the parity consistency test; mid-only "
          f"breaches must exceed {cfg.mid_spread_frac} x the row's spread "
          f"to WARN.",
          "- American parity is tested only through its bounds "
          "(Se^-qT - K <= C - P <= S - Ke^-rT), so early exercise never "
          "produces a FAIL or a spot mismatch; the test is weaker for "
          "American chains than for European ones.",
          "- Bounds rarely fail here because Agent A already held back "
          "BELOW_LOWER_BOUND and CROSSED_QUOTE rows; D re-checks them "
          "independently.",
          "- Calendar (across-expiry) checks are not included.",
          ]
    path.write_text("\n".join(L), encoding="utf-8")


def default_out_dir(run_dir: Path) -> Path:
    """<run>/output/1_intake  ->  <run>/output/3_check.
    Old layout <project>/outputs/intake/<RUN> -> <project>/outputs/pricing/<RUN>.
    Falls back to the run folder itself for any other layout."""
    run_dir = run_dir.resolve()
    if run_dir.name == "1_intake" and run_dir.parent.name == "output":
        return run_dir.parent / "3_check"
    if run_dir.parent.name == "intake":
        return run_dir.parent.parent / "pricing" / run_dir.name
    return run_dir


def main(argv=None):
    ap = argparse.ArgumentParser(description="Agent D no-arbitrage checks")
    ap.add_argument("--run", type=Path, default=None,
                    help="top-level run folder from fetch_data.py: reads <run>/output/1_intake, "
                         "writes <run>/output/3_check")
    ap.add_argument("--run-dir", type=Path,
                    help="(old form) Agent A folder with approved_rows.csv and "
                         "validated_inputs.csv")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--tol-abs", type=float, default=Config.tol_abs)
    ap.add_argument("--tol-rel-spot", type=float, default=Config.tol_rel_spot)
    ap.add_argument("--tol-chain-rel-spot", type=float,
                    default=Config.tol_chain_rel_spot)
    ap.add_argument("--mid-spread-frac", type=float,
                    default=Config.mid_spread_frac)
    ap.add_argument("--self-test", action="store_true",
                    help="run synthetic validation tests and exit")
    a = ap.parse_args(argv)

    if a.self_test:
        sys.exit(0 if run_all() else 1)
    if a.run is not None:
        a.run_dir = a.run / "output" / "1_intake"
    if a.run_dir is None:
        ap.error("--run is required (or --run-dir, or use --self-test)")

    cfg = Config(tol_abs=a.tol_abs, tol_rel_spot=a.tol_rel_spot,
                 tol_chain_rel_spot=a.tol_chain_rel_spot,
                 mid_spread_frac=a.mid_spread_frac)
    run_dir = a.run_dir
    out_dir = a.out_dir or default_out_dir(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    approved, clean, ref_file = load_inputs(run_dir)
    if len(approved) == 0:
        print("NO ROWS TO CHECK: approved_rows.csv is empty - no contract passed the Gate-1 filters. "
              "The Leader shows the 'No contract qualifies' section of validation_report.md and asks which "
              "filter to change.")
        sys.exit(1)
    problems = validate_frame(approved, "approved_rows") + \
        validate_frame(clean, "usable reference rows")
    if problems:
        print("FATAL input problems:\n  " + "\n  ".join(problems))
        sys.exit(2)

    res, log = run_checks(approved, clean, cfg)

    res.to_csv(out_dir / "checks_D.csv", index=False)
    _rd = run_dir.resolve()
    _label = _rd.parent.parent.name if (_rd.name == "1_intake" and _rd.parent.name == "output") else _rd.name
    write_summary(res, log, cfg, out_dir / "checks_D_summary.md",
                  _label)
    log_out = {
        "script": "checks.py", "version": SCRIPT_VERSION,
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir), "config": asdict(cfg),
        "inputs_sha256": {n: sha256(run_dir / n) for n in
                          ["approved_rows.csv", ref_file]},
        "reference_rows": f"{ref_file}: usable rows (status INFER_IV/READY), {len(clean)} rows",
        "independence": "reads market quotes only; no Agent B/C outputs",
        "n_rows": int(len(res)),
        "overall_counts": res["overall_result"].value_counts().to_dict(),
        **log,
    }
    (out_dir / "checks_D_log.json").write_text(json.dumps(log_out, indent=2,
                                                          default=str))
    print(json.dumps(log_out["overall_counts"]))
    print(f"wrote {out_dir/'checks_D.csv'}, checks_D_summary.md, "
          f"checks_D_log.json")

# ==========================================================================
# SELF-TEST  (python checks.py --self-test)
# 1. Clean synthetic chains (Black-Scholes European, CRR American) must PASS.
# 2. Each injected violation must FAIL on that contract (neighbours PASS);
#    mid-only breaches WARN.
# 3. Wrong q / stale spot inputs must give parity WARN, not FAIL.
# ==========================================================================
def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


S0, R, Q = 7000.0, 0.04, 0.012
T = 30 / 365


def bs(S, K, T, r, q, vol, kind):
    d1 = (math.log(S / K) + (r - q + 0.5 * vol ** 2) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    if kind == "call":
        return S * math.exp(-q * T) * _ncdf(d1) - K * math.exp(-r * T) * _ncdf(d2)
    return K * math.exp(-r * T) * _ncdf(-d2) - S * math.exp(-q * T) * _ncdf(-d1)


def crr_american(S, K, T, r, q, vol, kind, n=300):
    dt = T / n
    u = math.exp(vol * math.sqrt(dt)); d = 1 / u
    p = (math.exp((r - q) * dt) - d) / (u - d); disc = math.exp(-r * dt)
    j = np.arange(n + 1)
    ST = S * u ** (n - j) * d ** j
    V = np.maximum(ST - K, 0) if kind == "call" else np.maximum(K - ST, 0)
    for i in range(n - 1, -1, -1):
        ST = S * u ** (i - np.arange(i + 1)) * d ** np.arange(i + 1)
        cont = disc * (p * V[:-1] + (1 - p) * V[1:])
        ex = np.maximum(ST - K, 0) if kind == "call" else np.maximum(K - ST, 0)
        V = np.maximum(cont, ex)
    return float(V[0])


def smile(K, S):
    m = math.log(K / S)
    return 0.16 - 0.25 * m + 0.8 * m * m     # skewed, convex smile


def make_chain(style="european", S=S0, ticker="TEST", step=None):
    step = step or (S * 0.005)
    strikes = np.round(np.arange(S * 0.85, S * 1.15 + 1e-9, step), 2)
    rows = []
    for K in strikes:
        for kind in ("call", "put"):
            v = smile(K, S)
            px = (bs(S, K, T, R, Q, v, kind) if style == "european"
                  else crr_american(S, K, T, R, Q, v, kind))
            half = max(0.005, 0.01 * px)       # 2% wide quotes, min 1c
            bid = max(round(px - half, 2), 0.0)
            ask = round(px + half, 2)
            if ask <= 0:
                continue
            rows.append(dict(
                contractSymbol=f"{ticker}{'C' if kind=='call' else 'P'}{K:.2f}",
                ticker=ticker, expiry="2026-12-24", option_type=kind,
                series="PM", exercise_style=style, strike_num=K, spot_num=S,
                T_years=T, risk_free_rate=R, dividend_yield=Q,
                bid_num=bid, ask_num=ask, mid=(bid + ask) / 2))
    df = pd.DataFrame(rows)
    return df


def otm(df):
    S = df["spot_num"]
    m = ((df.option_type == "call") & (df.strike_num >= S)) | \
        ((df.option_type == "put") & (df.strike_num <= S))
    return df[m].reset_index(drop=True)


def res_for(res, sym):
    return res.set_index("contractSymbol").loc[sym]


_results = []


def check(name, cond, detail=""):
    _results.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))


def test_clean_european():
    clean = make_chain("european")
    res, _ = run_checks(otm(clean), clean, Config())
    bad = res[res.overall_result.isin(["FAIL", "WARN"])]
    check("clean BS chain: no FAIL/WARN", bad.empty,
          bad[["contractSymbol", "failed_checks", "warned_checks"]].head().to_string())
    check("clean BS chain: parity ran on all rows", (res.parity_status == "PASS").all())
    check("clean BS chain: convexity ran on interior rows",
          (res.convex_status == "PASS").sum() >= len(res) - 2)


def test_clean_american():
    clean = make_chain("american", S=700.0, step=5.0)
    res, _ = run_checks(otm(clean), clean, Config())
    bad = res[res.overall_result.isin(["FAIL", "WARN"])]
    check("clean CRR American chain: no FAIL/WARN", bad.empty,
          bad[["contractSymbol", "failed_checks", "warned_checks",
               "parity_evidence"]].head().to_string())


def _inject(clean, sym, bid=None, ask=None, scale=None):
    c = clean.copy()
    i = c.index[c.contractSymbol == sym][0]
    if scale is not None:
        c.loc[i, ["bid_num", "ask_num"]] = (c.loc[i, ["bid_num", "ask_num"]] * scale).round(2)
    if bid is not None:
        c.loc[i, "bid_num"] = bid
    if ask is not None:
        c.loc[i, "ask_num"] = ask
    return c


def test_violations():
    base = make_chain("european")
    calls = base[(base.option_type == "call") & (base.strike_num > S0)].sort_values("strike_num")
    puts = base[(base.option_type == "put") & (base.strike_num < S0)].sort_values("strike_num")
    c_mid = calls.iloc[10]   # interior OTM call
    p_mid = puts.iloc[-10]   # interior OTM put

    # 1 convexity: overprice the middle call
    c = _inject(base, c_mid.contractSymbol, scale=1.6)
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, c_mid.contractSymbol)
    check("convexity breach (call x1.6) -> convex FAIL", x.convex_status == "FAIL", x.convex_evidence)
    check("bad quote flagged as outlier_quote", bool(x.outlier_quote))
    nbs = [res_for(r, calls.iloc[j].contractSymbol) for j in (9, 11)]
    check("neighbours of a bad quote are not failed",
          all(n.overall_result == "PASS" for n in nbs),
          str([(n.name, n.overall_result, n.failed_checks) for n in nbs]))
    # dip (underpriced quote) is also isolated, not its neighbours
    c = _inject(base, c_mid.contractSymbol, scale=0.5)
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, c_mid.contractSymbol)
    nbs = [res_for(r, calls.iloc[j].contractSymbol) for j in (9, 11)]
    check("underpriced quote -> it FAILs, neighbours PASS",
          x.overall_result == "FAIL" and all(n.overall_result == "PASS" for n in nbs),
          f"{x.overall_result} / {[n.overall_result for n in nbs]}")

    # 2 monotonicity: higher-strike call quoted above lower-strike call
    lo, hi = calls.iloc[5], calls.iloc[6]
    c = _inject(base, hi.contractSymbol, bid=round(lo.ask_num + 1.0, 2),
                ask=round(lo.ask_num + 1.5, 2))
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, hi.contractSymbol)
    check("call rising in strike -> monotone FAIL", x.monotone_status == "FAIL", x.monotone_evidence)

    # 3 slope: put gap larger than dK*e^-rT
    lo, hi = puts.iloc[-6], puts.iloc[-5]
    dK = hi.strike_num - lo.strike_num
    c = _inject(base, hi.contractSymbol, bid=round(lo.ask_num + dK + 2, 2),
                ask=round(lo.ask_num + dK + 2.5, 2))
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, hi.contractSymbol)
    check("put slope > dK*D -> monotone FAIL", x.monotone_status == "FAIL", x.monotone_evidence)

    # 4 bounds: call bid above S e^-qT
    c = _inject(base, c_mid.contractSymbol, bid=S0 * 1.01, ask=S0 * 1.02)
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, c_mid.contractSymbol)
    check("call above S e^-qT -> bounds FAIL", x.bounds_status == "FAIL", x.bounds_evidence)

    # 5 crossed quote
    c = _inject(base, p_mid.contractSymbol, bid=p_mid.ask_num + 0.5)
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, p_mid.contractSymbol)
    check("crossed quote -> bounds FAIL", x.bounds_status == "FAIL", x.bounds_evidence)

    # 6 parity: the ITM partner is the only ITM put, so strike checks cannot
    #   see the bad quote; parity must
    partner = base[(base.option_type == "put") &
                   (base.strike_num == c_mid.strike_num)].iloc[0]
    c = base[~((base.option_type == "put") & (base.strike_num > S0) &
               (base.strike_num != c_mid.strike_num))]
    c = _inject(c.reset_index(drop=True), partner.contractSymbol,
                bid=round(partner.bid_num + 20, 2), ask=round(partner.ask_num + 20, 2))
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, c_mid.contractSymbol)
    check("parity break (isolated partner +20) -> parity FAIL",
          x.parity_status == "FAIL", x.parity_evidence)

    # 6b parity: partner that is a strike outlier -> parity not judged
    c = _inject(base, partner.contractSymbol, bid=round(partner.bid_num + 20, 2),
                ask=round(partner.ask_num + 20, 2))
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, c_mid.contractSymbol)
    check("outlier partner -> parity NA (row not blamed)",
          x.parity_status == "NA" and x.overall_result == "PASS",
          f"{x.parity_status} {x.overall_result}")

    # 7 mid-only convexity breach -> WARN (wide quote straddles)
    k1, k2, k3 = calls.iloc[9], calls.iloc[10], calls.iloc[11]
    w = (k3.strike_num - k2.strike_num) / (k3.strike_num - k1.strike_num)
    rhs_ask = w * k1.ask_num + (1 - w) * k3.ask_num
    # bid just under the executable limit; tight spread so the mid breach
    # exceeds half the row's spread
    new_bid = round(rhs_ask - 0.02, 2)
    new_ask = round(new_bid + 0.20, 2)
    c = _inject(base, k2.contractSymbol, bid=new_bid, ask=new_ask)
    r, _ = run_checks(otm(c), c, Config())
    x = res_for(r, k2.contractSymbol)
    check("mid-only convexity breach -> convex WARN", x.convex_status == "WARN",
          f"{x.convex_status}: {x.convex_evidence}")


def test_parity_assumption():
    # quotes generated with q=1.2%, but Gate-1 input says q=3%: forward error
    base = make_chain("european")
    wrong = base.copy(); wrong["dividend_yield"] = 0.03
    r, _ = run_checks(otm(wrong), wrong, Config())
    vc = r.parity_status.value_counts().to_dict()
    check("wrong q input -> parity WARN (not FAIL)",
          vc.get("FAIL", 0) == 0 and vc.get("WARN", 0) > 0, str(vc))


def test_american_stale_spot():
    # American chain priced at S=700 but file spot says 701.7 (0.24% stale)
    base = make_chain("american", S=700.0, step=5.0)
    stale = base.copy(); stale["spot_num"] = 701.7
    r, log = run_checks(otm(stale), stale, Config())
    vc = r.parity_status.value_counts().to_dict()
    gap = log["chain_forwards"][0]["spot_gap_pct"]
    # within the American parity bounds a 0.24% stale spot can be feasible,
    # so PASS or WARN are both acceptable; it must never be a FAIL
    check("stale American spot -> parity not FAIL", vc.get("FAIL", 0) == 0, str(vc))
    check("implied spot recovers the true spot (gap ~ -0.24%)",
          abs(gap + 0.2423) < 0.05, f"gap {gap:.3f}%")


def test_missing_partner():
    base = make_chain("european")
    c = base[~((base.option_type == "put") & (base.strike_num > S0 * 1.1))]
    r, _ = run_checks(otm(c), c, Config())
    far = r[(r.option_type == "call") & (r.strike > S0 * 1.1)]
    check("no partner -> parity NA, row still tested",
          (far.parity_status == "NA").all() and (far.overall_result != "NOT_TESTED").all())


def test_mid_forward_not_arbitrage():
    # Professor's case: mids imply different forwards, but every pair's
    # bid-ask band still contains one common spot -> no parity FAIL.
    c = make_chain("european")
    near = (c.strike_num / S0 - 1).abs() <= 0.10
    w = {}
    for K, g in c[near].groupby("strike_num"):
        w[K] = float((g.ask_num - g.bid_num).sum() / 2)   # h_call + h_put
    target = min(w, key=lambda k: abs(k - S0 * 1.01))
    for K, wk in w.items():
        shift = (-0.9 if K == target else 0.9) * wk
        m = (c.strike_num == K) & (c.option_type == "call")
        c.loc[m, ["bid_num", "ask_num"]] += shift
    c["mid"] = (c.bid_num + c.ask_num) / 2
    r, log = run_checks(otm(c), c, Config())
    row = r[(r.strike == target) & (r.option_type == "call")]
    check("mid-implied forward differs, bid/ask consistent -> no parity FAIL",
          (r.parity_status != "FAIL").all() and len(row) == 1,
          str(r.parity_status.value_counts().to_dict()))


def test_mid_forward_real_box():
    # Same chain, but the target pair is moved 3 widths away: its bid/ask band
    # no longer meets the others -> executable box spread -> parity FAIL.
    c = make_chain("european")
    target = c.loc[(c.strike_num - S0 * 1.01).abs().idxmin(), "strike_num"]
    g = c[c.strike_num == target]
    wk = float((g.ask_num - g.bid_num).sum() / 2)
    m = (c.strike_num == target) & (c.option_type == "call")
    c.loc[m, ["bid_num", "ask_num"]] -= 3 * wk
    c["mid"] = (c.bid_num + c.ask_num) / 2
    r, _ = run_checks(otm(c), c, Config())
    row = r[(r.strike == target) & (r.option_type == "call")]
    check("bid/ask band disjoint from the other pairs -> parity FAIL",
          len(row) == 1 and row.parity_status.iloc[0] == "FAIL",
          str(row.parity_status.tolist()))


def test_american_early_exercise():
    # Correct inputs on an American chain: early-exercise premia move the
    # European mid-implied spot, but the spot stays inside the bid-ask
    # feasible range of the American bounds -> no input mismatch, no FAIL.
    c = make_chain("american", S=700.0, step=5.0)
    c = c.assign(risk_free_rate=0.08)          # large early-exercise premia
    c2 = []
    for row in c.itertuples(index=False):
        v = smile(row.strike_num, 700.0)
        px = crr_american(700.0, row.strike_num, T, 0.08, Q, v, row.option_type)
        half = max(0.005, 0.01 * px)
        d = row._asdict(); d["bid_num"] = max(round(px - half, 2), 0.0)
        d["ask_num"] = round(px + half, 2); c2.append(d)
    c = pd.DataFrame(c2)
    r, log = run_checks(otm(c), c, Config())
    f = log["chain_forwards"][0]
    check("American early exercise: spot inside feasible range (no mismatch)",
          f["spot_outside_feasible_pct"] == 0 and (r.parity_status != "FAIL").all(),
          f"{f['spot_outside_feasible_pct']}, mid gap {f['spot_gap_pct']:.3f}%")


def run_all():
    _results.clear()
    for t in (test_clean_european, test_clean_american, test_violations,
              test_parity_assumption, test_american_stale_spot,
              test_missing_partner, test_mid_forward_not_arbitrage,
              test_mid_forward_real_box, test_american_early_exercise):
        t()
    n_ok = sum(ok for _, ok in _results)
    print(f"\n{n_ok}/{len(_results)} tests passed")
    return n_ok == len(_results)


if __name__ == "__main__":
    main()
