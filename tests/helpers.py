import pandas as pd


def candles(rows, start="2026-01-01", freq="1h"):
    """rows: list of (open, high, low, close)."""
    idx = pd.date_range(start, periods=len(rows), freq=freq, tz="UTC", name="time")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    df["volume"] = 1.0
    return df


def signals_at(df, entries):
    """entries: {bar_index: (score, stop, target)}; all other bars score 0."""
    s = pd.DataFrame({"score": 0.0, "stop": float("nan"), "target": float("nan")}, index=df.index)
    for i, (score, stop, target) in entries.items():
        s.iloc[i] = [score, stop, target]
    return s
