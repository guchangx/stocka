"""Tests for sector trend-selection behavior.
行业趋势筛选行为测试。
"""

from __future__ import annotations

import pandas as pd

from quant_stock.strategies.sector_trend import SectorTrendConfig, SectorTrendStrategy


def make_sector_bars(days: int = 160) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=days, freq="B")
    close = pd.Series(range(10, 10 + days), dtype=float)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1_000_000 + pd.Series(range(days)) * 10_000,
            "amount": 100_000_000 + pd.Series(range(days)) * 1_000_000,
            "pct_chg": close.pct_change().fillna(0) * 100,
        }
    )


def make_benchmark_bars(days: int = 160) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=days, freq="B")
    close = pd.Series([100 + index * 0.2 for index in range(days)], dtype=float)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close - 0.2,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 10_000_000,
            "amount": 10_000_000_000,
            "pct_chg": close.pct_change().fillna(0) * 100,
        }
    )


def test_sector_trend_strategy_selects_strong_sector() -> None:
    strategy = SectorTrendStrategy(
        SectorTrendConfig(
            min_history_days=130,
            min_momentum=0.01,
            require_volume_expansion=False,
        )
    )

    result = strategy.evaluate_many(
        [{"code": "BK001", "name": "强趋势行业", "bars": make_sector_bars()}],
        benchmark_bars=make_benchmark_bars(),
    )

    assert len(result) == 1
    assert bool(result.iloc[0]["selected"]) is True
    assert result.iloc[0]["sector_name"] == "强趋势行业"
    assert result.iloc[0]["selection_score"] == result.iloc[0]["diagnostic_score"]


def test_sector_trend_strategy_skips_rejected_sector_by_default() -> None:
    strategy = SectorTrendStrategy(SectorTrendConfig(min_history_days=130))

    result = strategy.evaluate_many(
        [{"code": "BK001", "name": "短历史行业", "bars": make_sector_bars(days=30)}],
        benchmark_bars=make_benchmark_bars(),
    )

    assert result.empty


def test_sector_trend_strategy_can_show_rejected_sector() -> None:
    strategy = SectorTrendStrategy(SectorTrendConfig(min_history_days=130))

    result = strategy.evaluate_many(
        [{"code": "BK001", "name": "短历史行业", "bars": make_sector_bars(days=30)}],
        benchmark_bars=make_benchmark_bars(),
        selected_only=False,
    )

    assert len(result) == 1
    assert bool(result.iloc[0]["selected"]) is False
    assert result.iloc[0]["reason"] == "not_enough_history"
    assert result.iloc[0]["selection_score"] == 0.0


def test_sector_trend_strategy_reports_relative_momentum() -> None:
    strategy = SectorTrendStrategy(
        SectorTrendConfig(
            min_history_days=130,
            min_momentum=0.01,
            require_volume_expansion=False,
        )
    )

    result = strategy.evaluate_many(
        [{"code": "BK001", "name": "强趋势行业", "bars": make_sector_bars()}],
        benchmark_bars=make_benchmark_bars(),
    )

    assert result.iloc[0]["sector_momentum"] > result.iloc[0]["benchmark_momentum"]
    assert result.iloc[0]["momentum"] == (
        result.iloc[0]["sector_momentum"] - result.iloc[0]["benchmark_momentum"]
    )
