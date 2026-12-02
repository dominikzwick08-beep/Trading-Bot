"""Strategy interface.

A strategy turns candles into one row per candle, computed ONLY from data up to and
including that candle's close (no peeking into the future):

    score   0..10   how strong the buy signal is (trade only at >= threshold)
    stop    price   stop-loss for a trade opened on the next candle
    target  price   take-profit for that trade
"""
from __future__ import annotations

from typing import Protocol

import pandas as pd

SIGNAL_COLUMNS = ["score", "stop", "target"]


class Strategy(Protocol):
    name: str

    def signals(self, candles: pd.DataFrame) -> pd.DataFrame: ...
