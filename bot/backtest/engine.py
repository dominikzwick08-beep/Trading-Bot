"""Backtest engine for long-only spot trading, with fees and slippage.

Rules the engine follows (written to be pessimistic rather than flattering):

* A signal is computed at a candle's close. The trade is entered at the NEXT candle's
  open, plus slippage. Never at the price that produced the signal.
* Every fill pays the fee (default 0.1 %) and slippage (default 5 bp) against us.
* Stop-loss and take-profit are checked against each candle's low/high. If both could
  have been hit inside the same candle, we assume the stop was hit first.
* If a candle opens below the stop (price gap), the exit is at that open, not at the stop.
* Position size: risk_per_trade of equity is lost if the stop is hit (fees included),
  capped by max_position_fraction of equity and by free cash.
* Orders below the minimum order value are skipped and recorded as "missed".
* Positions still open at the end are closed at the last close.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from bot.config import BacktestConfig


@dataclass
class Position:
    symbol: str
    entry_time: pd.Timestamp
    entry_price: float
    qty: float
    stop: float
    target: float
    entry_fee: float
    score: float


@dataclass
class Trade:
    symbol: str
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    entry_price: float
    exit_price: float
    qty: float
    fees: float
    pnl: float          # net of all fees
    reason: str         # stop | target | end
    score: float


@dataclass
class BacktestResult:
    equity: pd.Series
    trades: list[Trade]
    missed: list[dict]
    config: BacktestConfig
    benchmark: dict[str, float] = field(default_factory=dict)

    def trades_frame(self) -> pd.DataFrame:
        return pd.DataFrame([t.__dict__ for t in self.trades])

    def summary(self) -> dict:
        eq = self.equity
        start = self.config.start_equity
        peak = eq.cummax()
        max_dd = float(((eq - peak) / peak).min()) if len(eq) else 0.0
        pnls = np.array([t.pnl for t in self.trades])
        wins, losses = pnls[pnls > 0], pnls[pnls <= 0]
        gross_loss = -losses.sum()
        return {
            "start_equity": start,
            "end_equity": round(float(eq.iloc[-1]), 4) if len(eq) else start,
            "return_pct": round((float(eq.iloc[-1]) / start - 1) * 100, 2) if len(eq) else 0.0,
            "max_drawdown_pct": round(max_dd * 100, 2),
            "trades": len(self.trades),
            "hit_rate_pct": round(len(wins) / len(pnls) * 100, 1) if len(pnls) else 0.0,
            "avg_trade_pnl": round(float(pnls.mean()), 4) if len(pnls) else 0.0,
            "profit_factor": round(float(wins.sum() / gross_loss), 2) if gross_loss > 0 else None,
            "fees_paid": round(sum(t.fees for t in self.trades), 4),
            "missed_signals": len(self.missed),
            "buy_and_hold_pct": {k: round(v * 100, 2) for k, v in self.benchmark.items()},
        }


def _size(equity: float, cash: float, entry: float, stop: float, cfg: BacktestConfig) -> float:
    """Quantity so that hitting the stop loses about risk_per_trade of equity, fees included."""
    fee, slip = cfg.costs.fee_rate, cfg.costs.slippage
    exit_at_stop = stop * (1 - slip)
    loss_per_unit = entry * (1 + fee) - exit_at_stop * (1 - fee)
    if loss_per_unit <= 0:
        return 0.0
    qty = (equity * cfg.risk_per_trade) / loss_per_unit
    max_value = min(equity * cfg.max_position_fraction, cash / (1 + fee))
    return max(0.0, min(qty, max_value / entry))


def run_backtest(candles: dict[str, pd.DataFrame], signals: dict[str, pd.DataFrame],
                 cfg: BacktestConfig | None = None, threshold: float = 7.0) -> BacktestResult:
    cfg = cfg or BacktestConfig()
    fee, slip = cfg.costs.fee_rate, cfg.costs.slippage
    min_value = cfg.min_order_value

    cash = cfg.start_equity
    positions: dict[str, Position] = {}
    pending: dict[str, pd.Series] = {}      # symbol -> signal row from previous close
    last_close: dict[str, float] = {}
    trades: list[Trade] = []
    missed: list[dict] = []
    equity_points: dict[pd.Timestamp, float] = {}

    timeline = sorted(set().union(*[df.index for df in candles.values()]))

    def mark_to_market() -> float:
        return cash + sum(p.qty * last_close.get(s, p.entry_price) for s, p in positions.items())

    def close_position(pos: Position, t: pd.Timestamp, raw_price: float, reason: str) -> None:
        nonlocal cash
        exit_price = raw_price * (1 - slip)
        proceeds = pos.qty * exit_price
        exit_fee = proceeds * fee
        cash += proceeds - exit_fee
        cost = pos.qty * pos.entry_price
        trades.append(Trade(pos.symbol, pos.entry_time, t, pos.entry_price, exit_price, pos.qty,
                            pos.entry_fee + exit_fee, proceeds - exit_fee - cost - pos.entry_fee,
                            reason, pos.score))
        del positions[pos.symbol]

    for t in timeline:
        for sym, df in candles.items():
            if t not in df.index:
                continue
            bar = df.loc[t]
            o, h, l, c = bar["open"], bar["high"], bar["low"], bar["close"]

            # 1) enter on this open if the previous close gave a signal
            sig = pending.pop(sym, None)
            if sig is not None and sym not in positions:
                entry = o * (1 + slip)
                if sig["stop"] >= entry:
                    missed.append({"time": t, "symbol": sym, "reason": "stop above entry (gap)"})
                else:
                    qty = _size(mark_to_market(), cash, entry, sig["stop"], cfg)
                    value = qty * entry
                    if value < min_value:
                        missed.append({"time": t, "symbol": sym, "reason": "below min order value",
                                       "value": round(value, 4)})
                    else:
                        entry_fee = value * fee
                        cash -= value + entry_fee
                        positions[sym] = Position(sym, t, entry, qty, float(sig["stop"]),
                                                  float(sig["target"]), entry_fee, float(sig["score"]))

            # 2) manage open position on this candle (stop first if both touched)
            pos = positions.get(sym)
            if pos is not None:
                if l <= pos.stop:
                    close_position(pos, t, min(o, pos.stop), "stop")
                elif h >= pos.target:
                    close_position(pos, t, max(o, pos.target), "target")

            last_close[sym] = c

            # 3) signal at this close -> pending entry on next open
            if sym not in positions and sym in signals and t in signals[sym].index:
                row = signals[sym].loc[t]
                if row["score"] >= threshold and np.isfinite(row["stop"]):
                    if len(positions) + len(pending) < cfg.max_open_positions:
                        pending[sym] = row
                    else:
                        missed.append({"time": t, "symbol": sym, "reason": "max open positions"})

        equity_points[t] = mark_to_market()

    for sym, pos in list(positions.items()):
        close_position(pos, timeline[-1], last_close[sym], "end")
    if timeline:
        equity_points[timeline[-1]] = cash

    benchmark = {sym: float(df["close"].iloc[-1] / df["open"].iloc[0] - 1)
                 for sym, df in candles.items() if len(df)}
    return BacktestResult(pd.Series(equity_points, dtype=float).sort_index(), trades, missed,
                          cfg, benchmark)
