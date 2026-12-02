"""PLACEHOLDER strategy, only used to exercise the backtest engine in Phase 2.

It is NOT the strategy the bot will trade. The real rules are built and tested in Phase 3.
"""
from __future__ import annotations

import pandas as pd


def atr(c: pd.DataFrame, n: int = 14) -> pd.Series:
    prev_close = c["close"].shift(1)
    tr = pd.concat([c["high"] - c["low"],
                    (c["high"] - prev_close).abs(),
                    (c["low"] - prev_close).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(n).mean()
    loss = (-delta.clip(upper=0)).rolling(n).mean()
    rs = gain / loss.replace(0, float("nan"))
    return 100 - 100 / (1 + rs)


class DemoTrend:
    name = "demo_trend"

    def __init__(self, fast: int = 20, slow: int = 50, stop_atr: float = 2.0,
                 target_atr: float = 3.0):
        self.fast, self.slow = fast, slow
        self.stop_atr, self.target_atr = stop_atr, target_atr

    def signals(self, candles: pd.DataFrame) -> pd.DataFrame:
        c = candles
        ema_fast = c["close"].ewm(span=self.fast, adjust=False).mean()
        ema_slow = c["close"].ewm(span=self.slow, adjust=False).mean()
        a = atr(c)
        r = rsi(c["close"])
        vol_ratio = c["volume"] / c["volume"].rolling(20).mean()

        score = pd.Series(0.0, index=c.index)
        score += 3 * (c["close"] > ema_slow)                 # long-term trend up
        score += 2 * (ema_fast > ema_slow)                   # short trend above long
        score += 2 * ((r > 50) & (r < 70))                   # momentum, not overheated
        score += 1 * (vol_ratio > 1.0)                       # above-average volume
        score += 2 * (ema_fast.diff() > 0)                   # fast trend still rising
        score[a.isna() | ema_slow.isna()] = 0                # not enough history yet

        return pd.DataFrame({
            "score": score.clip(0, 10),
            "stop": c["close"] - self.stop_atr * a,
            "target": c["close"] + self.target_atr * a,
        }, index=c.index)
