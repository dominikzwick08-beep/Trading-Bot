"""Command line: python -m bot <command>

Phase 2 commands:
  fetch      download candles from Bybit (public data, no key) into data/
  backtest   run the backtest on the downloaded candles
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

from bot.config import BacktestConfig, CostModel, load_dotenv, symbols_from_env


def cmd_fetch(args: argparse.Namespace) -> None:
    from bot.data import bybit_public, store

    end_ms = int(time.time() * 1000)
    start_ms = end_ms - args.days * 86_400_000
    rules = {}
    for sym in args.symbols:
        df = bybit_public.fetch_klines(sym, args.interval, start_ms, end_ms)
        path = store.save(df, sym, args.interval)
        print(f"{sym}: {len(df)} candles -> {path}")
        rules[sym] = bybit_public.fetch_instrument_rules(sym)
        print(f"  Bybit rules: {rules[sym]}")
    Path("data").mkdir(exist_ok=True)
    Path("data/instrument_rules.json").write_text(json.dumps(rules, indent=2))


def cmd_backtest(args: argparse.Namespace) -> None:
    from bot.backtest.engine import run_backtest
    from bot.data import store
    from bot.strategy.demo_trend import DemoTrend

    candles = {s: store.load(s, args.interval) for s in args.symbols}
    strategy = DemoTrend()
    signals = {s: strategy.signals(df) for s, df in candles.items()}
    cfg = BacktestConfig(start_equity=args.equity,
                         costs=CostModel(fee_rate=args.fee, slippage_bps=args.slippage_bps))
    rules_path = Path("data/instrument_rules.json")
    if rules_path.is_file():
        rules = json.loads(rules_path.read_text())
        worst = max((r.get("min_order_value", 0) for r in rules.values()), default=0)
        if worst > 0:
            cfg = replace(cfg, min_order_value=worst)
    res = run_backtest(candles, signals, cfg, threshold=args.threshold)
    print(f"Strategy: {strategy.name} (placeholder, real rules come in Phase 3)")
    print(json.dumps(res.summary(), indent=2, default=str))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        res.trades_frame().to_csv(args.out, index=False)
        print(f"Trades -> {args.out}")


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(prog="python -m bot")
    sub = p.add_subparsers(dest="command", required=True)

    f = sub.add_parser("fetch", help="download candles from Bybit")
    f.add_argument("--symbols", nargs="+", default=list(symbols_from_env()))
    f.add_argument("--interval", default="60", help="minutes per candle (60 = 1h)")
    f.add_argument("--days", type=int, default=365)
    f.set_defaults(func=cmd_fetch)

    b = sub.add_parser("backtest", help="run backtest on downloaded candles")
    b.add_argument("--symbols", nargs="+", default=list(symbols_from_env()))
    b.add_argument("--interval", default="60")
    b.add_argument("--equity", type=float, default=50.0)
    b.add_argument("--fee", type=float, default=0.001, help="fee per side, 0.001 = 0.1 %%")
    b.add_argument("--slippage-bps", type=float, default=5.0)
    b.add_argument("--threshold", type=float, default=7.0)
    b.add_argument("--out", default="reports/backtest_trades.csv")
    b.set_defaults(func=cmd_backtest)

    args = p.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
