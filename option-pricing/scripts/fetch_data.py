"""fetch_data.py - the ONLY step a human runs before the AI agents.

Give the tickers and the expiry window on the command line (the option-pricing skill does this):

    python scripts/fetch_data.py --tickers SPY ^SPX --start 2026-11-20 --end 2026-12-31

(--tickers also accepts SPY,^SPX; with no arguments the TICKERS / START / END block below is used.)
It downloads raw public option chains (yfinance / Yahoo Finance) and writes ONE run folder
named <TICKERS>_<UTC time>. The last line printed is  RUN_DIR=<that folder>  for the next steps:

    runs/SPY_SPX_20261126T005500Z/
        raw/                         <- this script
            pricing_params.json      <- risk-free rate, dividend yields, contract facts
            <TICKER>/<EXPIRY>/chain_calls.csv, chain_puts.csv, spot.csv,
                              retrieval_log.json, notes.txt
        output/                      <- the later steps, one folder each (created empty here)
            1_intake/                validate_inputs.py
            2_pricing/               pricing_1.py (CRR) and pricing_2.py (Black-Scholes)
            3_check/                 checks.py
            4_reconcile/             reconcile.py

Every later script takes the same argument:  --run runs/<this folder>

Spot timing. Yahoo gives no timestamp on option quotes, so spot and quotes can come from different moments.
To measure (not remove) that gap, the spot is read just before and just after every chain download, from Yahoo's
live quote (regularMarketPrice, with its own timestamp; the 1-minute bar close is the fallback). spot.csv holds
the midpoint of the two readings, both readings, their times and the move between them; retrieval_log.json
times the chain at the middle of its download.

No cleaning, no pricing. Chain values are saved exactly as downloaded.
Anything that cannot be sourced is written as null with status MISSING,
never guessed. Agent A and Gate 1 decide what to do about it.
"""
import argparse
import datetime as dt
import json
import math
import platform
import re
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

try:                                                   # shared product conventions, assumptions and limitations
    import contract_specs as cs
except ImportError:                                    # run from a notebook: look next to this file
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import contract_specs as cs

# ====================== EDIT THESE ======================
TICKERS = ["SPY", "^SPX"]          # any Yahoo option tickers, e.g. ["AAPL", "QQQ", "^NDX"]
START = "2026-11-20"               # first expiry to include (YYYY-MM-DD)
END = "2026-12-31"                 # last expiry to include
OUT_ROOT = Path("runs")            # a new <TICKERS>_<time> run folder is created inside
# ========================================================

RATE_SYMBOL = "^IRX"               # 13-week US T-bill yield, quoted in percent (USD only)
LONG_EXPIRY_DAYS = 180             # beyond this, a flat 3M rate is a poor match


def last_close(sym):
    h = yf.Ticker(sym).history(period="5d", interval="1d", auto_adjust=False)
    if h.empty:
        return None, None
    return float(h["Close"].iloc[-1]), str(h.index[-1])


def dividend_block(sym):
    proxy = cs.INDEX_DIVIDEND_PROXY.get(sym)
    if sym.startswith("^") and proxy is None:
        return {"yield_continuous": None, "status": "MISSING",
                "reason": "index with no approved dividend proxy"}
    src = proxy or sym
    px, _ = last_close(src)
    try:
        divs = yf.Ticker(src).dividends
        cutoff = pd.Timestamp.now(tz=divs.index.tz) - pd.Timedelta(days=365)
        ttm = float(divs[divs.index > cutoff].sum())
        recent = {str(d.date()): float(v) for d, v in divs.tail(4).items()}
    except Exception as e:
        return {"yield_continuous": None, "status": "MISSING", "reason": f"dividend fetch failed: {e}"}
    if not px:
        return {"yield_continuous": None, "status": "MISSING", "reason": "no spot price for yield"}
    q = ttm / px
    return {"source": f"Yahoo Finance dividend history of {src}",
            "proxy_for_underlying": proxy is not None,
            "ttm_dividends_per_share": ttm, "spot_used": px,
            "yield_simple": q, "yield_continuous": math.log(1 + q),
            "recent_dividends": recent,
            "note": "0 means no dividends in the last 12 months." if ttm == 0 else
                    "Backward-looking trailing yield, not a forecast; discrete dates ignored.",
            "status": "FETCHED"}


def _utcnow():
    return dt.datetime.now(dt.timezone.utc)


def spot_reading(tk):
    """One spot reading, taken now. Preferred: Yahoo's live quote (regularMarketPrice with its own
    regularMarketTime, plus bid/ask where Yahoo gives them, e.g. ETFs). Fallback: the close of the latest
    1-minute bar, then of the latest daily bar. Returns a dict, or None if Yahoo returns nothing.
    `read_at_utc` is the wall-clock time of the request; `price_time` is the time Yahoo stamps on the price."""
    read_at = _utcnow()
    try:
        info = tk.info or {}
        px, ts = info.get("regularMarketPrice"), info.get("regularMarketTime")
        if px is not None and ts is not None and float(px) > 0:
            ts = (dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc) if isinstance(ts, (int, float))
                  else pd.Timestamp(ts).to_pydatetime())
            return {"price": float(px), "price_time": ts, "source": "live quote (regularMarketPrice)",
                    "interval": "live", "bid": info.get("bid"), "ask": info.get("ask"), "read_at_utc": read_at}
    except Exception:
        pass                                            # Yahoo's info endpoint is unreliable: fall back to bars
    for period, interval in (("1d", "1m"), ("5d", "1m"), ("10d", "1d")):
        try:
            h = tk.history(period=period, interval=interval, auto_adjust=False)
        except Exception:
            continue
        if not h.empty:
            return {"price": float(h["Close"].iloc[-1]), "price_time": pd.Timestamp(h.index[-1]).to_pydatetime(),
                    "source": f"last {interval} bar close", "interval": interval, "bid": None, "ask": None,
                    "read_at_utc": read_at}
    return None


def spot_row(ticker, before, after, t0, t1):
    """spot.csv for one chain: the spot read just BEFORE and just AFTER the chain download.
    price = midpoint of the two readings (both bracket the moment the quotes were served); the move between
    them measures how far the market went while the chain was downloading (the timing uncertainty)."""
    readings = [r for r in (before, after) if r is not None]
    if not readings:
        return None
    price = sum(r["price"] for r in readings) / len(readings)
    times = [r["price_time"] for r in readings]
    price_time = min(times) + (max(times) - min(times)) / 2
    move = (100 * (after["price"] / before["price"] - 1)) if (before and after) else None
    g = lambda r, k: (r or {}).get(k)
    iso = lambda x: x.isoformat() if hasattr(x, "isoformat") else x
    return pd.DataFrame([{
        "ticker": ticker, "price": price, "price_timestamp": iso(price_time),
        "interval": readings[0]["interval"], "source": "yfinance (Yahoo Finance): " + readings[0]["source"],
        "spot_rule": "midpoint of the readings before and after the chain download" if len(readings) == 2
                     else "single reading (the other failed)",
        "before_price": g(before, "price"), "before_price_time": iso(g(before, "price_time")),
        "before_read_at_utc": iso(g(before, "read_at_utc")), "before_source": g(before, "source"),
        "after_price": g(after, "price"), "after_price_time": iso(g(after, "price_time")),
        "after_read_at_utc": iso(g(after, "read_at_utc")), "after_source": g(after, "source"),
        "live_bid": g(before, "bid"), "live_ask": g(before, "ask"),
        "chain_fetch_start_utc": t0.isoformat(), "chain_fetch_end_utc": t1.isoformat(),
        "chain_fetch_seconds": round((t1 - t0).total_seconds(), 3),
        "spot_move_pct": move,
    }])


# ------------------------------ command line ------------------------------
def _parse_cli():
    ap = argparse.ArgumentParser(description="Download raw option chains into a new run folder.")
    ap.add_argument("--tickers", nargs="+", default=None, metavar="T",
                    help="Yahoo tickers, space or comma separated, e.g. SPY ^SPX (default: TICKERS above)")
    ap.add_argument("--start", default=None, help="first expiry, YYYY-MM-DD (default: START above)")
    ap.add_argument("--end", default=None, help="last expiry, YYYY-MM-DD (default: END above)")
    ap.add_argument("--out-root", type=Path, default=None, help="folder that holds run folders (default: runs)")
    a, unknown = ap.parse_known_args()      # parse_known_args: Jupyter injects extra arguments
    if unknown and "ipykernel" not in sys.modules:
        ap.error(f"unrecognised arguments: {unknown}")     # a typo must not silently fall back to the defaults
    tickers = TICKERS if a.tickers is None else [x for item in a.tickers for x in item.split(",")]
    tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    start, end = a.start or START, a.end or END
    if not tickers:
        ap.error("no tickers given")
    bad = [t for t in tickers if not re.fullmatch(r"\^?[A-Z0-9][A-Z0-9.\-]{0,9}", t)]
    if bad:
        ap.error(f"not a valid Yahoo ticker: {bad}")
    try:
        d0, d1 = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    except ValueError:
        ap.error(f"--start/--end must be YYYY-MM-DD, got {start!r} / {end!r}")
    if d0 > d1:
        ap.error(f"--start {start} is after --end {end}")
    return tickers, start, end, a.out_root or OUT_ROOT


TICKERS, START, END, OUT_ROOT = _parse_cli()

# ------------------------------ run ------------------------------
run_time = dt.datetime.now(dt.timezone.utc)
run_name = "_".join(dict.fromkeys(t.upper().lstrip("^") for t in TICKERS)) + "_" + run_time.strftime("%Y%m%dT%H%M%SZ")
run_dir = OUT_ROOT / run_name           # e.g. runs/SPY_SPX_20261126T005500Z
raw_dir = run_dir / "raw"
raw_dir.mkdir(parents=True, exist_ok=False)
for _sub in ("1_intake", "2_pricing", "3_check", "4_reconcile"):
    (run_dir / "output" / _sub).mkdir(parents=True, exist_ok=True)
(run_dir / "run_request.json").write_text(json.dumps(          # what was asked for (not read by later scripts)
    {"tickers": TICKERS, "expiry_start": START, "expiry_end": END,
     "requested_utc": run_time.isoformat(), "argv": sys.argv[1:]}, indent=2))
print(f"Fetching {TICKERS} for expiries {START}..{END} -> {run_dir}")

all_rows, failures, currencies, contracts, timing_rows = [], [], {}, {}, []

for ticker in [t.upper() for t in TICKERS]:
    try:
        tk = yf.Ticker(ticker)
        expiries = tuple(tk.options)
        if not expiries:
            raise RuntimeError("no option expiries returned (bad ticker or no options)")
        chosen = [e for e in expiries if START <= e <= END]
        if not chosen:
            raise RuntimeError(f"no expiry in {START}..{END}. Available: {', '.join(expiries)}")
        before = spot_reading(tk)
        if before is None:
            raise RuntimeError("no spot price returned")
    except Exception as e:
        failures.append({"ticker": ticker, "expiry": None, "error": str(e)})
        print(f"[{ticker}] ERROR: {e}")
        continue

    for expiry in chosen:
        # Bracket every chain download with a spot reading just before and just after it. The first chain
        # reuses the reading taken above; each later chain starts with the previous chain's "after" reading.
        t0 = _utcnow()
        try:
            chain = tk.option_chain(expiry)
            calls, puts = chain.calls, chain.puts
            if calls.empty and puts.empty:
                raise RuntimeError("empty option chain")
        except Exception as e:
            failures.append({"ticker": ticker, "expiry": expiry, "error": str(e)})
            print(f"[{ticker}] {expiry}: ERROR: {e}")
            continue
        t1 = _utcnow()
        after = spot_reading(tk)
        spot = spot_row(ticker, before, after, t0, t1)
        timing_rows.append(spot.assign(expiry=expiry))
        before = after if after is not None else before

        both = pd.concat([calls, puts])
        cur = both["currency"].dropna().iloc[0] if "currency" in both and both["currency"].notna().any() else None
        size = both["contractSize"].dropna().iloc[0] if "contractSize" in both and both["contractSize"].notna().any() else None
        currencies[ticker] = cur
        contracts[ticker] = cs.contract_facts(ticker, size) | {"contract_size_field": size}
        roots = sorted({m.group(0) for s in both["contractSymbol"].dropna()
                        if (m := re.match(r"[A-Z]+", s))})
        days = (dt.date.fromisoformat(expiry) - run_time.date()).days

        all_rows.append(calls.assign(ticker=ticker, expiry=expiry, type="call"))
        all_rows.append(puts.assign(ticker=ticker, expiry=expiry, type="put"))

        folder = raw_dir / ticker / expiry
        folder.mkdir(parents=True)
        calls.to_csv(folder / "chain_calls.csv", index=False)
        puts.to_csv(folder / "chain_puts.csv", index=False)
        spot.to_csv(folder / "spot.csv", index=False)
        (folder / "notes.txt").write_text("")
        (folder / "retrieval_log.json").write_text(json.dumps({
            "ticker": ticker, "expiry": expiry,
            "source": "yfinance (public Yahoo Finance data)",
            # time the quotes are treated as of: the middle of this chain's download (Yahoo gives no quote times)
            "retrieval_time_utc": (t0 + (t1 - t0) / 2).isoformat(),
            "run_started_utc": run_time.isoformat(),
            "chain_fetch_start_utc": t0.isoformat(), "chain_fetch_end_utc": t1.isoformat(),
            "spot_move_during_fetch_pct": (None if pd.isna(spot["spot_move_pct"].iloc[0])
                                           else float(spot["spot_move_pct"].iloc[0])),
            "yfinance_version": yf.__version__, "python_version": platform.python_version(),
            "row_counts": {"calls": len(calls), "puts": len(puts)},
            "currency": cur, "option_roots_in_chain": roots,
            "days_to_expiry": days,
            "rate_tenor_warning": days > LONG_EXPIRY_DAYS,
            "available_expiries_at_retrieval": list(expiries),
            "pricing_inputs": "see ../../pricing_params.json",
        }, indent=2))
        print(f"[{ticker}] {expiry}: calls={len(calls)} puts={len(puts)} roots={roots} -> {folder}")

if not all_rows:
    raise SystemExit(f"Nothing fetched. Failures: {failures}")

# spot timing summary (printed below; the per-chain detail is in each <TICKER>/<EXPIRY>/spot.csv)
timing = pd.concat(timing_rows, ignore_index=True)

# ---------------- pricing_params.json ----------------
rate_pct, rate_ts = last_close(RATE_SYMBOL)
usd_rate = None
if rate_pct is not None:
    y = rate_pct / 100.0
    usd_rate = {"source": f"Yahoo Finance {RATE_SYMBOL} (13-week T-bill yield index)",
                "as_of": rate_ts, "raw_quote_percent": rate_pct,
                "value_simple": y, "value_continuous": math.log(1 + y),
                "tenor": "3M, applied flat to all expiries",
                "caveat": "Flat 3M rate; poor match for expiries beyond ~6 months.",
                "status": "FETCHED"}

params = {"generated_utc": run_time.isoformat(), "generated_by": "fetch_data.py",
          "yfinance_version": yf.__version__, "tickers": {}, "run_failures": failures}
for t in currencies:
    cur = currencies[t]
    if cur == "USD" and usd_rate:
        rf = usd_rate
    else:
        rf = {"value_continuous": None, "status": "MISSING",
              "reason": f"no matching risk-free source for currency {cur}"}
    params["tickers"][t] = {"currency": cur, "risk_free": rf,
                            "dividend": dividend_block(t), "contract": contracts[t]}
params["all_inputs_fetched"] = (not failures and all(
    v["risk_free"]["status"] == "FETCHED" and v["dividend"]["status"] == "FETCHED"
    and v["contract"]["exercise_style"] is not None for v in params["tickers"].values()))
(raw_dir / "pricing_params.json").write_text(json.dumps(params, indent=2))

# ---------------- in-memory preview (not saved) ----------------
df = pd.concat(all_rows, ignore_index=True)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
print("\nShape:", df.shape)
print(df.groupby("type").head(3))
print("\nRows per ticker / expiry / type:")
print(df.groupby(["ticker", "expiry", "type"]).size())
print("\nMissing values per column:")
print(df.isna().sum())
print("\n=== pricing_params.json ===")
print(json.dumps(params, indent=2))
print("\n=== spot timing (spot read before and after each chain) ===")
for t, g in timing.groupby("ticker"):
    mv = pd.to_numeric(g["spot_move_pct"], errors="coerce").abs()
    print(f"{t}: {len(g)} chains, spot source {g['before_source'].iloc[0]}, max |move| during a chain "
          f"{mv.max():.4f}%, median {mv.median():.4f}%, longest chain download {g['chain_fetch_seconds'].max():.2f}s")
print(f"\nDone. Run folder (hand this to the agents): {run_dir}")
print(f"Next: python scripts/validate_inputs.py --run {run_dir}")
print(f"RUN_DIR={run_dir}")