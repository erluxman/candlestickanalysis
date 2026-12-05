"""Pattern vs long-wick control tests: month-clustered bootstrap + BH-FDR."""
import numpy as np
import pandas as pd

from . import config as C
from .panel import PATTERNS


def _match_weights(pat_cell: pd.Series, ctl_cell: pd.Series):
    """Reweight controls so their wick-size x year mix equals the pattern's."""
    pc = pat_cell.value_counts(normalize=True)
    cc = ctl_cell.value_counts(normalize=True)
    common = pc.index.intersection(cc.index)
    w = (pc[common] / cc[common]).reindex(ctl_cell.values).fillna(0).to_numpy()
    keep_pat = pat_cell.isin(common).to_numpy()
    return w, keep_pat


def _cluster_boot(mp, vp, mk, vk, wk, months, rng):
    M = len(months)
    idx = {m: i for i, m in enumerate(months)}
    ip = np.array([idx[m] for m in mp]); ik = np.array([idx[m] for m in mk])
    SP = np.bincount(ip, vp, M); NP = np.bincount(ip, None, M).astype(float)
    SK = np.bincount(ik, vk * wk, M); WK = np.bincount(ik, wk, M)
    B = rng.multinomial(M, np.full(M, 1 / M), size=C.N_BOOT).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (B @ SP) / (B @ NP) - (B @ SK) / (B @ WK)
    d = d[np.isfinite(d)]
    p = 2 * min((d <= 0).mean(), (d >= 0).mean())
    return max(p, 1 / C.N_BOOT), np.percentile(d, [2.5, 97.5])


def _net_long(r):
    cost = 2 * (C.BROKER_PER_SIDE + C.SEBON_PER_SIDE)
    gross = r - cost
    return gross - C.CGT_SHORT_TERM * np.clip(gross, 0, None)


def compare(df: pd.DataFrame, name: str, H: int, scope: str, rng) -> dict:
    side, _, direction = PATTERNS[name]
    col = f"xret_{H}"
    base = df[df[col].notna()]
    if scope.startswith("liq"):
        base = base[base.liq_group == int(scope[-1])]
    elif scope in ("discovery", "holdout"):
        base = base[base.period == scope]
    P = base[base[f"is_{name}"]]
    K = base[base[f"ctl_{name}"]]
    if len(P) < 30 or len(K) < 30:
        return None
    edges = np.linspace(C.LONG_WICK_MIN_FRAC, 1.0, C.N_WICK_BINS + 1)
    cell = lambda x: pd.cut(x[f"{side}_frac"], edges, include_lowest=True).astype(str) + "|" + x.year.astype(str)
    wk, keep = _match_weights(cell(P), cell(K))
    P = P[keep]
    sp = direction * P[col].to_numpy(); sk = direction * K[col].to_numpy()
    mean_p = sp.mean(); mean_k = np.average(sk, weights=wk)
    months = sorted(set(P.month) | set(K.month))
    p, ci = _cluster_boot(P.month.to_numpy(), sp, K.month.to_numpy(), sk, wk, months, rng)

    # v2 thesis metric on the same rows, to show how much is wick mechanics
    low_ok = lambda x: x[f"v2low_{H}"] if direction > 0 else 1 - x[f"v2low_{H}"]
    high_ok = lambda x: 1 - x[f"v2high_{H}"] if direction > 0 else x[f"v2high_{H}"]
    allday = base
    row = dict(
        pattern=name, H=H, scope=scope, n_pattern=len(P), n_control=len(K),
        pattern_signed_xret=mean_p, control_signed_xret=mean_k, edge=mean_p - mean_k,
        ci_low=ci[0], ci_high=ci[1], p=p,
        pattern_hit=(sp > 0).mean(), control_hit=np.average(sk > 0, weights=wk),
        v2_low_pattern=low_ok(P).mean(), v2_low_control=np.average(low_ok(K), weights=wk),
        v2_low_allday=low_ok(allday).mean(),
        v2_high_pattern=high_ok(P).mean(), v2_high_control=np.average(high_ok(K), weights=wk),
        v2_high_allday=high_ok(allday).mean(),
    )
    if direction > 0:  # long-only market: only bullish signals are tradable
        rp = _net_long(P[f"ret_{H}"].to_numpy())
        rk = _net_long(K[f"ret_{H}"].to_numpy())
        row.update(net_long_pattern=rp.mean(), net_long_control=np.average(rk, weights=wk),
                   net_long_win_pattern=(rp > 0).mean())
    return row


def bh(p: pd.Series, q=C.FDR_Q) -> pd.Series:
    n = len(p); order = np.argsort(p.values)
    ranked = p.values[order] * n / (np.arange(n) + 1)
    adj = np.minimum.accumulate(ranked[::-1])[::-1].clip(max=1)
    out = np.empty(n); out[order] = adj
    return pd.Series(out, index=p.index)
