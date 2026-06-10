"""Tests for stock universe metadata filters.
股票池元数据过滤规则测试。
"""

from __future__ import annotations

from quant_stock.data_sources.base import StockInfo
from quant_stock.filters import StockFilterConfig, StockUniverseFilter


def test_filter_excludes_st_stock() -> None:
    stock_filter = StockUniverseFilter(StockFilterConfig(exclude_st=True))

    assert not stock_filter.accept(
        StockInfo(symbol="sh.600000", name="ST测试", ipo_date="2020-01-01", status="1"),
        as_of="2026-05-22",
    )


def test_filter_excludes_recent_ipo() -> None:
    stock_filter = StockUniverseFilter(StockFilterConfig(min_listing_days=180))

    assert not stock_filter.accept(
        StockInfo(symbol="sh.600000", name="测试", ipo_date="2026-03-01", status="1"),
        as_of="2026-05-22",
    )


def test_filter_can_exclude_star_market() -> None:
    stock_filter = StockUniverseFilter(StockFilterConfig(include_star_market=False))

    assert not stock_filter.accept(
        StockInfo(symbol="sh.688001", name="测试", ipo_date="2020-01-01", status="1"),
        as_of="2026-05-22",
    )


def test_filter_keeps_normal_main_board_stock() -> None:
    stock_filter = StockUniverseFilter()

    assert stock_filter.accept(
        StockInfo(symbol="sh.600000", name="浦发银行", ipo_date="1999-11-10", status="1"),
        as_of="2026-05-22",
    )
