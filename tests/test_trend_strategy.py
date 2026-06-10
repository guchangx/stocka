"""Tests for the reusable stock trend-selection strategy.
通用个股趋势筛选策略测试。
"""

from __future__ import annotations

import pandas as pd

from quant_stock.strategies.trend import TrendConfig, TrendSelectionStrategy


def make_bars(days: int = 160) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=days, freq="B")
    close = pd.Series(range(10, 10 + days), dtype=float)
    return pd.DataFrame(
        {
            "date": dates,
            "symbol": "sh.600000",
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1_000_000 + pd.Series(range(days)) * 10_000,
            "amount": 100_000_000 + pd.Series(range(days)) * 1_000_000,
        }
    )


def test_trend_strategy_selects_strong_uptrend() -> None:
    strategy = TrendSelectionStrategy(
        TrendConfig(
            min_history_days=130,
            min_momentum=0.01,
            min_amount=50_000_000,
            require_volume_expansion=False,
        )
    )

    result = strategy.evaluate(make_bars())

    assert result["selected"] is True
    assert result["score"] > 0


def test_trend_strategy_rejects_short_history() -> None:
    strategy = TrendSelectionStrategy(TrendConfig(min_history_days=130))

    result = strategy.evaluate(make_bars(days=30))

    assert result["selected"] is False
    assert result["reason"] == "not_enough_history"
