"""Run v3: python -m v3.run"""
import numpy as np
import pandas as pd

from . import config as C
from .panel import PATTERNS, build_panel
from .stats import bh, compare

SCOPES = ["all", "liq1", f"liq{C.N_LIQ_GROUPS}", "discovery", "holdout"]


def main():
    C.OUT.mkdir(parents=True, exist_ok=True)
    df = build_panel()
    rng = np.random.default_rng(C.SEED)
    rows = [compare(df, n, H, s, rng) for n in PATTERNS for H in C.HORIZONS for s in SCOPES]
    res = pd.DataFrame([r for r in rows if r])
    main_family = res.scope.isin(["all", "liq1", f"liq{C.N_LIQ_GROUPS}"])
    res.loc[main_family, "q_bh"] = bh(res.loc[main_family, "p"])
    res.to_csv(C.OUT / "results.csv", index=False)

    counts = {
        "stocks": df.Symbol.nunique(), "stock_days": len(df),
        "date_min": str(df.Date.min().date()), "date_max": str(df.Date.max().date()),
        **{f"n_{n}": int(df[f"is_{n}"].sum()) for n in PATTERNS},
    }
    pd.Series(counts).to_csv(C.OUT / "sample.csv")
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.4f}".format)
    print(pd.Series(counts))
    print(res)


if __name__ == "__main__":
    main()
