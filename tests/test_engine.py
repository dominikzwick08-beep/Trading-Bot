import math

import pytest

from bot.backtest.engine import run_backtest
from bot.config import BacktestConfig, CostModel
from tests.helpers import candles, signals_at

NO_COSTS = CostModel(fee_rate=0.0, slippage_bps=0.0)


def flat(n, price=100.0):
    return [(price, price, price, price)] * n


def test_enters_on_next_open_not_signal_close():
    rows = flat(2) + [(110, 111, 109, 110)] + flat(2, 110)
    df = candles(rows)
    sig = signals_at(df, {1: (9, 90, 200)})
    res = run_backtest({"X": df}, {"X": sig}, BacktestConfig(costs=NO_COSTS))
    t = res.trades[0]
    assert t.entry_time == df.index[2]
    assert t.entry_price == 110          # next open, not the signal candle's 100


def test_below_threshold_no_trade():
    df = candles(flat(5))
    sig = signals_at(df, {1: (6.9, 90, 120)})
    res = run_backtest({"X": df}, {"X": sig})
    assert res.trades == []


def test_stop_loss_costs_about_risk_per_trade():
    rows = flat(3) + [(100, 101, 94, 95)] + flat(2, 95)
    df = candles(rows)
    sig = signals_at(df, {1: (8, 95, 120)})
    cfg = BacktestConfig(start_equity=1000, max_position_fraction=1.0)
    res = run_backtest({"X": df}, {"X": sig}, cfg)
    t = res.trades[0]
    assert t.reason == "stop"
    assert t.pnl == pytest.approx(-20.0, rel=1e-6)   # 2 % of 1000, fees included


def test_stop_wins_when_stop_and_target_in_same_candle():
    rows = flat(2) + [(100, 130, 80, 100)] + flat(2)
    df = candles(rows)
    sig = signals_at(df, {1: (8, 90, 120)})
    res = run_backtest({"X": df}, {"X": sig}, BacktestConfig(costs=NO_COSTS))
    assert res.trades[0].reason == "stop"


def test_gap_below_stop_fills_at_open():
    rows = flat(3) + [(80, 82, 79, 81)] + flat(1, 81)
    df = candles(rows)
    sig = signals_at(df, {1: (8, 95, 120)})
    res = run_backtest({"X": df}, {"X": sig}, BacktestConfig(costs=NO_COSTS))
    t = res.trades[0]
    assert t.exit_price == 80


def test_target_hit_is_profitable_and_fees_are_charged():
    rows = flat(3) + [(100, 112, 99, 111)] + flat(1, 111)
    df = candles(rows)
    sig = signals_at(df, {1: (8, 95, 110)})
    costs = CostModel(fee_rate=0.001, slippage_bps=5)
    res = run_backtest({"X": df}, {"X": sig}, BacktestConfig(costs=costs))
    t = res.trades[0]
    assert t.reason == "target"
    assert t.entry_price == pytest.approx(100 * 1.0005)
    assert t.exit_price == pytest.approx(110 * 0.9995)
    gross = t.qty * (t.exit_price - t.entry_price)
    assert t.fees > 0
    assert t.pnl == pytest.approx(gross - t.fees)


def test_final_equity_equals_start_plus_pnl():
    rows = flat(3) + [(100, 112, 99, 111)] + flat(2, 111)
    df = candles(rows)
    sig = signals_at(df, {1: (8, 95, 110)})
    res = run_backtest({"X": df}, {"X": sig})
    assert res.equity.iloc[-1] == pytest.approx(50 + sum(t.pnl for t in res.trades))


def test_position_capped_by_max_fraction():
    df = candles(flat(5))
    sig = signals_at(df, {1: (8, 99.9, 120)})   # tiny stop distance -> huge raw size
    cfg = BacktestConfig(start_equity=50, costs=NO_COSTS, max_position_fraction=0.5)
    res = run_backtest({"X": df}, {"X": sig}, cfg)
    t = res.trades[0]
    assert t.qty * t.entry_price <= 25 + 1e-9


def test_below_min_order_value_is_skipped():
    df = candles(flat(5))
    sig = signals_at(df, {1: (8, 50, 200)})     # wide stop -> small position
    cfg = BacktestConfig(start_equity=50, costs=NO_COSTS, min_order_value=5.0)
    res = run_backtest({"X": df}, {"X": sig}, cfg)
    assert res.trades == []
    assert res.missed[0]["reason"] == "below min order value"


def test_max_open_positions_respected():
    dfs = {s: candles(flat(6)) for s in ("A", "B", "C")}
    sigs = {s: signals_at(df, {1: (9, 95, 200)}) for s, df in dfs.items()}
    cfg = BacktestConfig(start_equity=1000, max_open_positions=2)
    res = run_backtest(dfs, sigs, cfg)
    assert len(res.trades) == 2
    assert any(m["reason"] == "max open positions" for m in res.missed)


def test_open_position_closed_at_end():
    df = candles(flat(4))
    sig = signals_at(df, {1: (8, 90, 120)})
    res = run_backtest({"X": df}, {"X": sig})
    assert res.trades[-1].reason == "end"


def test_summary_fields():
    df = candles(flat(4))
    res = run_backtest({"X": df}, {"X": signals_at(df, {})})
    s = res.summary()
    assert s["trades"] == 0 and s["return_pct"] == 0.0 and math.isclose(s["end_equity"], 50)
