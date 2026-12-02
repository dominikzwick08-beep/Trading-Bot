"""Settings. Secrets come only from environment variables / a local .env file.

Nothing in here may log or print API keys.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")


def load_dotenv(path: str | os.PathLike = ".env") -> None:
    """Minimal .env reader (KEY=VALUE lines). Existing env vars win."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def symbols_from_env() -> tuple[str, ...]:
    raw = os.environ.get("SYMBOLS", "")
    items = tuple(s.strip().upper() for s in raw.split(",") if s.strip())
    return items or DEFAULT_SYMBOLS


@dataclass(frozen=True)
class CostModel:
    """Trading costs used by the backtest.

    fee_rate: Bybit standard spot fee per side (0.1 %). Taker assumed for both sides.
    slippage_bps: extra price penalty per fill, in basis points (1 bp = 0.01 %).
    """

    fee_rate: float = 0.001
    slippage_bps: float = 5.0

    @property
    def slippage(self) -> float:
        return self.slippage_bps / 10_000


@dataclass(frozen=True)
class BacktestConfig:
    start_equity: float = 50.0          # USDT, roughly 50 EUR
    risk_per_trade: float = 0.02        # 2 % of equity lost if the stop is hit
    max_position_fraction: float = 0.5  # one position may use at most 50 % of equity
    max_open_positions: int = 2
    min_order_value: float = 5.0        # USDT; replaced by real Bybit values when known
    costs: CostModel = field(default_factory=CostModel)
