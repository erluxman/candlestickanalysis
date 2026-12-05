"""Build the stock-day panel: candle shape, prior trend, patterns, controls,
liquidity and forward tradable returns. Vectorised pandas/NumPy."""
import json

import numpy as np
import pandas as pd

from . import config as C

PATTERNS = {
    # name: (shape, prior trend, direction +1 bullish / -1 bearish)
    "Hammer": ("lower", "down", 1),
    "Hanging Man": ("lower", "up", -1),
    "Inverted Hammer": ("upper", "down", 1),
    "Shooting Star": ("upper", "up", -1),
}


def load_raw() -> pd.DataFrame:
    frames = []
    for f in sorted(C.RAW_NP.glob("*.json")):
        d = pd.DataFrame(json.load(open(f)))
        d["Symbol"] = f.stem
        frames.append(d[["Symbol", "Date", "Open", "High", "Low", "Close", "Volume"]])
    df = pd.concat(frames, ignore_index=True)
    df["Date"] = pd.to_datetime(df["Date"])
    for c in ["Open", "High", "Low", "Close", "Volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna().drop_duplicates(["Symbol", "Date"])
    df = df[(df.High >= df.Low) & (df.Low > 0)]
    return df.sort_values(["Symbol", "Date"]).reset_index(drop=True)


def _per_stock(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy()
    o, h, l, c = g.Open, g.High, g.Low, g.Close
    rng = h - l
    body = (c - o).abs()
    up = h - np.maximum(o, c)
    lo = np.minimum(o, c) - l
    g["rng"] = rng
    g["lower_frac"] = np.where(rng > 0, lo / rng, np.nan)
    g["upper_frac"] = np.where(rng > 0, up / rng, np.nan)

    g["shape_lower"] = (body > 0) & (lo >= C.WICK_TO_BODY * body) & (up <= C.SMALL_WICK_FRAC * rng)
    g["shape_upper"] = (body > 0) & (up >= C.WICK_TO_BODY * body) & (lo <= C.SMALL_WICK_FRAC * rng)

    # prior trend: information up to t-1 only
    pc = c.shift(1)
    sma = pc.rolling(C.TREND_SMA).mean()
    old = c.shift(1 + C.TREND_LOOKBACK)
    g["trend"] = np.select([(pc < sma) & (pc < old), (pc > sma) & (pc > old)], ["down", "up"], "flat")
    g.loc[sma.isna() | old.isna(), "trend"] = "na"

    # liquidity: trailing median turnover, lagged (known before t)
    g["turnover"] = c * g.Volume
    g["liq"] = g["turnover"].rolling(C.LIQ_WINDOW, min_periods=C.LIQ_WINDOW // 2).median().shift(1)

    # corporate-action / halt flags on each session (vs previous session)
    jump = (c / c.shift(1) - 1).abs() > C.PRICE_LIMIT + 0.005
    gap = g.Date.diff().dt.days > C.MAX_CALENDAR_GAP
    bad = (jump | gap).astype(int)

    entry = o.shift(-1)  # next session's open
    for H in C.HORIZONS:
        exit_ = c.shift(-H)
        g[f"ret_{H}"] = exit_ / entry - 1
        # window t+1..t+H must be clean
        bad_win = bad[::-1].rolling(H, min_periods=H).sum()[::-1].shift(-1)
        g.loc[(bad_win > 0) | bad_win.isna(), f"ret_{H}"] = np.nan
        # v2 thesis metric (look-forward average of Low/High vs signal day)
        g[f"v2low_{H}"] = l[::-1].rolling(H).mean()[::-1].shift(-1).gt(l).astype(float)
        g[f"v2high_{H}"] = h[::-1].rolling(H).mean()[::-1].shift(-1).lt(h).astype(float)
        g.loc[g[f"ret_{H}"].isna(), [f"v2low_{H}", f"v2high_{H}"]] = np.nan
    return g


def build_panel() -> pd.DataFrame:
    df = load_raw()
    df = pd.concat([_per_stock(g) for _, g in df.groupby("Symbol")], ignore_index=True)
    df = df[df.trend != "na"].copy()

    # equal-weight market return over the same window -> excess return
    for H in C.HORIZONS:
        df[f"mkt_{H}"] = df.groupby("Date")[f"ret_{H}"].transform("mean")
        df[f"xret_{H}"] = df[f"ret_{H}"] - df[f"mkt_{H}"]

    # liquidity group by cross-sectional rank on each date (1 = least liquid)
    pr = df.groupby("Date")["liq"].rank(pct=True)
    df["liq_group"] = np.ceil(pr * C.N_LIQ_GROUPS).clip(1, C.N_LIQ_GROUPS)

    df["year"] = df.Date.dt.year
    df["month"] = df.Date.dt.to_period("M").astype(str)
    df["period"] = np.where(df.Date < C.HOLDOUT_START, "discovery", "holdout")

    for name, (side, trend, _) in PATTERNS.items():
        wick = df[f"{side}_frac"]
        is_pat = df[f"shape_{side}"] & (df.trend == trend)
        # control: same prior trend, equally long dominant wick, but NOT the pattern shape
        is_ctl = (df.trend == trend) & (wick >= C.LONG_WICK_MIN_FRAC) & ~df[f"shape_{side}"]
        df[f"is_{name}"] = is_pat
        df[f"ctl_{name}"] = is_ctl
    return df.reset_index(drop=True)
