#!/usr/bin/env python3
"""
pricing_1.py - Agent B (primary pricer): Cox-Ross-Rubinstein binomial tree (Lectures 15-16).

Input (written by Agent A / validate_inputs.py, approved at Gate 1), found with  --run <run folder>:
  <run>/output/1_intake/
      approved_rows.csv      rows B is allowed to price (spot, strike, T, r, q, quote, style)
      validation_log.json    optional; Gate-1 state, config and hashes (recorded, not required)
--input may be that run folder or its parent (then the latest INPUT_run* folder is used).
Held-back rows are NOT read: Agent E takes them from Agent A's validated_inputs.csv (approved = False).

Gate 1 safeguard: pricing refuses to start unless validation_log.json says the human confirmed,
or the orchestrating agent passes --gate1-approved after the human approved in conversation.

Per approved row (never drops or edits a row; anything odd gets a status and a reason):
  1. iv_mid / iv_bid / iv_ask : CRR implied vol from the mid, bid and ask quotes.
     iv_mid reproduces the row's own mid by construction -> CALIBRATION, not validation.
  2. vol_neighbour            : vol interpolated (in log-strike) from the nearest lower and upper
     strikes of the same ticker / expiry / series, leaving this row's strike out.
  3. model_price              : CRR price at vol_neighbour (or at a Gate-1 approved vol, READY rows).
     This is the non-circular number: does the row's quote agree with its neighbours' vols?
     model_vs_quote = within_spread / below_bid / above_ask; error measured in half-spreads.
  4. diagnostics at iv_mid    : tree delta and gamma, European price at the same vol
     (early-exercise premium for American rows), convergence check n vs 2n steps.

Tree (CRR 1979, continuous dividend yield q, exercise style written down per row):
  dt = T/n, u = exp(sigma sqrt(dt)), d = 1/u, p = (exp((r-q)dt) - d)/(u - d)
  European: V = exp(-r dt)[p V_up + (1-p) V_down];  American: V = max(exercise, continuation)

Usage:
  python pricing_1.py --selftest
  python pricing_1.py --run runs/SPY_SPX_20261126T005500Z --gate1-approved
  python pricing_1.py --run runs/SPY_SPX_20261126T005500Z --gate1-approved --steps 300

Outputs (default: <run>/output/2_pricing/):
  CRR_prices.csv     one row per approved contract: inputs, IVs, model price, greeks, status
  CRR_summary.md     headline agreement, worst rows, smile snapshot, notes, limitations
  CRR_report.json    config, input hashes, Gate-1 record, counts, runtime, and the per expiry/series
                     put/call IV gap at spot (spot/forward diagnostic: put_call_gap_table, put_call_gap_flagged)
Exit code: 0 = completed (rows may still be unpriced), 1 = structural failure or Gate 1 not passed.
"""
import argparse, hashlib, json, sys, tempfile, time
from pathlib import Path

import numpy as np
import pandas as pd

CONFIG = {
    "n_steps": 200,          # tree steps for pricing and IV inversion
    "n_check": 400,          # second tree for the convergence check
    "iv_lo": 0.01, "iv_hi": 5.0,   # IV search range (same as Agent A's plausibility range)
    "iv_vol_tol": 1e-5,      # bisection stops when the vol bracket is this narrow
    "iv_band": True,         # also invert bid and ask -> IV band
    "put_call_gap_tol": 0.02,  # |call IV - put IV| nearest spot above this (2 vol pts) -> flagged
    "chunk": 3000,           # rows per vectorised tree pass (memory control)
}
METHOD = "CRR binomial tree"
PRICEABLE = {"READY", "INFER_IV"}
REQ_COLS = ["contractSymbol", "ticker", "expiry", "option_type", "series", "exercise_style",
            "multiplier", "strike_num", "spot_num", "T_years", "days_to_expiry",
            "risk_free_rate", "dividend_yield", "bid_num", "ask_num", "mid", "status",
            "approved_vol", "otm"]

B_HELP = {
    "PRICED": "IV found and model price computed from neighbouring-strike vol (or approved vol).",
    "IV_ONLY": "IV found, but no strike on one side in the same series: no neighbour vol, no model price.",
    "IV_NOT_FOUND": "Mid quote outside the CRR price range for vol in [iv_lo, iv_hi].",
    "INPUT_INVALID": "Row fails a consistency guard (status, OTM, days, numeric inputs); not priced.",
    "MODEL_INVALID": "Risk-neutral probability p outside (0,1) for this vol and step size.",
}
NOTE_HELP = {
    "TREE_NOT_CONVERGED": "n vs 2n prices differ by more than half the bid-ask spread.",
    "EARLY_EXERCISE_MATERIAL": "American minus European value (same vol) exceeds half the spread.",
    "IV_BAND_PARTIAL": "bid or ask could not be inverted (bid below the model's minimum price).",
    "OUTSIDE_SPREAD": "model price at neighbour vol is outside bid-ask (candidate for Agent D/E).",
    "PUT_CALL_IV_GAP": "this expiry's OTM put and call IVs nearest spot differ by more than "
                       "put_call_gap_tol: quotes and spot/forward disagree (stale spot, r or q).",
    "NEIGHBOUR_GAP_WIDE": "nearest neighbour strike is more than 5% of spot away; neighbour vol is weak.",
}
LIMITATIONS = [
    "iv_mid reproduces each row's own mid by construction: calibration, not validation (slide limitation 4).",
    "model_price uses vols from neighbouring strikes of the same snapshot: a consistency check across "
    "strikes, not out-of-sample evidence. Agent C (Black-Scholes) and Agent D (parity/convexity) supply "
    "the independent checks.",
    "Exercise style is written down per row from Agent A's product rule (plain equity/ETF tickers american, listed cash-settled indices european); "
    "it is an assumption, not retrieved per contract.",
    "Dividends are a continuous trailing yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX). Discrete "
    "ex-dividend dates are not modelled; with out-of-the-money rows only, the effect on early exercise is small "
    "but not zero.",
    "Yahoo quotes across strikes are not simultaneous: errors vs neighbour vol alternate in sign from strike "
    "to strike and do not shrink with more tree steps (tested n=200 vs 1000), so they are quote noise, "
    "not tree error. within_spread is therefore a strict test; within_2_half_spreads is also reported.",
    "Flat 13-week T-bill rate for all expiries; constant volatility inside each tree.",
    "Yahoo bid/ask carry no timestamp; quotes are treated as of retrieval time (Agent A checked European "
    "spot alignment with put-call parity; American-style tickers are not covered).",
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ reference tree (lecture form)
def binomial_reference(S0, K, u, d, R, n, call=True, american=False):
    """Plain scalar tree exactly as in Lecture 15: q = (R-d)/(u-d), V = [qVu+(1-q)Vd]/R,
    American adds max(exercise, continuation). R is the per-step gross rate."""
    q = (R - d) / (u - d)
    payoff = (lambda s: max(s - K, 0.0)) if call else (lambda s: max(K - s, 0.0))
    V = [payoff(S0 * u**j * d**(n - j)) for j in range(n + 1)]
    for i in range(n - 1, -1, -1):
        V = [(q * V[j + 1] + (1 - q) * V[j]) / R for j in range(i + 1)]
        if american:
            V = [max(V[j], payoff(S0 * u**j * d**(i - j))) for j in range(i + 1)]
    return V[0]


# ------------------------------------------------------------------ vectorised CRR tree
def crr_price(S, K, T, r, q, sigma, is_call, is_american, n, greeks=False):
    """Vectorised CRR over m options (1-D arrays of length m, one shared n).
    Returns dict: price, p, valid (+ delta, gamma when greeks=True)."""
    S, K, T, r, q, sigma = (np.asarray(x, float) for x in (S, K, T, r, q, sigma))
    is_call, is_am = np.asarray(is_call, bool), np.asarray(is_american, bool)
    dt = T / n
    u = np.exp(sigma * np.sqrt(dt))
    d = 1.0 / u
    p = (np.exp((r - q) * dt) - d) / (u - d)
    valid = np.isfinite(p) & (p > 0) & (p < 1)
    disc = np.exp(-r * dt)[:, None]
    pc, qc = p[:, None], (1 - p)[:, None]
    sign = np.where(is_call, 1.0, -1.0)[:, None]
    Kc, uc = K[:, None], u[:, None]
    j = np.arange(n + 1)
    St = S[:, None] * np.exp(np.log(u)[:, None] * (2 * j[None, :] - n))   # terminal nodes
    V = np.maximum(sign * (St - Kc), 0.0)
    any_am, amc = bool(is_am.any()), is_am[:, None]
    keep = {}
    for i in range(n - 1, -1, -1):
        V = disc * (pc * V[:, 1:i + 2] + qc * V[:, :i + 1])
        St = St[:, :i + 1] * uc                    # S_i[j] = S_{i+1}[j] * u
        if any_am:
            V = np.where(amc, np.maximum(V, sign * (St - Kc)), V)
        if greeks and i in (1, 2):
            keep[i] = (V.copy(), St.copy())
    out = {"price": V[:, 0], "p": p, "valid": valid}
    if greeks and n >= 2:
        (V1, S1), (V2, S2) = keep[1], keep[2]
        out["delta"] = (V1[:, 1] - V1[:, 0]) / (S1[:, 1] - S1[:, 0])
        d_up = (V2[:, 2] - V2[:, 1]) / (S2[:, 2] - S2[:, 1])
        d_dn = (V2[:, 1] - V2[:, 0]) / (S2[:, 1] - S2[:, 0])
        out["gamma"] = (d_up - d_dn) / ((S2[:, 2] - S2[:, 0]) / 2)
    return out


def crr_batch(cfg, n=None, greeks=False, **a):
    """crr_price in row chunks (keeps memory flat for ~10k rows x 400 steps)."""
    n = n or cfg["n_steps"]
    m, c = len(a["S"]), cfg["chunk"]
    parts = [crr_price(n=n, greeks=greeks, **{k: v[i:i + c] for k, v in a.items()}) for i in range(0, m, c)]
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]} if parts else {}


def implied_vol(target, S, K, T, r, q, is_call, is_am, cfg):
    """Vectorised bisection on sigma (CRR price is increasing in sigma).
    Returns (iv, code): code is FOUND / BELOW_RANGE / ABOVE_RANGE / NO_TARGET."""
    m = len(target)
    base = dict(S=S, K=K, T=T, r=r, q=q, is_call=is_call, is_american=is_am)
    lo, hi = np.full(m, cfg["iv_lo"]), np.full(m, cfg["iv_hi"])
    p_lo = crr_batch(cfg, sigma=lo, **base)["price"]
    p_hi = crr_batch(cfg, sigma=hi, **base)["price"]
    has = np.isfinite(target) & (target > 0)
    code = np.where(~has, "NO_TARGET", np.where(target < p_lo, "BELOW_RANGE",
                    np.where(target > p_hi, "ABOVE_RANGE", "FOUND")))
    act = code == "FOUND"
    while act.any():
        idx = np.where(act)[0]
        mid = 0.5 * (lo[idx] + hi[idx])
        pm = crr_batch(cfg, sigma=mid, **{k: v[idx] for k, v in base.items()})["price"]
        up = pm < target[idx]
        lo[idx[up]], hi[idx[~up]] = mid[up], mid[~up]
        act[idx[(hi[idx] - lo[idx]) <= cfg["iv_vol_tol"]]] = False
    return np.where(code == "FOUND", 0.5 * (lo + hi), np.nan), code


def neighbour_vol(df, iv):
    """Leave-one-strike-out vol: for each row, linear interpolation in log-strike between the IVs of
    the nearest lower and upper strikes of the SAME ticker/expiry/series/option type (own strike
    excluded). Same type only, so a put/call IV jump at spot (a spot or forward mismatch) is not
    bridged; it is reported separately by put_call_gap(). Returns (vol, gap), gap = widest
    neighbour distance / spot."""
    vol, gap = np.full(len(df), np.nan), np.full(len(df), np.nan)
    tmp = df[["ticker", "expiry", "series", "option_type", "strike_num", "spot_num"]].copy()
    tmp["iv"] = iv
    for _, g in tmp.groupby(["ticker", "expiry", "series", "option_type"], dropna=False):
        per_k = g.dropna(subset=["iv"]).groupby("strike_num")["iv"].mean()
        ks, vs = per_k.index.to_numpy(float), per_k.to_numpy(float)
        if len(ks) < 2:
            continue
        K = g["strike_num"].to_numpy(float)
        lo_i = np.searchsorted(ks, K, side="left") - 1      # largest strike strictly below K
        hi_i = np.searchsorted(ks, K, side="right")         # smallest strike strictly above K
        ok = (lo_i >= 0) & (hi_i < len(ks))
        kl, kh = ks[np.clip(lo_i, 0, len(ks) - 1)], ks[np.clip(hi_i, 0, len(ks) - 1)]
        vl, vh = vs[np.clip(lo_i, 0, len(ks) - 1)], vs[np.clip(hi_i, 0, len(ks) - 1)]
        with np.errstate(divide="ignore", invalid="ignore"):     # edge strikes (ok False) give 0/0; masked below
            w = np.log(K / kl) / np.log(kh / kl)
            pos = g.index.to_numpy()
            vol[pos] = np.where(ok, vl + w * (vh - vl), np.nan)
        gap[pos] = np.where(ok, np.maximum(K - kl, kh - K) / g["spot_num"].to_numpy(float), np.nan)
    return vol, gap


def put_call_gap(df, iv, tol):
    """Per ticker/expiry/series: IV of the OTM call nearest spot minus IV of the OTM put nearest spot.
    A smooth smile has a small gap; a large gap means quotes and spot/forward disagree (stale spot,
    wrong r or q). Diagnostic only: B does not change any input. Returns (table, per-row gap)."""
    tmp = df[["ticker", "expiry", "series", "option_type", "strike_num", "spot_num"]].copy()
    tmp["iv"] = iv
    rows, per_row = [], np.full(len(df), np.nan)
    for (t, e, s), g in tmp.dropna(subset=["iv"]).groupby(["ticker", "expiry", "series"], dropna=False):
        S0 = g["spot_num"].iloc[0]
        c, p = g[g.option_type == "call"], g[g.option_type == "put"]
        if c.empty or p.empty:
            continue
        cn = c.loc[(c.strike_num - S0).abs().idxmin()]
        pn = p.loc[(p.strike_num - S0).abs().idxmin()]
        gp = float(cn["iv"] - pn["iv"])
        rows.append(dict(ticker=t, expiry=e, series=s, put_strike=pn["strike_num"], put_iv=round(pn["iv"], 4),
                         call_strike=cn["strike_num"], call_iv=round(cn["iv"], 4),
                         gap_vol_pts=round(100 * gp, 2), flagged=abs(gp) > tol))
        m = ((df["ticker"] == t) & (df["expiry"] == e) & (df["series"].fillna("") == ("" if pd.isna(s) else s))).to_numpy()
        per_row[m] = gp
    return pd.DataFrame(rows), per_row


# ------------------------------------------------------------------ main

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


def default_out(run: Path) -> Path:
    """<run>/output/1_intake -> <run>/output/2_pricing (next to Agent C's BS files). Old layout: outputs/pricing/<name>."""
    if run.name == "1_intake" and run.parent.name == "output":
        return run.parent / "2_pricing"
    return Path("outputs/pricing") / run.name


def run_label(run: Path) -> str:
    """Top-level run folder name for reports (<run>/output/1_intake -> <run>)."""
    return run.resolve().parent.parent.name if (run.name == "1_intake" and run.parent.name == "output") else run.name


def find_run_dir(path: Path):
    if not path.is_dir():
        return None, f"input folder not found: {path}"
    if (path / "approved_rows.csv").exists():
        return path, None
    runs = sorted(p for p in path.glob("INPUT_run*") if (p / "approved_rows.csv").exists())
    if not runs:
        return None, f"no approved_rows.csv (or INPUT_run*/approved_rows.csv) under {path}"
    return runs[-1], None


def num(s):
    return pd.to_numeric(s, errors="coerce").to_numpy(float)


def price_run(inp: Path, out: Path = None, gate1_approved=False, cfg=CONFIG):
    t0 = time.time()
    cfg = dict(cfg)
    run, err = find_run_dir(inp)
    if err:
        print("STRUCTURAL FAILURE:", err)
        return 1
    out = out or default_out(run)
    src = run / "approved_rows.csv"
    report = {"run_folder": run_label(run), "method": METHOD, "input": str(src), "fatal": [],
              "input_sha256": {"approved_rows.csv": sha256(src)}}

    # ---- Gate 1 record (the human approves in conversation; the agent passes --gate1-approved)
    log_p = run / "validation_log.json"
    log_state = None
    rules = gate1_rules({})
    if log_p.exists():
        log = json.loads(log_p.read_text())
        report["input_sha256"]["validation_log.json"] = sha256(log_p)
        g1 = log.get("gate1") or {}
        log_state = g1.get("human_confirmation")
        rules = gate1_rules(log)
        report["gate1_rules"] = g1.get("rules")
        report["gate1_rows_proposed"] = g1.get("rows_proposed")
    confirmed = gate1_approved or str(log_state).lower() in ("approved", "confirmed", "yes", "true")
    report["gate1"] = {"validation_log_state": log_state, "approved_flag": bool(gate1_approved),
                       "passed": bool(confirmed)}
    if not confirmed:
        msg = (f"Gate 1 not passed: validation_log.json human_confirmation={log_state!r}. Ask the human to "
               f"approve the Gate-1 questions, then rerun with --gate1-approved.")
        print("STOPPED:", msg)
        return 1
    out.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(src, low_memory=False)
    miss = [c for c in REQ_COLS if c not in df.columns]
    if miss:
        report["fatal"] = [f"approved_rows.csv missing columns {miss}"]
        (out / "CRR_report.json").write_text(json.dumps(report, indent=2, default=str))
        print("STRUCTURAL FAILURE:", report["fatal"][0])
        return 1
    report["gate1_rules_applied"] = rules
    if len(df) == 0:
        report["fatal"] = [NO_ROWS]
        (out / "CRR_report.json").write_text(json.dumps(report, indent=2, default=str))
        print(NO_ROWS)
        return 1
    mism = rule_mismatch(df, rules)
    if mism:
        report["fatal"] = [f"approved_rows.csv does not match the approved Gate-1 rules ({mism}); "
                           "Agent A must re-run validate_inputs.py with the approved rules"]
        (out / "CRR_report.json").write_text(json.dumps(report, indent=2, default=str))
        print("STRUCTURAL FAILURE:", report["fatal"][0])
        return 1
    if report.get("gate1_rows_proposed") not in (None, len(df)):
        report.setdefault("warnings", []).append(
            f"approved_rows.csv has {len(df)} rows but validation_log proposed {report['gate1_rows_proposed']}")

    m = len(df)
    S, K, T = num(df["spot_num"]), num(df["strike_num"]), num(df["T_years"])
    r, q, days = num(df["risk_free_rate"]), num(df["dividend_yield"]), num(df["days_to_expiry"])
    bid, ask, mid = num(df["bid_num"]), num(df["ask_num"]), num(df["mid"])
    appr, mult = num(df["approved_vol"]), num(df["multiplier"])
    style = df["exercise_style"].astype(str).str.lower().to_numpy()
    is_call = (df["option_type"].astype(str).str.lower() == "call").to_numpy()
    is_am = style == "american"
    status_in = df["status"].astype(str).to_numpy()
    otm = df["otm"].astype(str).str.lower().isin(["true", "1"]).to_numpy()

    # ---- consistency guards: B re-checks, never silently re-filters
    b_status = np.full(m, "", dtype=object)
    b_reason = np.full(m, "", dtype=object)
    guards = [
        (~np.isin(status_in, list(PRICEABLE)), "intake status not INFER_IV/READY"),
        (~(np.isfinite(S) & (S > 0) & np.isfinite(K) & (K > 0) & np.isfinite(T) & (T > 0)),
         "spot/strike/T missing or non-positive"),
        (~(np.isfinite(r) & np.isfinite(q)), "rate or dividend yield missing"),
        (~(np.isfinite(bid) & np.isfinite(ask) & (bid > 0) & (ask >= bid) & np.isfinite(mid)),
         "no usable two-sided quote"),
        (~np.isin(style, ["american", "european"]), "exercise style unknown"),
    ]
    for mask, why in guards:
        hit = mask & (b_status == "")
        b_status[hit], b_reason[hit] = "INPUT_INVALID", why
    w = np.where(b_status == "")[0]

    cols = {k: np.full(m, np.nan) for k in
            ["iv_mid", "iv_bid", "iv_ask", "calib_residual", "vol_neighbour", "neighbour_gap",
             "vol_used", "model_price", "pricing_error", "error_half_spreads",
             "euro_price_same_vol", "early_ex_premium", "tree_delta", "tree_gamma",
             "risk_neutral_p", "price_check_2n", "conv_diff", "put_call_iv_gap"]}
    vs_quote = np.full(m, "", dtype=object)
    notes = [[] for _ in range(m)]
    pcg_table = pd.DataFrame()
    half = (ask - bid) / 2

    if len(w):
        A = dict(S=S[w], K=K[w], T=T[w], r=r[w], q=q[w], is_call=is_call[w])
        iv, code = implied_vol(mid[w], cfg=cfg, is_am=is_am[w], **A)
        cols["iv_mid"][w] = iv
        if cfg["iv_band"]:
            cols["iv_bid"][w], _ = implied_vol(bid[w], cfg=cfg, is_am=is_am[w], **A)
            cols["iv_ask"][w], _ = implied_vol(ask[w], cfg=cfg, is_am=is_am[w], **A)

        found = code == "FOUND"
        nf = w[~found]
        b_status[nf] = "IV_NOT_FOUND"
        b_reason[nf] = [f"{B_HELP['IV_NOT_FOUND']} ({c})" for c in code[~found]]

        # diagnostics at iv_mid (rows with an IV)
        g = w[found]
        if len(g):
            Ag = dict(S=S[g], K=K[g], T=T[g], r=r[g], q=q[g], sigma=iv[found], is_call=is_call[g])
            base = crr_batch(cfg, greeks=True, is_american=is_am[g], **Ag)
            chk = crr_batch(cfg, n=cfg["n_check"], is_american=is_am[g], **Ag)
            euro = crr_batch(cfg, is_american=np.zeros(len(g), bool), **Ag)
            cols["calib_residual"][g] = base["price"] - mid[g]
            cols["tree_delta"][g], cols["tree_gamma"][g] = base["delta"], base["gamma"]
            cols["risk_neutral_p"][g] = base["p"]
            cols["price_check_2n"][g] = chk["price"]
            cols["conv_diff"][g] = np.abs(chk["price"] - base["price"])
            cols["euro_price_same_vol"][g] = euro["price"]
            cols["early_ex_premium"][g] = np.where(is_am[g], base["price"] - euro["price"], 0.0)
            bad = ~base["valid"]
            b_status[g[bad]], b_reason[g[bad]] = "MODEL_INVALID", B_HELP["MODEL_INVALID"]

        # non-circular model price: neighbour-strike vol (approved vol for READY rows)
        nv, gap = neighbour_vol(df, cols["iv_mid"])
        cols["vol_neighbour"], cols["neighbour_gap"] = nv, gap
        pcg_table, cols["put_call_iv_gap"] = put_call_gap(df, cols["iv_mid"], cfg["put_call_gap_tol"])
        vu = np.where(status_in == "READY", appr, nv)
        pr = w[np.isfinite(vu[w]) & (b_status[w] == "")]
        if len(pr):
            mp = crr_batch(cfg, S=S[pr], K=K[pr], T=T[pr], r=r[pr], q=q[pr], sigma=vu[pr],
                           is_call=is_call[pr], is_american=is_am[pr])["price"]
            cols["vol_used"][pr], cols["model_price"][pr] = vu[pr], mp
            cols["pricing_error"][pr] = mp - mid[pr]
            cols["error_half_spreads"][pr] = (mp - mid[pr]) / half[pr]
            vs_quote[pr] = np.where(mp < bid[pr], "below_bid", np.where(mp > ask[pr], "above_ask", "within_spread"))
            b_status[pr], b_reason[pr] = "PRICED", B_HELP["PRICED"]
        rest = w[b_status[w] == ""]
        b_status[rest], b_reason[rest] = "IV_ONLY", B_HELP["IV_ONLY"]

        for i in w:
            if np.isfinite(cols["conv_diff"][i]) and cols["conv_diff"][i] > half[i]:
                notes[i].append("TREE_NOT_CONVERGED")
            if is_am[i] and np.isfinite(cols["early_ex_premium"][i]) and cols["early_ex_premium"][i] > half[i]:
                notes[i].append("EARLY_EXERCISE_MATERIAL")
            if cfg["iv_band"] and b_status[i] != "IV_NOT_FOUND" and not (
                    np.isfinite(cols["iv_bid"][i]) and np.isfinite(cols["iv_ask"][i])):
                notes[i].append("IV_BAND_PARTIAL")
            if vs_quote[i] in ("below_bid", "above_ask"):
                notes[i].append("OUTSIDE_SPREAD")
            if np.isfinite(cols["put_call_iv_gap"][i]) and abs(cols["put_call_iv_gap"][i]) > cfg["put_call_gap_tol"]:
                notes[i].append("PUT_CALL_IV_GAP")
            if np.isfinite(cols["neighbour_gap"][i]) and cols["neighbour_gap"][i] > 0.05:
                notes[i].append("NEIGHBOUR_GAP_WIDE")

    # ---------------- CRR_prices.csv
    res = pd.DataFrame({
        "id": df["contractSymbol"], "ticker": df["ticker"], "expiry": df["expiry"],
        "series": df["series"], "option_type": df["option_type"],
        "method": METHOD, "n_steps": cfg["n_steps"],
        "exercise_style_assumed": style,
        "vol_source": np.where(status_in == "READY", "gate1_approved", "neighbour_strikes"),
        "spot": S, "strike": K, "T_years": T, "days_to_expiry": days, "r": r, "q": q,
        "bid": bid, "ask": ask, "mid": mid, "half_spread": half, "multiplier": mult})
    for k, v in cols.items():
        res[k] = v
    res["iv_band_width"] = res["iv_ask"] - res["iv_bid"]
    res["model_vs_quote"] = vs_quote
    res["model_price_per_contract"] = res["model_price"] * mult
    res["mid_per_contract"] = mid * mult
    res["b_status"], res["b_reason"] = b_status, b_reason
    res["b_notes"] = [";".join(x) for x in notes]
    res["intake_reason_codes"] = df.get("reason_codes", pd.Series([""] * m)).fillna("")
    res.to_csv(out / "CRR_prices.csv", index=False)

    # ---------------- CRR_summary.md
    priced = res[res["b_status"] == "PRICED"]
    L = [f"# Agent B - CRR binomial pricing of {run_label(run)}\n",
         f"Input: `approved_rows.csv` ({m} rows, sha256 {report['input_sha256']['approved_rows.csv'][:12]}...). "
         f"Gate 1: {'passed' if confirmed else 'NOT passed'} (log state: {log_state}, "
         f"--gate1-approved: {bool(gate1_approved)}).\n",
         f"Model: CRR tree, n={cfg['n_steps']} (check n={cfg['n_check']}), continuous dividend yield, "
         f"exercise style per row (from Agent A). IV search [{cfg['iv_lo']}, {cfg['iv_hi']}].\n",
         "## Status counts", "```",
         res.groupby(["ticker", "b_status"]).size().unstack(fill_value=0).to_string(), "```"]
    L += [f"- **{s}**: {h}" for s, h in B_HELP.items() if (res["b_status"] == s).any()]

    if len(priced):
        L += ["\n## Headline: does each quote agree with its neighbours' vols?",
              "Model price = CRR at the vol interpolated from the neighbouring strikes (own strike left out).",
              "```"]
        hd = priced.groupby(["ticker", "option_type"]).agg(
            rows=("id", "size"),
            within_spread=("model_vs_quote", lambda s: f"{(s == 'within_spread').mean():.1%}"),
            within_2_half_spreads=("error_half_spreads", lambda s: f"{(s.abs() <= 2).mean():.1%}"),
            median_abs_err_half_spreads=("error_half_spreads", lambda s: round(float(s.abs().median()), 2)),
            median_abs_err_usd=("pricing_error", lambda s: round(float(s.abs().median()), 4)))
        L += [hd.to_string(), "```"]
        worst = priced.reindex(priced["error_half_spreads"].abs().sort_values(ascending=False).index).head(10)
        L += ["\nLargest disagreements (error in half-spreads; candidates for Agent D / E):", "```",
              worst[["id", "strike", "bid", "ask", "model_price", "iv_mid", "vol_neighbour",
                     "error_half_spreads"]].round(4).to_string(index=False), "```"]

    if len(pcg_table):
        fl = pcg_table[pcg_table["flagged"]]
        L += ["\n## Put/call IV gap at spot (data-consistency diagnostic)",
              f"OTM call IV minus OTM put IV at the strikes nearest spot. {len(fl)} of {len(pcg_table)} "
              f"expiry/series groups exceed {100 * cfg['put_call_gap_tol']:.0f} vol points. A large gap usually means "
              "the spot (or r, q) does not match the option quotes; Agent A's parity timing check covers European-style tickers only.",
              "```", pcg_table.groupby("ticker")["gap_vol_pts"].describe()[["count", "mean", "min", "max"]]
              .round(2).to_string(), "```"]
        if len(fl):
            L += ["Flagged groups:", "```", fl.drop(columns="flagged").to_string(index=False), "```"]
    ivr = res[res["iv_mid"].notna()]
    if len(ivr):
        L += ["\n## Implied-vol snapshot (mid IV of the strike nearest spot, per expiry and series)", "```"]
        rows = []
        for (t, e, s), gdf in ivr.groupby(["ticker", "expiry", "series"]):
            atm = gdf.iloc[(gdf["strike"] / gdf["spot"] - 1).abs().argsort()[:1]]
            rows.append(dict(ticker=t, expiry=e, series=s, rows=len(gdf),
                             atm_strike=float(atm["strike"].iloc[0]),
                             atm_iv=round(float(atm["iv_mid"].iloc[0]), 4),
                             iv_min=round(float(gdf["iv_mid"].min()), 4),
                             iv_max=round(float(gdf["iv_mid"].max()), 4),
                             median_iv_band=round(float(gdf["iv_band_width"].median()), 4)))
        L += [pd.DataFrame(rows).to_string(index=False), "```"]

    am = res[(res["exercise_style_assumed"] == "american") & res["early_ex_premium"].notna()]
    if len(am):
        L += ["\n## Early-exercise premium (American minus European at the same vol)", "```",
              am.groupby("option_type")["early_ex_premium"].describe()[["count", "mean", "50%", "max"]]
              .round(5).to_string(), "```"]

    nc = pd.Series([n for x in notes for n in x]).value_counts()
    if len(nc):
        L += ["\n## Notes (information only)"] + [f"- {k}: {v} rows. {NOTE_HELP.get(k, '')}" for k, v in nc.items()]
    L += ["\n## Limitations (carry to Agent E)"] + [f"- {x}" for x in LIMITATIONS]
    L += ["\n## Output columns (key ones)",
          "- `iv_mid`, `iv_bid`, `iv_ask`: CRR implied vols from the quotes (calibration).",
          "- `vol_neighbour`, `model_price`, `model_vs_quote`, `error_half_spreads`: non-circular check.",
          "- `euro_price_same_vol`, `early_ex_premium`: for comparison with Agent C (Black-Scholes, European).",
          "- `tree_delta`, `tree_gamma`, `conv_diff`: tree diagnostics.",
          "- `b_status`, `b_reason`, `b_notes`: per-row outcome for Agent E."]
    (out / "CRR_summary.md").write_text("\n".join(L) + "\n")

    report.update(config=cfg, n_rows=m, n_attempted=int(len(w)),
                  b_status_counts=res["b_status"].value_counts().to_dict(),
                  b_status_by_ticker={t: g["b_status"].value_counts().to_dict() for t, g in res.groupby("ticker")},
                  within_spread_share=(float((priced["model_vs_quote"] == "within_spread").mean())
                                       if len(priced) else None),
                  note_counts=nc.to_dict(), limitations=LIMITATIONS,
                  put_call_gap_flagged=(pcg_table[pcg_table["flagged"]].to_dict("records") if len(pcg_table) else []),
                  put_call_gap_table=(pcg_table.to_dict("records") if len(pcg_table) else []),
                  runtime_seconds=round(time.time() - t0, 1))
    (out / "CRR_report.json").write_text(json.dumps(report, indent=2, default=str))
    print(f"Priced {len(w)} of {m} approved rows from {run_label(run)} in {report['runtime_seconds']}s -> {out}")
    print(res.groupby(["ticker", "b_status"]).size().unstack(fill_value=0).to_string())
    return 0


# ------------------------------------------------------------------ self-test
def _bs(S, K, T, r, q, sig, call):
    from math import erf, exp, log, sqrt
    N = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
    d1 = (log(S / K) + (r - q + sig * sig / 2) * T) / (sig * sqrt(T)); d2 = d1 - sig * sqrt(T)
    return (S * exp(-q * T) * N(d1) - K * exp(-r * T) * N(d2)) if call else \
           (K * exp(-r * T) * N(-d2) - S * exp(-q * T) * N(-d1))


def _one(**k):
    n = k.pop("n")
    return float(crr_price(n=n, **{x: np.atleast_1d(v) for x, v in k.items()})["price"][0])


def selftest():
    # 1) Lecture 15 two-step examples (u=1.2, d=0.8, R=1.05, K=100)
    assert abs(binomial_reference(100, 100, 1.2, 0.8, 1.05, 2, call=True) - 15.59) < 0.01
    assert abs(binomial_reference(100, 100, 1.2, 0.8, 1.05, 2, call=False, american=True) - 7.99) < 0.01
    # 2) vectorised CRR == lecture-form tree for the same u, d, R
    S, K, T, r, sig, n = 100.0, 95.0, 0.5, 0.04, 0.25, 50
    dt = T / n; u = np.exp(sig * np.sqrt(dt))
    for call in (True, False):
        for am in (False, True):
            v = _one(S=S, K=K, T=T, r=r, q=0.0, sigma=sig, is_call=call, is_american=am, n=n)
            ref = binomial_reference(S, K, u, 1 / u, np.exp(r * dt), n, call=call, american=am)
            assert abs(v - ref) < 1e-9, (call, am, v, ref)
    # 3) European CRR -> Black-Scholes (Lecture 15: C=10.45, P=5.57), also with dividends
    c = _one(S=100, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=True, is_american=False, n=1000)
    p = _one(S=100, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=False, is_american=False, n=1000)
    assert abs(c - 10.45) < 0.01 and abs(p - 5.57) < 0.01, (c, p)
    for call in (True, False):
        b = _bs(7200, 7300, 0.05, 0.0409, 0.0105, 0.15, call)
        t = _one(S=7200, K=7300, T=0.05, r=0.0409, q=0.0105, sigma=0.15, is_call=call, is_american=False, n=2000)
        assert abs(t - b) < 0.05, (call, t, b)
    # 4) American >= European; no-dividend American call == European
    pa = _one(S=90, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=False, is_american=True, n=500)
    pe = _one(S=90, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=False, is_american=False, n=500)
    assert pa > pe and pa >= 10 - 1e-9
    ca = _one(S=100, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=True, is_american=True, n=500)
    ce = _one(S=100, K=100, T=1, r=0.05, q=0, sigma=0.2, is_call=True, is_american=False, n=500)
    assert abs(ca - ce) < 1e-9
    # 5) European put-call parity on the tree
    c = _one(S=720, K=730, T=0.05, r=0.0409, q=0.0105, sigma=0.18, is_call=True, is_american=False, n=300)
    p = _one(S=720, K=730, T=0.05, r=0.0409, q=0.0105, sigma=0.18, is_call=False, is_american=False, n=300)
    assert abs((c - p) - (720 * np.exp(-0.0105 * 0.05) - 730 * np.exp(-0.0409 * 0.05))) < 1e-8
    # 6) IV round trip and out-of-range target
    sig4 = np.array([0.15, 0.35, 0.8, 0.2])
    a = dict(S=np.full(4, 720.0), K=np.array([700., 740., 720., 720.]), T=np.full(4, 0.05),
             r=np.full(4, 0.0409), q=np.full(4, 0.0105), is_call=np.array([False, True, True, False]))
    am4 = np.array([True, True, False, False])
    px = crr_price(sigma=sig4, is_american=am4, n=CONFIG["n_steps"], **a)["price"]
    px[3] = 1e-4
    iv, code = implied_vol(px, cfg=CONFIG, is_am=am4, **a)
    assert np.allclose(iv[:3], sig4[:3], atol=1e-4), iv
    assert list(code) == ["FOUND", "FOUND", "FOUND", "BELOW_RANGE"], code

    # 7) end-to-end on a synthetic approved_rows.csv with a known smile
    tmp = Path(tempfile.mkdtemp())
    def quiet_call(fn, *a, **kw):
        old = sys.stdout; sys.stdout = open(tmp / "log.txt", "a")
        try:
            return fn(*a, **kw)
        finally:
            sys.stdout.close(); sys.stdout = old
    run = tmp / "intake" / "INPUT_run20261124T150600Z"
    run.mkdir(parents=True)
    smile = lambda k, s0: 0.16 + 0.8 * np.log(k / s0) ** 2 - 0.25 * np.log(k / s0)
    rows = []
    def add(tk, root, series, style, S0, exp, T, Ks, typ):
        sig = smile(Ks, S0)
        prc = crr_price(S=np.full(len(Ks), S0), K=Ks, T=np.full(len(Ks), T), r=np.full(len(Ks), 0.0409),
                        q=np.full(len(Ks), 0.0105), sigma=sig, is_call=np.full(len(Ks), typ == "call"),
                        is_american=np.full(len(Ks), style == "american"), n=CONFIG["n_steps"])["price"]
        for k, pz in zip(Ks, prc):
            hs = max(0.01, 0.02 * pz)
            rows.append(dict(contractSymbol=f"{root}{exp[2:4]}{exp[5:7]}{exp[8:]}{typ[0].upper()}{int(k*1000):08d}",
                             ticker=tk, expiry=exp, option_type=typ, series=series, exercise_style=style,
                             settlement="x", multiplier=100.0, strike_num=k, spot_num=S0, T_years=T,
                             days_to_expiry=T * 365, risk_free_rate=0.0409, dividend_yield=0.0105,
                             bid_num=round(pz - hs, 4), ask_num=round(pz + hs, 4), mid=round(pz, 4),
                             rel_spread=2 * hs / pz, status="INFER_IV", vol_route="infer_from_quote",
                             approved_vol=np.nan, vendor_iv_reference=np.nan, reason_codes="",
                             source_folder=f"{tk}/{exp}", moneyness=k / S0, otm=True))
    add("SPY", "SPY", "PM", "american", 720.0, "2026-12-18", 0.066, np.arange(690., 721., 5.), "put")
    add("SPY", "SPY", "PM", "american", 720.0, "2026-12-18", 0.066, np.arange(720., 751., 5.), "call")
    add("^SPX", "SPXW", "PM", "european", 7200.0, "2026-12-18", 0.066, np.arange(7000., 7201., 25.), "put")
    add("^SPX", "SPX", "AM", "european", 7200.0, "2026-12-18", 0.0655, np.arange(7000., 7201., 50.), "put")
    d = pd.DataFrame(rows)
    d.loc[d.contractSymbol == "SPY261218P00700000", "mid"] *= 1.5          # bad quote -> outside spread
    d.loc[d.contractSymbol == "SPY261218P00700000", ["bid_num", "ask_num"]] = \
        d.loc[d.contractSymbol == "SPY261218P00700000", ["mid"]].to_numpy() * np.array([0.98, 1.02])
    extra = d.iloc[[0]].copy(); extra["contractSymbol"] = "SPY261218P00650000"; extra["otm"] = False
    pd.concat([d, extra], ignore_index=True).to_csv(run / "approved_rows.csv", index=False)
    (run / "validation_log.json").write_text(json.dumps(
        {"gate1": {"human_confirmation": "approved", "rules": {"min_days": 2.0, "otm_only": True}}}))
    # v1.2: an ITM row under an OTM-only rule means approved_rows.csv does not match Gate 1 -> price nothing
    assert quiet_call(price_run, tmp / "intake", tmp / "bm", gate1_approved=True) == 1
    assert not (tmp / "bm" / "CRR_prices.csv").exists()
    assert "does not match the approved Gate-1 rules" in json.loads((tmp / "bm" / "CRR_report.json").read_text())["fatal"][0]
    # v1.2 regression (Alicia, 2026-12-15 run): rules min_days=1 -> a 1.7-day row is priced, not rejected
    short = d[d.ticker == "SPY"].copy()
    short["days_to_expiry"] = 1.7; short["T_years"] = 1.7 / 365
    short.to_csv(run / "approved_rows.csv", index=False)
    (run / "validation_log.json").write_text(json.dumps(
        {"gate1": {"human_confirmation": "approved", "rules": {"min_days": 1.0, "otm_only": True}}}))
    assert quiet_call(price_run, tmp / "intake", tmp / "b1", gate1_approved=True) == 0
    r1 = pd.read_csv(tmp / "b1" / "CRR_prices.csv")
    assert not (r1.b_status == "INPUT_INVALID").any() and r1["iv_mid"].notna().all(), r1.b_status.value_counts()
    rep1 = json.loads((tmp / "b1" / "CRR_report.json").read_text())
    assert rep1["gate1_rules_applied"]["min_days"] == 1.0
    # v1.2: in-the-money rows approved with --include-itm (otm_only False) are priced
    itm = pd.concat([d[d.ticker == "SPY"], extra], ignore_index=True)
    itm.to_csv(run / "approved_rows.csv", index=False)
    (run / "validation_log.json").write_text(json.dumps(
        {"gate1": {"human_confirmation": "approved", "rules": {"min_days": 2.0, "otm_only": False}}}))
    assert quiet_call(price_run, tmp / "intake", tmp / "bi", gate1_approved=True) == 0
    ri = pd.read_csv(tmp / "bi" / "CRR_prices.csv").set_index("id")
    assert ri.loc["SPY261218P00650000", "b_status"] != "INPUT_INVALID"
    # v1.2: no approved rows -> clear stop, nothing priced
    d.iloc[0:0].to_csv(run / "approved_rows.csv", index=False)
    assert quiet_call(price_run, tmp / "intake", tmp / "be", gate1_approved=True) == 1
    assert not (tmp / "be" / "CRR_prices.csv").exists()
    d.to_csv(run / "approved_rows.csv", index=False)
    (run / "validation_log.json").write_text(json.dumps(
        {"config": {"gate1_min_days": 2.0}, "gate1": {"human_confirmation": "pending", "rows_proposed": len(d)}}))

    def quiet(fn, *a, **k):
        old = sys.stdout; sys.stdout = open(tmp / "log.txt", "a")
        try:
            return fn(*a, **k)
        finally:
            sys.stdout.close(); sys.stdout = old
    assert quiet(price_run, tmp / "intake", tmp / "b0") == 1                     # Gate 1 pending -> stop
    assert not (tmp / "b0" / "CRR_prices.csv").exists()
    assert quiet(price_run, tmp / "intake", tmp / "b", gate1_approved=True) == 0
    r = pd.read_csv(tmp / "b" / "CRR_prices.csv").set_index("id")
    assert len(r) == len(d)                                                     # nothing dropped
    assert abs(r.loc["SPY261218P00710000", "iv_mid"] - smile(710, 720)) < 2e-3
    ok = r[(r.b_status == "PRICED") & (r.index != "SPY261218P00700000")
           & ~r.index.isin(["SPY261218P00695000", "SPY261218P00705000"])]   # neighbours of the bad quote
    assert (ok["model_vs_quote"] == "within_spread").mean() > 0.9, ok["model_vs_quote"].value_counts()
    assert r.loc["SPY261218P00700000", "model_vs_quote"] == "below_bid"     # bad quote caught by neighbours
    # edge strikes have no neighbour on one side -> IV_ONLY
    assert r.loc["SPY261218P00690000", "b_status"] == "IV_ONLY"
    # AM and PM SPX series are separate smiles: AM 7100 uses AM neighbours only
    am_row = r.loc["SPX261218P07100000"]
    assert am_row["b_status"] == "PRICED" and abs(am_row["neighbour_gap"] - 50 / 7200) < 1e-9, am_row[["b_status", "neighbour_gap"]]
    assert (r.loc[r.exercise_style_assumed == "european", "early_ex_premium"].dropna() == 0).all()
    assert (r.loc[r.exercise_style_assumed == "american", "early_ex_premium"].dropna() >= -1e-12).all()
    assert "Limitations" in (tmp / "b" / "CRR_summary.md").read_text()
    gp = pd.DataFrame(json.loads((tmp / "b" / "CRR_report.json").read_text())["put_call_gap_table"])
    assert not (tmp / "b" / "CRR_put_call_gap.csv").exists()
    assert not gp.loc[gp.ticker == "SPY", "flagged"].any(), gp     # smooth synthetic smile -> no gap
    # 8) put/call IV jump at spot is flagged (puts 27%, calls 20.5%: like SPY in the 2026-11-24 run)
    t8 = pd.DataFrame(dict(ticker="SPY", expiry="2026-11-30", series="PM", spot_num=720.28,
                           option_type=["put", "put", "call", "call"], strike_num=[719., 720., 721., 722.]))
    tab, per = put_call_gap(t8, np.array([0.268, 0.271, 0.205, 0.208]), 0.02)
    assert bool(tab["flagged"].iloc[0]) and abs(per[0] + 0.066) < 1e-9
    assert price_run(tmp / "nope", gate1_approved=True) == 1
    print("SELFTEST PASSED")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, default=None,
                    help="top-level run folder from fetch_data.py: reads <run>/output/1_intake, writes <run>/output/2_pricing")
    ap.add_argument("--input", type=Path, default=Path("outputs/intake"),
                    help="(old form) folder with approved_rows.csv, or its parent (latest INPUT_run* used)")
    ap.add_argument("--out", type=Path, default=None, help="default: <run>/output/2_pricing")
    ap.add_argument("--gate1-approved", action="store_true",
                    help="the human approved Gate 1 in conversation (required unless the log says confirmed)")
    ap.add_argument("--steps", type=int, default=None, help=f"tree steps (default {CONFIG['n_steps']})")
    ap.add_argument("--no-iv-band", action="store_true", help="skip bid/ask IV inversion (faster)")
    ap.add_argument("--selftest", action="store_true")
    a, _unknown = ap.parse_known_args()   # ignore extra args injected by Jupyter
    cfg = dict(CONFIG)
    if a.steps:
        cfg["n_steps"], cfg["n_check"] = a.steps, 2 * a.steps
    if a.no_iv_band:
        cfg["iv_band"] = False
    _in = (a.run / "output" / "1_intake") if a.run else a.input
    code = selftest() if a.selftest else price_run(_in, a.out, a.gate1_approved, cfg)
    if "ipykernel" in sys.modules:
        print("exit code:", code)
    else:
        sys.exit(code)
