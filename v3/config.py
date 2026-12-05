"""v3 settings. Every rule here uses only information available at the
close of the signal day (no look-ahead)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_NP = ROOT / "data" / "step1_crude_data" / "np"
OUT = ROOT / "v3" / "output"

# --- candle shape (same thresholds as the v2 thesis) ---
WICK_TO_BODY = 2.0        # long wick >= 2x body
SMALL_WICK_FRAC = 0.10    # opposite wick <= 10% of the day's range

# --- trend BEFORE the candle (uses closes up to t-1 only) ---
TREND_SMA = 20            # prior close vs trailing 20-day average
TREND_LOOKBACK = 10       # prior close vs close 10 sessions earlier

# --- long-wick controls ---
LONG_WICK_MIN_FRAC = 0.5  # control days: dominant wick >= 50% of range
N_WICK_BINS = 5           # match pattern vs control within wick-size bins x year

# --- trading ---
HORIZONS = [1, 2, 4, 8]   # sessions held; entry = next day's open, exit = close
# ASSUMED NEPSE costs - verify against the current SEBON/NEPSE fee schedule.
BROKER_PER_SIDE = 0.0040
SEBON_PER_SIDE = 0.00015
CGT_SHORT_TERM = 0.075    # on positive gains only (individual, < 1 year)
PRICE_LIMIT = 0.10        # daily circuit; bigger moves = corporate action (bonus/right)
MAX_CALENDAR_GAP = 10     # days; larger gaps = halt/closure, window discarded

# --- liquidity ---
LIQ_WINDOW = 60           # trailing median turnover (NPR), lagged one day
N_LIQ_GROUPS = 5

# --- testing ---
N_BOOT = 2000
FDR_Q = 0.05
HOLDOUT_START = "2023-01-01"  # discovery before, holdout after
SEED = 7
