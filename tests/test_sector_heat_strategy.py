"""Tests for sector heat ranking behavior.
板块热度排序行为测试。
"""

from __future__ import annotations

import pandas as pd

from quant_stock.strategies.sector_heat import SectorHeatStrategy


def make_sector_bars(start: float, step: float, amount_base: float = 100_000_000) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=40, freq="B")
    close = pd.Series([start + step * index for index in range(40)], dtype=float)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close - 0.2,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 1_000_000,
            "amount": amount_base + pd.Series(range(40)) * amount_base * 0.03,
            "pct_chg": close.pct_change().fillna(0) * 100,
        }
    )


def test_sector_heat_strategy_ranks_stronger_sector_first() -> None:
    strategy = SectorHeatStrategy()
    result = strategy.evaluate_many(
        [
            {"code": "BK001", "name": "强板块", "bars": make_sector_bars(10, 1.0)},
            {"code": "BK002", "name": "弱板块", "bars": make_sector_bars(20, 0.1)},
        ]
    )

    assert result.iloc[0]["sector_name"] == "强板块"
    assert result.iloc[0]["heat_score"] > result.iloc[1]["heat_score"]


def test_sector_heat_strategy_skips_short_history() -> None:
    strategy = SectorHeatStrategy()
    result = strategy.evaluate_many(
        [{"code": "BK001", "name": "短历史", "bars": make_sector_bars(10, 1).head(5)}]
    )

    assert result.empty
