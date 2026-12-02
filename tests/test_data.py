from bot.data.bybit_public import parse_klines
from bot.data import store
from bot.config import symbols_from_env, DEFAULT_SYMBOLS


def test_parse_klines_sorts_oldest_first():
    rows = [["1767228000000", "2", "3", "1", "2.5", "10", "25"],
            ["1767224400000", "1", "2", "0.5", "2", "5", "10"]]
    df = parse_klines(rows)
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index.is_monotonic_increasing
    assert df["close"].iloc[-1] == 2.5


def test_store_roundtrip(tmp_path):
    rows = [["1767224400000", "1", "2", "0.5", "2", "5", "10"]]
    df = parse_klines(rows)
    store.save(df, "BTCUSDT", "60", tmp_path)
    back = store.load("BTCUSDT", "60", tmp_path)
    assert back.equals(df)


def test_symbols_from_env(monkeypatch):
    monkeypatch.delenv("SYMBOLS", raising=False)
    assert symbols_from_env() == DEFAULT_SYMBOLS
    monkeypatch.setenv("SYMBOLS", "btcusdt, ethusdt")
    assert symbols_from_env() == ("BTCUSDT", "ETHUSDT")
