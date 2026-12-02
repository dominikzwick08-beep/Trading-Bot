import numpy as np
import pandas as pd

from bot.strategy.demo_trend import DemoTrend


def test_no_lookahead():
    """Signals up to candle i must not change when later candles are added."""
    rng = np.random.default_rng(0)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))
    idx = pd.date_range("2026-01-01", periods=300, freq="1h", tz="UTC")
    df = pd.DataFrame({"open": close, "high": close * 1.005, "low": close * 0.995,
                       "close": close, "volume": rng.uniform(1, 2, 300)}, index=idx)
    full = DemoTrend().signals(df)
    part = DemoTrend().signals(df.iloc[:200])
    pd.testing.assert_frame_equal(full.iloc[:200], part)
    assert full["score"].between(0, 10).all()
