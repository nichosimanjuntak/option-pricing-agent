#!/usr/bin/env python3
"""
reconcile.py - Agent E (Reconciler) for the "Options Pricing with AI Agents" workflow.

Merges the outputs of
    Agent A  validate_inputs.py approved_rows.csv, validated_inputs.csv (held-back rows: approved == False)
    Agent B  pricing_1.py        CRR_prices.csv   (+ CRR_report.json)
    Agent C  pricing_2.py        BS_prices.csv    (+ BS_report.json)
    Agent D  checks.py           checks_D.csv     (+ checks_D_log.json)
into one decision table: one row per contract (approved AND held back), each with
    category, finding, action, evidence, limitation, review_priority.

E classifies; it never fixes. It does not change spot, r, q, quotes or any B/C/D value,
does not re-price, and never drops a row. Input problems (e.g. a spot that disagrees
with the option quotes) are escalated to Gate 2 as questions for the human.

Usage
    python scripts/reconcile.py --run runs/SPY_SPX_20261126T005500Z
    (reads <run>/output/1_intake (A), 2_pricing (B, C) and 3_check (D); writes <run>/output/4_reconcile;
     override with --run-dir / --pricing-dir / --check-dir)
    python scripts/reconcile.py --run-dir ... --crr path/CRR_prices.csv --bs path/BS_prices.csv --checks path/checks_D.csv
    python scripts/reconcile.py --selftest          # built-in unit tests on synthetic rows

Outputs (default <run>/output/4_reconcile/)
    decision_table.csv     every contract, one row each
    reconcile_summary.md   counts, agreement matrix, SPY/SPX forward table, top rows to review, Gate 2 questions
    reconcile_log.json     input hashes, config, counts, integrity results

Exit code 0 = ok, 2 = integrity failure (outputs are still written for inspection, marked FAILED).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

VERSION = "1.2.0"

# ----------------------------------------------------------------------------- config
DEFAULTS = {
    "model_tol_hs": 2.0,          # B is "off" if |model - quote| > this many half-spreads
    "fwd_gap_pct": 0.10,          # chain spot gap (D, parity-implied vs file) above this % = forward mismatch
    "iv_gap_volpts": 0.5,         # B vs C IV disagreement (vol points) that is flagged METHOD_DIVERGENCE
    "top_n": 20,                  # rows listed in the summary for review
}

CATEGORY_ORDER = [
    "QUOTE_ARBITRAGE",
    "INPUT_FORWARD_MISMATCH",
    "MODELS_DISAGREE_WITH_QUOTE",
    "ONE_MODEL_FLAG",
    "UNTESTED",
    "CONSISTENT_D_WARN",
    "CONSISTENT",
    "HELD_BACK",
]

PRIORITY = {
    "QUOTE_ARBITRAGE": "1-high",
    "INPUT_FORWARD_MISMATCH": "1-high",
    "MODELS_DISAGREE_WITH_QUOTE": "2-medium",
    "ONE_MODEL_FLAG": "3-low",
    "UNTESTED": "3-low",
    "CONSISTENT_D_WARN": "4-none",
    "CONSISTENT": "4-none",
    "HELD_BACK": "5-not-priced",
}

ACTION = {
    "QUOTE_ARBITRAGE": "Do not use the B/C price, IV or Greeks. Treat the quote as unreliable: "
                       "re-fetch it in a second snapshot or exclude it.",
    "INPUT_FORWARD_MISMATCH": "Gate 2 decision: re-run Agent A with a synchronised spot (re-fetched, or "
                              "parity-implied as a declared rule), or accept with IV/Greeks marked biased. "
                              "Do not use IV/Greeks as-is.",
    "MODELS_DISAGREE_WITH_QUOTE": "Review: the quote is arbitrage-free (D) but both pricers say it does not fit "
                                  "its neighbours' volatility (smile kink or stale quote). Use with caution.",
    "ONE_MODEL_FLAG": "Low-priority review: only one pricer finds the quote off its neighbours; the other "
                      "and D do not.",
    "UNTESTED": "Accept with limited evidence: IV is calibrated to the quote, but no neighbour-strike "
                "(out-of-sample) test was possible.",
    "CONSISTENT_D_WARN": "Accept with limitation: both pricers fit the neighbours, D passes at bid/ask but "
                         "warns at mid.",
    "CONSISTENT": "Accept: arbitrage-consistent (D) and both pricers fit the neighbouring strikes.",
}

HOLD_ACTION = [  # (substring in hold_reason, action) - first match wins
    ("STATUS_ASK", "Human must supply/confirm the missing item (quote, contract root/series) before it can be priced."),
    ("STATUS_FLAG", "Quote violates a no-arbitrage bound or is crossed: re-fetch; do not price as-is."),
    ("STATUS_EXCLUDE", "No usable two-sided market (zero bid / wide spread): no action; stays unpriced."),
    ("RULE_NEAR_EXPIRY", "Out of scope by Gate 1 rule (<2 days to expiry). Re-run A with a lower --min-days only if needed."),
    ("RULE_IN_THE_MONEY", "Out of scope by Gate 1 rule (OTM/ATM only). Re-run A with --include-itm if ITM coverage "
                          "(and parity partners for D) is needed."),
]

GLOBAL_LIMITS = ("Flat 13-week T-bill rate; trailing dividend yield (an index uses its ETF proxy's yield, e.g. SPY for ^SPX); discrete dividends not modelled; "
                 "one untimestamped Yahoo snapshot.")


# ----------------------------------------------------------------------------- helpers
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_file(name: str, search_dirs: list, explicit: str | None) -> Path | None:
    """Explicit path wins. Otherwise search each folder recursively, in order (run dir, then pricing dir)."""
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"{name}: given path does not exist: {p}")
        return p
    for d in search_dirs:
        if d is None or not Path(d).is_dir():
            continue
        hits = sorted(h for h in Path(d).rglob(name) if "reconcile" not in h.parts[-2])
        if len(hits) > 1:
            raise RuntimeError(f"{name}: found {len(hits)} candidates, pass the path explicitly: {[str(h) for h in hits]}")
        if hits:
            return hits[0]
    return None


def load_json(p: Path | None) -> dict:
    if p is None:
        return {}
    with open(p) as f:
        return json.load(f)


def fmt(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "na"
    return f"{x:+.{nd}f}" if isinstance(x, (float, np.floating)) else str(x)


def has_note(s, note: str) -> bool:
    return isinstance(s, str) and note in s.split(";")


# ----------------------------------------------------------------------------- core classification
def forward_table(d_log: dict, c_report: dict, b_report: dict, fwd_gap_pct: float) -> pd.DataFrame:
    """Per (ticker, expiry, series): D chain spot gap, C ATM IV gap, B put/call IV gap, and the mismatch decision."""
    d = pd.DataFrame(d_log.get("chain_forwards", []))
    c = pd.DataFrame(c_report.get("forward_check", []))
    b = pd.DataFrame(b_report.get("put_call_gap_flagged", []))
    key = ["ticker", "expiry", "series"]
    frames = []
    if not d.empty:
        # v1.1: the decisive gap is how far the Gate-1 spot lies OUTSIDE the spot range
        # the quotes allow at their bid/ask (American: parity bounds, so early exercise
        # cannot trigger it). The mid-implied gap is kept as a diagnostic only.
        d = d.rename(columns={"spot_gap_pct": "mid_gap_pct"})
        if "spot_outside_feasible_pct" in d:
            d["spot_gap_pct"] = d["spot_outside_feasible_pct"]
        else:                                   # D log from v1.0: no feasibility field
            d["spot_gap_pct"] = np.nan
        if "parity_basis" not in d:
            d["parity_basis"] = ""
        frames.append(d[key + ["spot_gap_pct", "mid_gap_pct", "spot_implied", "spot_file", "pairs",
                               "parity_basis"]])
    if not c.empty:
        frames.append(c[key + ["atm_iv_gap", "forward_check"]])
    if not b.empty:
        frames.append(b[key + ["gap_vol_pts"]].rename(columns={"gap_vol_pts": "b_gap_vol_pts"}))
    if not frames:
        return pd.DataFrame(columns=key + ["fwd_mismatch", "fwd_basis"])
    out = frames[0]
    for f in frames[1:]:
        out = out.merge(f, on=key, how="outer")
    for col in ["spot_gap_pct", "mid_gap_pct", "parity_basis", "atm_iv_gap", "forward_check", "b_gap_vol_pts"]:
        if col not in out:
            out[col] = np.nan
    # chains without a D row inherit their ticker's parity basis (exercise style)
    basis = out[out["parity_basis"].astype(str).str.len() > 0].groupby("ticker")["parity_basis"].first()
    nob = out["parity_basis"].isna() | (out["parity_basis"].astype(str).isin(["", "nan"]))
    out.loc[nob, "parity_basis"] = out.loc[nob, "ticker"].map(basis)
    # ticker-level median D gap, used where a chain has no D estimate
    tick_med = out.groupby("ticker")["spot_gap_pct"].median()
    out["ticker_median_gap_pct"] = out["ticker"].map(tick_med)

    def decide(r):
        if pd.notna(r.spot_gap_pct):
            return abs(r.spot_gap_pct) > fwd_gap_pct, "D bid/ask parity range"
        # C's ATM IV test is European; on an American chain early exercise alone can trip it
        if r.forward_check == "FORWARD_MISMATCH" and str(r.parity_basis).startswith("European"):
            return True, "C ATM put/call IV"
        if pd.notna(r.ticker_median_gap_pct):
            return abs(r.ticker_median_gap_pct) > fwd_gap_pct, "D ticker median"
        return False, "not testable"

    dec = out.apply(decide, axis=1, result_type="expand")
    out["fwd_mismatch"], out["fwd_basis"] = dec[0].astype(bool), dec[1]
    return out.sort_values(key).reset_index(drop=True)


def classify(m: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """m = approved rows merged with B, C, D and the forward table. Adds category + flags. Pure function (tested)."""
    m = m.copy()
    b_tested = m["b_status"].eq("PRICED") & m["crr_err_hs"].notna()
    c_tested = m["c_loo_status"].isin(["LOO_INSIDE", "LOO_WITHIN_QUOTE_NOISE", "LOO_OUTSIDE"])
    b_off = b_tested & (m["crr_err_hs"].abs() > cfg["model_tol_hs"])
    c_off = m["c_loo_status"].eq("LOO_OUTSIDE")
    d_fail = m["d_overall"].eq("FAIL")
    fwd = m["fwd_mismatch"].fillna(False).astype(bool)

    m["b_tested"], m["c_tested"], m["b_off"], m["c_off"] = b_tested, c_tested, b_off, c_off
    m["category"] = np.select(
        [d_fail, fwd, b_off & c_off, b_off ^ c_off, ~(b_tested & c_tested), m["d_overall"].eq("WARN")],
        ["QUOTE_ARBITRAGE", "INPUT_FORWARD_MISMATCH", "MODELS_DISAGREE_WITH_QUOTE", "ONE_MODEL_FLAG",
         "UNTESTED", "CONSISTENT_D_WARN"],
        default="CONSISTENT",
    )

    # B vs C: same quote -> IV should match for European; for American, CRR IV <= BS IV (early-exercise value)
    american = m["exercise_style"].str.lower().eq("american")
    ivgap = (m["crr_iv_mid"] - m["bs_iv_mid"]) * 100.0
    m["iv_gap_volpts"] = ivgap
    div = np.where(american, ivgap > cfg["iv_gap_volpts"], ivgap.abs() > cfg["iv_gap_volpts"])
    m["bc_price_gap_hs"] = (m["crr_model_price"] - m["bs_model_price"]) / m["half_spread"]

    flags = []
    for i, r in enumerate(m.itertuples(index=False)):
        f = []
        if div[i]:
            f.append("METHOD_DIVERGENCE")
        for note in ("EARLY_EXERCISE_MATERIAL", "TREE_NOT_CONVERGED", "NEIGHBOUR_GAP_WIDE"):
            if has_note(r.b_notes, note):
                f.append(note)
        if pd.isna(r.d_parity_status) or r.d_parity_status == "NA":  # pandas reads "NA" as NaN
            f.append("PARITY_NOT_RUN")
        if bool(r.d_outlier_quote) is True:
            f.append("D_OUTLIER_QUOTE")
        if isinstance(r.smile_outlier, (bool, np.bool_)) and r.smile_outlier:
            f.append("C_SMILE_OUTLIER")
        for code in ("NEAR_EXPIRY", "STALE_LAST_TRADE", "AMERICAN_DIVIDEND"):
            if isinstance(r.intake_reason_codes, str) and code in r.intake_reason_codes:
                f.append(code)
        flags.append(";".join(f))
    m["flags"] = flags
    return m


def write_text(m: pd.DataFrame) -> pd.DataFrame:
    """finding / action / evidence / limitation for priced (approved) rows."""
    find, evid, limit = [], [], []
    for r in m.itertuples(index=False):
        cat = r.category
        b_txt = f"B CRR {r.b_status}, err {fmt(r.crr_err_hs, 1)} half-spreads" if r.b_tested else f"B {r.b_status} (no neighbour test)"
        c_txt = (f"C BS {r.c_loo_status}, err {fmt(r.bs_err_hs, 1)} half-spreads"
                 if r.c_tested else f"C {r.c_loo_status} (not tested)")
        d_txt = f"D {r.d_overall}"
        if isinstance(r.d_failed_checks, str) and r.d_failed_checks:
            d_txt += f" [{r.d_failed_checks}]"
        elif isinstance(r.d_warned_checks, str) and r.d_warned_checks:
            d_txt += f" (warn: {r.d_warned_checks})"
        e = [d_txt, b_txt, c_txt, f"IV CRR {r.crr_iv_mid:.4f} / BS {r.bs_iv_mid:.4f}"
             if pd.notna(r.crr_iv_mid) and pd.notna(r.bs_iv_mid) else "IV na"]
        if cat == "INPUT_FORWARD_MISMATCH" or r.fwd_mismatch:
            e.append(f"Gate-1 spot {fmt(r.spot_gap_pct, 2)}% outside the spot range the quotes allow ({r.fwd_basis})")
        if cat == "QUOTE_ARBITRAGE" and isinstance(r.d_evidence, str):
            e.append("D: " + r.d_evidence[:220])
        evid.append(" | ".join(e))

        if cat == "QUOTE_ARBITRAGE":
            fi = f"Quote breaks no-arbitrage at bid/ask ({r.d_failed_checks})"
            if r.b_off and r.c_off:
                fi += "; both pricers also find it off its neighbours"
        elif cat == "INPUT_FORWARD_MISMATCH":
            fi = (f"{r.ticker} Gate-1 spot lies {fmt(r.spot_gap_pct, 2)}% outside the spot range its option quotes "
                  "allow at bid/ask: under the stated inputs, IVs and Greeks are biased (consistency diagnostic, "
                  "not a quote failure)")
        elif cat == "MODELS_DISAGREE_WITH_QUOTE":
            fi = "Arbitrage-free, but CRR and BS both price it outside the quote at neighbour-strike volatility"
        elif cat == "ONE_MODEL_FLAG":
            who = "CRR (B)" if r.b_off else "BS (C)"
            fi = f"Only {who} finds the quote off its neighbours; D {r.d_overall}"
        elif cat == "UNTESTED":
            fi = f"IV calibrated; no neighbour-strike test (B {r.b_status}, C {r.c_loo_status}); D {r.d_overall}"
        elif cat == "CONSISTENT_D_WARN":
            fi = f"Consistent with neighbours in both pricers; D warns at mid ({r.d_warned_checks})"
        else:
            fi = "Consistent: D passes and both pricers fit the neighbouring strikes"
        if "METHOD_DIVERGENCE" in r.flags:
            fi += f"; CRR vs BS IV differ by {fmt(r.iv_gap_volpts, 2)} vol pts"
        find.append(fi)

        lm = []
        if cat in ("QUOTE_ARBITRAGE",):
            lm.append("Likely unsynchronised Yahoo quotes; one snapshot cannot tell stale from tradable.")
        if cat == "INPUT_FORWARD_MISMATCH":
            lm.append("Resolution needs a new spot from Agent A; E does not change inputs.")
        if cat == "UNTESTED":
            lm.append("Calibration reproduces the quote by construction: not validation.")
        if str(r.exercise_style).lower() == "american":
            lm.append("BS (C) is a European lower bound for this American contract.")
        if "PARITY_NOT_RUN" in r.flags:
            lm.append("Parity not run (ITM partner held back at Gate 1).")
        if "TREE_NOT_CONVERGED" in r.flags:
            lm.append("CRR n vs 2n differ by more than half the spread.")
        lm.append(GLOBAL_LIMITS)
        limit.append(" ".join(lm))
    m["finding"], m["evidence"], m["limitation"] = find, evid, limit
    m["action"] = m["category"].map(ACTION)
    m["review_priority"] = m["category"].map(PRIORITY)
    return m


def held_back_table(h: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({
        "id": h["contractSymbol"], "ticker": h["ticker"], "expiry": h["expiry"], "series": h["series"],
        "option_type": h["option_type"], "exercise_style": h["exercise_style"], "strike": h["strike_num"],
        "spot": h["spot_num"], "days_to_expiry": h["days_to_expiry"], "bid": h["bid_num"], "ask": h["ask_num"],
        "mid": h["mid"], "priced": False, "category": "HELD_BACK", "review_priority": PRIORITY["HELD_BACK"],
        "a_status": h["status"], "a_hold_reason": h["hold_reason"],
    })

    def act(reason):
        for key, a in HOLD_ACTION:
            if isinstance(reason, str) and key in reason:
                return a
        return "Held back at Gate 1; keep as unresolved."

    out["finding"] = "Not priced: " + h["hold_reason"].fillna("unknown").astype(str)
    out["action"] = h["hold_reason"].map(act)
    out["evidence"] = ("A status " + h["status"].astype(str) + "; codes " + h["reason_codes"].fillna("").astype(str)
                       + np.where(h["evidence"].notna(), " | " + h["evidence"].astype(str).str[:200], ""))
    out["limitation"] = "Unresolved: no model price, IV or no-arbitrage check for this row. " + GLOBAL_LIMITS
    out["flags"] = ""
    return out


# ----------------------------------------------------------------------------- build
def build(run_dir: Path, pricing_dir: Path | None, args, cfg: dict, check_dir: Path | None = None):
    dirs = [run_dir, pricing_dir, check_dir]
    paths = {
        "approved_rows.csv": find_file("approved_rows.csv", dirs, args.approved),
        "validated_inputs.csv": find_file("validated_inputs.csv", dirs, args.validated),
        "CRR_prices.csv": find_file("CRR_prices.csv", dirs, args.crr),
        "BS_prices.csv": find_file("BS_prices.csv", dirs, args.bs),
        "checks_D.csv": find_file("checks_D.csv", dirs, args.checks),
        "CRR_report.json": find_file("CRR_report.json", dirs, None),
        "BS_report.json": find_file("BS_report.json", dirs, None),
        "checks_D_log.json": find_file("checks_D_log.json", dirs, None),
    }
    missing = [k for k in list(paths)[:5] if paths[k] is None]
    if missing:
        raise FileNotFoundError(f"required input(s) not found under {run_dir} or {pricing_dir}: {missing}")

    a = pd.read_csv(paths["approved_rows.csv"])
    v = pd.read_csv(paths["validated_inputs.csv"], low_memory=False)
    if "approved" in v.columns:                       # held-back rows = every contract Gate 1 did not approve
        h = v[~v["approved"].astype(str).str.lower().isin(["true", "1"])].reset_index(drop=True)
    else:                                             # intake written before the files were merged
        old = paths["validated_inputs.csv"].parent / "held_back_rows.csv"
        if not old.exists():
            raise FileNotFoundError(f"{paths['validated_inputs.csv']} has no 'approved' column and no held_back_rows.csv")
        h = pd.read_csv(old, low_memory=False)
    b = pd.read_csv(paths["CRR_prices.csv"])
    c = pd.read_csv(paths["BS_prices.csv"])
    d = pd.read_csv(paths["checks_D.csv"])
    b_rep, c_rep, d_log = (load_json(paths[k]) for k in ("CRR_report.json", "BS_report.json", "checks_D_log.json"))

    integrity, notes = [], []
    if "approved" not in v.columns:
        notes.append("Older intake: held-back rows read from held_back_rows.csv.")
    hashes = {k: sha256(p) for k, p in paths.items() if p is not None}

    # --- hash chain: B, C and D must have read the same approved_rows.csv
    ap_hash = hashes["approved_rows.csv"]
    seen = {
        "B": (b_rep.get("input_sha256") or {}).get("approved_rows.csv"),
        "C": c_rep.get("input_sha256"),
        "D": (d_log.get("inputs_sha256") or {}).get("approved_rows.csv"),
    }
    for agent, hsh in seen.items():
        if hsh is None:
            notes.append(f"{agent}: report/log not found or has no input hash; hash chain not verified for {agent}.")
        elif hsh != ap_hash:
            integrity.append(f"{agent} priced/checked a different approved_rows.csv (hash {hsh[:12]} vs {ap_hash[:12]}).")

    # --- id coverage
    ids_a = set(a["contractSymbol"])
    for name, ids in (("B", set(b["id"])), ("C", set(c["contractSymbol"])), ("D", set(d["contractSymbol"]))):
        if ids != ids_a:
            integrity.append(f"{name} ids differ from approved_rows: missing {len(ids_a - ids)}, extra {len(ids - ids_a)}.")
    for name, df, col in (("approved", a, "contractSymbol"), ("held_back", h, "contractSymbol"),
                          ("B", b, "id"), ("C", c, "contractSymbol"), ("D", d, "contractSymbol")):
        n = int(df[col].duplicated().sum())
        if n:
            integrity.append(f"{name}: {n} duplicate ids.")
    overlap = ids_a & set(h["contractSymbol"])
    if overlap:
        integrity.append(f"{len(overlap)} ids are both approved and held back.")

    # --- gate 1 audit note
    g1 = b_rep.get("gate1") or {}
    if g1.get("validation_log_state") == "pending":
        notes.append("validation_log.json still records Gate 1 as 'pending'; B and C ran with --gate1-approved. "
                     "Record the human Gate 1 approval in the log for the audit trail.")

    # --- merge
    bb = b.rename(columns={"model_price": "crr_model_price", "iv_mid": "crr_iv_mid",
                           "error_half_spreads": "crr_err_hs"})[
        ["id", "b_status", "crr_model_price", "crr_iv_mid", "crr_err_hs", "vol_neighbour", "early_ex_premium",
         "half_spread", "b_notes", "intake_reason_codes"]]
    cc = c.rename(columns={"contractSymbol": "id", "model_price_per_share": "bs_model_price", "iv_mid": "bs_iv_mid",
                           "model_err_in_half_spreads": "bs_err_hs", "loo_status": "c_loo_status",
                           "forward_check": "c_forward_check"})[
        ["id", "bs_model_price", "bs_iv_mid", "bs_err_hs", "c_loo_status", "c_forward_check", "smile_outlier",
         "delta", "vega_per_1pct"]]
    dd = d.rename(columns={"contractSymbol": "id", "overall_result": "d_overall", "failed_checks": "d_failed_checks",
                           "warned_checks": "d_warned_checks", "outlier_quote": "d_outlier_quote",
                           "parity_status": "d_parity_status"})
    d_ev_cols = [c_ for c_ in ("monotone_evidence", "convex_evidence", "parity_evidence", "bounds_evidence") if c_ in dd]
    dd["d_evidence"] = dd[d_ev_cols].apply(
        lambda r: " ; ".join(str(v) for v in r if isinstance(v, str) and v.strip()), axis=1) if d_ev_cols else ""
    dd = dd[["id", "d_overall", "d_failed_checks", "d_warned_checks", "d_outlier_quote", "d_parity_status",
             "bounds_status", "monotone_status", "convex_status", "d_evidence"]]
    aa = a.rename(columns={"contractSymbol": "id", "strike_num": "strike", "spot_num": "spot", "bid_num": "bid",
                           "ask_num": "ask"})[
        ["id", "ticker", "expiry", "series", "option_type", "exercise_style", "strike", "spot", "days_to_expiry",
         "bid", "ask", "mid"]]
    m = aa.merge(bb, on="id", how="left").merge(cc, on="id", how="left").merge(dd, on="id", how="left")

    fwd = forward_table(d_log, c_rep, b_rep, cfg["fwd_gap_pct"])
    if not fwd.empty:
        m = m.merge(fwd[["ticker", "expiry", "series", "spot_gap_pct", "fwd_mismatch", "fwd_basis"]],
                    on=["ticker", "expiry", "series"], how="left")
        # rows whose chain has no forward entry at all: fall back to ticker median
        tick = fwd.groupby("ticker")["spot_gap_pct"].median()
        miss = m["fwd_mismatch"].isna()
        if miss.any():   # pandas >= 3.1 raises TypeError when an EMPTY selection is assigned into a float column
            m.loc[miss, "spot_gap_pct"] = m.loc[miss, "ticker"].map(tick)
            m.loc[miss, "fwd_mismatch"] = m.loc[miss, "spot_gap_pct"].abs() > cfg["fwd_gap_pct"]
            m.loc[miss, "fwd_basis"] = "D ticker median"
    else:
        notes.append("No forward/parity diagnostics found (B/C reports, D log): INPUT_FORWARD_MISMATCH not assessed.")
        m["spot_gap_pct"], m["fwd_mismatch"], m["fwd_basis"] = np.nan, False, "not assessed"
    m["fwd_mismatch"] = m["fwd_mismatch"].fillna(False).astype(bool)
    m["half_spread"] = m["half_spread"].fillna((m["ask"] - m["bid"]) / 2)

    m = classify(m, cfg)
    m = write_text(m)
    m["priced"] = True

    held = held_back_table(h)
    cols = ["id", "ticker", "expiry", "series", "option_type", "exercise_style", "strike", "spot", "days_to_expiry",
            "bid", "ask", "mid", "priced", "category", "review_priority", "finding", "action", "evidence", "limitation",
            "flags", "crr_model_price", "bs_model_price", "crr_iv_mid", "bs_iv_mid", "iv_gap_volpts",
            "bc_price_gap_hs", "early_ex_premium", "crr_err_hs", "bs_err_hs", "b_status", "c_loo_status",
            "c_forward_check", "d_overall", "d_failed_checks", "d_warned_checks", "spot_gap_pct", "a_status",
            "a_hold_reason"]
    table = pd.concat([m.reindex(columns=cols), held.reindex(columns=cols)], ignore_index=True)

    # --- post-build integrity
    n_exp = len(a) + len(h)
    if len(table) != n_exp:
        integrity.append(f"decision table has {len(table)} rows, expected {n_exp}.")
    if table["id"].duplicated().any():
        integrity.append(f"decision table has {int(table['id'].duplicated().sum())} duplicate ids.")
    if table["category"].isna().any():
        integrity.append("some rows have no category.")
    fail_ids = set(d.loc[d["overall_result"] == "FAIL", "contractSymbol"])
    wrong = fail_ids - set(table.loc[table["category"] == "QUOTE_ARBITRAGE", "id"])
    if wrong:
        integrity.append(f"{len(wrong)} D FAIL rows are not in QUOTE_ARBITRAGE.")
    # reproduce upstream headline counts
    if d_log.get("overall_counts"):
        got = d["overall_result"].value_counts().to_dict()
        if {k: int(v) for k, v in got.items()} != d_log["overall_counts"]:
            integrity.append(f"checks_D.csv counts {got} differ from checks_D_log.json {d_log['overall_counts']}.")
    if b_rep.get("b_status_counts"):
        got = b["b_status"].value_counts().to_dict()
        if {k: int(v) for k, v in got.items()} != b_rep["b_status_counts"]:
            integrity.append(f"CRR_prices.csv b_status counts differ from CRR_report.json.")
    if c_rep.get("loo_status_counts"):
        got = c["loo_status"].value_counts().to_dict()
        if {k: int(v) for k, v in got.items()} != c_rep["loo_status_counts"]:
            integrity.append(f"BS_prices.csv loo_status counts differ from BS_report.json.")

    def rel(p):
        try:
            return str(Path(p).resolve().relative_to(Path.cwd().resolve()))
        except ValueError:
            return str(p)

    return table, m, fwd, {"paths": {k: (rel(p) if p else None) for k, p in paths.items()}, "sha256": hashes,
                           "integrity": integrity, "notes": notes, "n_approved": len(a), "n_held_back": len(h)}


# ----------------------------------------------------------------------------- summary
def md_table(df: pd.DataFrame) -> str:
    return "```\n" + df.to_string() + "\n```"


def summary_md(run_name: str, table: pd.DataFrame, m: pd.DataFrame, fwd: pd.DataFrame, meta: dict, cfg: dict) -> str:
    L = [f"# Agent E - reconciliation of {run_name} (reconcile.py v{VERSION})", ""]
    status = "FAILED" if meta["integrity"] else "OK"
    L += [f"- Integrity: **{status}**" + ("" if not meta["integrity"] else " - " + "; ".join(meta["integrity"])),
          f"- Rows: {len(table)} = {meta['n_approved']} priced (approved at Gate 1) + {meta['n_held_back']} held back",
          f"- approved_rows.csv sha256 `{meta['sha256']['approved_rows.csv'][:16]}...` "
          "(checked against the hashes B, C and D recorded)",
          "- E classifies only: no inputs, quotes or B/C/D values were changed and no row was dropped.", ""]
    for n in meta["notes"]:
        L.append(f"- NOTE: {n}")
    L.append("")

    L += ["## 1. Decision categories by ticker",
          "Rules applied in order, first match wins: D FAIL -> spot/forward mismatch -> both pricers off -> "
          f"one pricer off -> untested -> D WARN -> consistent. 'Off' = B error > {cfg['model_tol_hs']} half-spreads, "
          "C = LOO_OUTSIDE (beyond quote noise).", ""]
    ct = pd.crosstab(table["category"], table["ticker"], margins=True, margins_name="All")
    ct = ct.reindex([c_ for c_ in CATEGORY_ORDER + ["All"] if c_ in ct.index])
    L += [md_table(ct), ""]
    L += ["| Category | Action |", "|---|---|"]
    for cat in CATEGORY_ORDER[:-1]:
        L.append(f"| {cat} | {ACTION[cat]} |")
    L.append("| HELD_BACK | Per hold reason (see section 6). |")
    L.append("")

    L += ["## 2. Agreement matrix (priced rows): D result x B off x C off",
          "Rows where the three independent signals agree are the strongest evidence in the run.", ""]
    mm = m.assign(B=np.where(~m.b_tested, "B untested", np.where(m.b_off, "B off", "B fits")),
                  C=np.where(~m.c_tested, "C untested", np.where(m.c_off, "C off", "C fits")))
    L += [md_table(pd.crosstab([mm.ticker, mm.d_overall], [mm.B, mm.C])), ""]
    fails = m[m.d_overall == "FAIL"]
    if len(fails):
        both = int((fails.b_off & fails.c_off).sum())
        L.append(f"Of {len(fails)} D FAIL rows, {both} ({both / len(fails):.0%}) are also off for both pricers.")
    L.append("")

    L += ["## 3. B (CRR) vs C (Black-Scholes)",
          "Same quote, same inputs: European IVs should match; for American CRR IV <= BS IV by the early-exercise "
          "value. Agreement verifies the implementations, not the inputs.", ""]
    agg = m.groupby(["ticker", "option_type"]).agg(
        rows=("id", "size"),
        iv_gap_median_volpts=("iv_gap_volpts", "median"),
        iv_gap_max_abs_volpts=("iv_gap_volpts", lambda s: s.abs().max()),
        price_gap_within_1hs=("bc_price_gap_hs", lambda s: (s.abs() <= 1).mean()),
        early_ex_mean=("early_ex_premium", "mean"),
        early_ex_max=("early_ex_premium", "max"))
    L += [md_table(agg.round(4)), ""]
    nd = int(m["flags"].str.contains("METHOD_DIVERGENCE").sum())
    L += [f"METHOD_DIVERGENCE (IV gap > {cfg['iv_gap_volpts']} vol pts, wrong sign for American): {nd} rows.", ""]

    L += ["## 4. Spot / forward consistency per expiry",
          "D: how far the Gate-1 spot lies outside the spot range the quotes allow at bid/ask (0 = inside; "
          "European parity equality, American parity bounds). D_mid_gap: mid-implied spot gap, diagnostic only. "
          "C: ATM put IV minus call IV. B: OTM call minus put IV at spot. "
          f"Mismatch if |D gap| > {cfg['fwd_gap_pct']}% (C used only for European chains where D has no range).", ""]
    if not fwd.empty:
        show = fwd[["ticker", "expiry", "series", "spot_gap_pct", "mid_gap_pct", "atm_iv_gap", "b_gap_vol_pts",
                    "forward_check", "fwd_mismatch", "fwd_basis"]].copy()
        show["atm_iv_gap"] = show["atm_iv_gap"] * 100
        show = show.rename(columns={"spot_gap_pct": "D_gap_pct", "mid_gap_pct": "D_mid_gap_pct", "atm_iv_gap": "C_atm_gap_volpts",
                                    "b_gap_vol_pts": "B_gap_volpts", "forward_check": "C_check"})
        L += [md_table(show.round(3).set_index(["ticker", "expiry", "series"])), ""]
        for t, g in fwd.groupby("ticker"):
            gg = g.dropna(subset=["spot_gap_pct"])
            if gg.empty:
                continue
            L.append(f"- **{t}**: D gap median {gg.spot_gap_pct.median():+.3f}% "
                     f"(range {gg.spot_gap_pct.min():+.3f}% to {gg.spot_gap_pct.max():+.3f}%), "
                     f"{int(g.fwd_mismatch.sum())}/{len(g)} chains flagged.")
        L.append("")
        L.append("Reading: a steady gap across all expiries points to a spot taken at a different moment from the "
                 "quotes; a further step after an ex-dividend date points to the discrete dividend that the "
                 "continuous yield does not model.")
        L.append("")

    L += [f"## 5. Top {cfg['top_n']} priced rows to review (QUOTE_ARBITRAGE / MODELS_DISAGREE_WITH_QUOTE, "
          "largest model error)", ""]
    rev = m[m.category.isin(["QUOTE_ARBITRAGE", "MODELS_DISAGREE_WITH_QUOTE"])].copy()
    rev["max_err_hs"] = rev[["crr_err_hs", "bs_err_hs"]].abs().max(axis=1)
    rev = rev.sort_values("max_err_hs", ascending=False).head(cfg["top_n"])
    L += [md_table(rev[["id", "category", "strike", "bid", "ask", "crr_model_price", "bs_model_price", "crr_err_hs",
                        "bs_err_hs", "d_overall", "d_failed_checks"]].round(3).set_index("id")), ""]

    L += ["## 6. Held back at Gate 1 (unresolved, not priced)", ""]
    hb = table[table.category == "HELD_BACK"].copy()
    hb["reason"] = hb["a_hold_reason"].astype(str).str.split(":").str[0].str.split(";").str[0]
    L += [md_table(pd.crosstab(hb["reason"], hb["ticker"], margins=True, margins_name="All")), ""]

    L += ["## 7. Flags (on top of the category)", ""]
    fl = table["flags"].fillna("").str.split(";").explode()
    fl = fl[fl != ""]
    L += [md_table(fl.value_counts().rename("rows").to_frame()) if len(fl) else "none", ""]

    L += ["## 8. Hand-check rows (verify against the source CSVs)", ""]
    for cat in ("CONSISTENT", "QUOTE_ARBITRAGE", "INPUT_FORWARD_MISMATCH", "HELD_BACK"):
        s = table[table.category == cat]
        if len(s):
            r = s.iloc[len(s) // 2]
            L += [f"- **{cat}** `{r.id}`: {r.finding}", f"  - evidence: {r.evidence}", f"  - action: {r.action}"]
    L.append("")

    L += ["## 9. Questions for the human (Gate 2)", ""]
    q = 1
    fm = table[table.category == "INPUT_FORWARD_MISMATCH"]
    if len(fm):
        # One line per ticker: a pooled median across tickers hides a large gap on one of them.
        parts = []
        for t in sorted(fm.ticker.unique()):
            g = fwd[fwd.ticker == t]
            gp = g.spot_gap_pct.dropna()
            med = f"median {gp.median():+.2f}%" if len(gp) else "no parity estimate"
            parts.append(f"{t} {med}, {int(g.fwd_mismatch.sum())}/{len(g)} chains flagged, "
                         f"{int((fm.ticker == t).sum())} rows")
        L.append(f"{q}. **Spot/forward**: the Gate-1 spot lies outside the spot range the option quotes allow "
                 f"({'; '.join(parts)}; {len(fm)} priced rows in total). Re-run Agent A with a re-fetched (or "
                 "parity-implied, as a declared rule) spot and re-price, or accept these rows with 'IV/Greeks biased' "
                 "as a limitation?")
        q += 1
    qa = table[table.category == "QUOTE_ARBITRAGE"]
    if len(qa):
        L.append(f"{q}. **Arbitrage-failing quotes** ({len(qa)} rows): exclude them, or re-fetch a second snapshot "
                 "and re-check with Agent D?")
        q += 1
    md_ = table[table.category.isin(["MODELS_DISAGREE_WITH_QUOTE", "ONE_MODEL_FLAG"])]
    if len(md_):
        L.append(f"{q}. **Model-vs-quote disagreements** ({len(md_)} rows, no arbitrage): keep them as 'use with "
                 "caution' or exclude them from the reviewed set?")
        q += 1
    ok = table[table.category.isin(["CONSISTENT", "CONSISTENT_D_WARN", "UNTESTED"])]
    L.append(f"{q}. **Acceptance**: accept the {len(ok)} CONSISTENT / CONSISTENT_D_WARN / UNTESTED rows as the reviewed "
             "output, with the limitations listed in each row?")
    q += 1
    L.append(f"{q}. **Held back** ({len(hb)} rows): accept them as unresolved, or change Gate 1 rules "
             "(e.g. --include-itm, which would also give D parity partners) and re-run?")
    L.append("")

    L += ["## Limitations",
          "- E combines evidence; it adds no new pricing or market data. Its categories are only as good as B, C and D.",
          "- B and C share all inputs (spot, r, q, quotes), so their agreement cannot detect an input error; D's parity "
          "checks and the forward diagnostics are what expose input problems.",
          f"- Thresholds are judgement calls: model_tol_hs={cfg['model_tol_hs']}, fwd_gap_pct={cfg['fwd_gap_pct']}, "
          f"iv_gap_volpts={cfg['iv_gap_volpts']}.",
          "- " + GLOBAL_LIMITS, "",
          "## Output files",
          "- decision_table.csv: every contract (priced and held back) with category, finding, action, evidence, "
          "limitation, flags and the key B/C/D numbers",
          "- reconcile_log.json: input paths and hashes, config, counts, integrity results"]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------- self-test
def selftest() -> int:
    cfg = dict(DEFAULTS)
    base = dict(ticker="^SPX", exercise_style="european", half_spread=0.5, crr_model_price=10.0, bs_model_price=10.0,
                crr_iv_mid=0.20, bs_iv_mid=0.20, b_notes="", intake_reason_codes="", d_parity_status="PASS",
                d_outlier_quote=False, smile_outlier=False, fwd_mismatch=False, b_status="PRICED", crr_err_hs=0.5,
                c_loo_status="LOO_INSIDE", d_overall="PASS")
    cases = [  # (overrides, expected category)
        ({}, "CONSISTENT"),
        ({"d_overall": "WARN"}, "CONSISTENT_D_WARN"),
        ({"d_overall": "FAIL", "fwd_mismatch": True, "crr_err_hs": 50}, "QUOTE_ARBITRAGE"),
        ({"fwd_mismatch": True, "crr_err_hs": 50, "c_loo_status": "LOO_OUTSIDE"}, "INPUT_FORWARD_MISMATCH"),
        ({"crr_err_hs": -5.0, "c_loo_status": "LOO_OUTSIDE"}, "MODELS_DISAGREE_WITH_QUOTE"),
        ({"crr_err_hs": 5.0}, "ONE_MODEL_FLAG"),
        ({"c_loo_status": "LOO_OUTSIDE"}, "ONE_MODEL_FLAG"),
        ({"b_status": "IV_ONLY", "crr_err_hs": np.nan}, "UNTESTED"),
        ({"c_loo_status": "LOO_SPARSE"}, "UNTESTED"),
        ({"c_loo_status": "LOO_SPARSE", "crr_err_hs": 9.0}, "ONE_MODEL_FLAG"),
        ({"crr_err_hs": 2.0}, "CONSISTENT"),  # boundary: not strictly above tolerance
    ]
    df = pd.DataFrame([{**base, **o, "id": f"T{i}"} for i, (o, _) in enumerate(cases)])
    out = classify(df, cfg)
    bad = [(i, out.category[i], exp) for i, (_, exp) in enumerate(cases) if out.category[i] != exp]

    # flags: European IV gap, American wrong-sign gap, American normal gap, notes
    fl = pd.DataFrame([
        {**base, "id": "F0", "bs_iv_mid": 0.21},                                              # 1 vol pt, European
        {**base, "id": "F1", "exercise_style": "american", "crr_iv_mid": 0.21},               # CRR > BS, American
        {**base, "id": "F2", "exercise_style": "american", "bs_iv_mid": 0.21},                # CRR < BS, American: fine
        {**base, "id": "F3", "b_notes": "OUTSIDE_SPREAD;TREE_NOT_CONVERGED", "d_parity_status": "NA"},
    ])
    fo = classify(fl, cfg)
    exp_flags = ["METHOD_DIVERGENCE", "METHOD_DIVERGENCE", "", "TREE_NOT_CONVERGED;PARITY_NOT_RUN"]
    bad += [(r.id, r.flags, e) for r, e in zip(fo.itertuples(), exp_flags) if r.flags != e]

    # forward table: D gap decides; C used when D missing; ticker median fallback
    d_log = {"chain_forwards": [
        {"ticker": "SPY", "expiry": "E1", "series": "PM", "spot_gap_pct": -0.50, "spot_outside_feasible_pct": -0.30,
         "parity_basis": "American bounds (early exercise allowed)", "spot_implied": 1, "spot_file": 1, "pairs": 5},
        {"ticker": "^SPX", "expiry": "E1", "series": "PM", "spot_gap_pct": 0.40, "spot_outside_feasible_pct": 0.0,
         "parity_basis": "European equality", "spot_implied": 1, "spot_file": 1, "pairs": 5},
        # American chain, spot inside its feasible range: a large mid gap (early exercise) is NOT a mismatch
        {"ticker": "QQQ", "expiry": "E1", "series": "PM", "spot_gap_pct": -0.80, "spot_outside_feasible_pct": 0.0,
         "parity_basis": "American bounds (early exercise allowed)", "spot_implied": 1, "spot_file": 1, "pairs": 5}]}
    c_rep = {"forward_check": [
        {"ticker": "SPY", "expiry": "E2", "series": "PM", "atm_iv_gap": 0.1, "forward_check": "NOT_TESTABLE"},
        {"ticker": "^SPX", "expiry": "E3", "series": "PM", "atm_iv_gap": 0.1, "forward_check": "FORWARD_MISMATCH"},
        # American chain with no D range: C's European ATM test must not decide
        {"ticker": "QQQ", "expiry": "E4", "series": "PM", "atm_iv_gap": 0.1, "forward_check": "FORWARD_MISMATCH"}]}
    ft = forward_table(d_log, c_rep, {}, 0.10).set_index(["ticker", "expiry"])
    exp_fwd = {("SPY", "E1"): True, ("^SPX", "E1"): False, ("SPY", "E2"): True, ("^SPX", "E3"): True,
               ("QQQ", "E1"): False, ("QQQ", "E4"): False}
    bad += [(k, bool(ft.loc[k, "fwd_mismatch"]), v) for k, v in exp_fwd.items() if bool(ft.loc[k, "fwd_mismatch"]) != v]

    n = len(cases) + len(exp_flags) + len(exp_fwd)
    if bad:
        print(f"SELFTEST FAILED ({len(bad)} of {n}):")
        for b_ in bad:
            print("  got/expected:", b_)
        return 1
    print(f"SELFTEST OK ({n} cases)")
    return 0


# ----------------------------------------------------------------------------- main
def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Agent E: reconcile A/B/C/D outputs into a decision table.")
    p.add_argument("--run", help="top-level run folder from fetch_data.py, e.g. runs/SPY_SPX_20261126T005500Z")
    p.add_argument("--run-dir", help="(override) Agent A folder, default <run>/output/1_intake")
    p.add_argument("--pricing-dir", help="(override) folder with B and C outputs, default <run>/output/2_pricing")
    p.add_argument("--check-dir", help="(override) folder with D outputs, default <run>/output/3_check")
    p.add_argument("--out", help="output folder (default <run>/output/4_reconcile)")
    p.add_argument("--approved"), p.add_argument("--validated"), p.add_argument("--crr")
    p.add_argument("--bs"), p.add_argument("--checks")
    p.add_argument("--model-tol-hs", type=float, default=DEFAULTS["model_tol_hs"])
    p.add_argument("--fwd-gap-pct", type=float, default=DEFAULTS["fwd_gap_pct"])
    p.add_argument("--iv-gap-volpts", type=float, default=DEFAULTS["iv_gap_volpts"])
    p.add_argument("--top-n", type=int, default=DEFAULTS["top_n"])
    p.add_argument("--selftest", action="store_true", help="run built-in tests and exit")
    args = p.parse_args(argv)

    if args.selftest:
        return selftest()
    if not (args.run or args.run_dir):
        p.error("--run is required (or --run-dir, or use --selftest)")
    if selftest() != 0:
        print("Refusing to run: self-test failed.", file=sys.stderr)
        return 2

    run_dir = Path(args.run_dir).resolve() if args.run_dir else Path(args.run).resolve() / "output" / "1_intake"
    cfg = {"model_tol_hs": args.model_tol_hs, "fwd_gap_pct": args.fwd_gap_pct,
           "iv_gap_volpts": args.iv_gap_volpts, "top_n": args.top_n}
    new_layout = run_dir.name == "1_intake" and run_dir.parent.name == "output"
    check_dir = Path(args.check_dir).resolve() if args.check_dir else None
    if new_layout:                                  # <run>/output/{1_intake,2_pricing,3_check,4_reconcile}
        out_base = run_dir.parent
        run_label = out_base.parent.name
        if args.pricing_dir:
            pricing_dir = Path(args.pricing_dir).resolve()
        else:
            pricing_dir = out_base / "2_pricing" if (out_base / "2_pricing").is_dir() else None
        if check_dir is None and (out_base / "3_check").is_dir():
            check_dir = out_base / "3_check"
        out = Path(args.out) if args.out else out_base / "4_reconcile"
    else:                                           # old layout: outputs/intake/<run>, outputs/pricing/<run>
        outputs_root = run_dir.parent.parent        # .../outputs
        run_label = run_dir.name
        if args.pricing_dir:
            pricing_dir = Path(args.pricing_dir).resolve()
        else:
            cand = outputs_root / "pricing" / run_dir.name
            pricing_dir = cand if cand.is_dir() else None
        out = Path(args.out) if args.out else outputs_root / "reconcile" / run_dir.name
    out.mkdir(parents=True, exist_ok=True)

    t0 = datetime.now(timezone.utc)
    table, m, fwd, meta = build(run_dir, pricing_dir, args, cfg, check_dir)

    table.to_csv(out / "decision_table.csv", index=False)
    (out / "reconcile_summary.md").write_text(summary_md(run_label, table, m, fwd, meta, cfg))
    log = {
        "script": "reconcile.py", "version": VERSION, "agent": "E",
        "run_at_utc": t0.isoformat(), "run_dir": str(run_dir), "pricing_dir": str(pricing_dir), "check_dir": str(check_dir),
        "out_dir": str(out),
        "config": cfg, "inputs": meta["paths"], "inputs_sha256": meta["sha256"],
        "rows_in": {"approved": meta["n_approved"], "held_back": meta["n_held_back"]},
        "rows_out": len(table),
        "category_counts": table["category"].value_counts().to_dict(),
        "category_by_ticker": {t: g["category"].value_counts().to_dict() for t, g in table.groupby("ticker")},
        "integrity": meta["integrity"], "integrity_ok": not meta["integrity"], "notes": meta["notes"],
        "boundaries": "classify only: no inputs, quotes or B/C/D values changed; no rows dropped",
        "gate2": "pending human acceptance",
    }
    (out / "reconcile_log.json").write_text(json.dumps(log, indent=2, default=str))

    print(f"Agent E: {len(table)} rows -> {out}")
    print(table.groupby(["category", "ticker"]).size().unstack(fill_value=0).reindex(
        [c_ for c_ in CATEGORY_ORDER if c_ in set(table.category)]).to_string())
    for n in meta["notes"]:
        print("NOTE:", n)
    if meta["integrity"]:
        print("INTEGRITY FAILED:", *meta["integrity"], sep="\n  ", file=sys.stderr)
        return 2
    print("Integrity OK. Next: human reads reconcile_summary.md at Gate 2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
