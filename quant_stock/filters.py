"""Stock universe filters based on listing metadata.
基于上市元数据的股票池过滤规则。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from quant_stock.data_sources.base import StockInfo


@dataclass(frozen=True)
class StockFilterConfig:
    """Configuration for metadata-based stock universe filters.
    基于元数据的股票池过滤配置。
    """

    exclude_st: bool = True
    min_listing_days: int = 180
    require_active_status: bool = True
    include_main_board: bool = True
    include_star_market: bool = True
    include_chinext: bool = True


class StockUniverseFilter:
    """Fast metadata filters applied before fetching daily bars.
    在拉取日线行情前快速应用股票元数据过滤规则。
    """

    def __init__(self, config: StockFilterConfig | None = None) -> None:
        self.config = config or StockFilterConfig()

    def filter(self, stocks: list[StockInfo], as_of_date: str) -> list[StockInfo]:
        """Filter a stock list by metadata as of the given date.
        按指定日期的元数据过滤股票列表。
        """
        as_of = pd.to_datetime(as_of_date)
        return [stock for stock in stocks if self.accept(stock, as_of)]

    def accept(self, stock: StockInfo, as_of: str | pd.Timestamp) -> bool:
        """Return whether one stock passes the configured universe rules.
        返回单只股票是否通过当前股票池规则。
        """
        cfg = self.config
        as_of = pd.to_datetime(as_of)
        if cfg.exclude_st and self._is_st(stock):
            return False
        if cfg.require_active_status and stock.status and stock.status != "1":
            return False
        if stock.out_date:
            out_date = pd.to_datetime(stock.out_date, errors="coerce")
            if pd.notna(out_date) and out_date <= as_of:
                return False
        if not self._is_allowed_board(stock.symbol):
            return False
        if cfg.min_listing_days > 0 and stock.ipo_date:
            ipo_date = pd.to_datetime(stock.ipo_date, errors="coerce")
            if pd.notna(ipo_date) and (as_of - ipo_date).days < cfg.min_listing_days:
                return False
        return True

    def _is_allowed_board(self, symbol: str) -> bool:
        cfg = self.config
        if cfg.include_main_board and symbol.startswith(("sh.60", "sz.00")):
            return True
        if cfg.include_star_market and symbol.startswith("sh.68"):
            return True
        if cfg.include_chinext and symbol.startswith("sz.30"):
            return True
        return False

    @staticmethod
    def _is_st(stock: StockInfo) -> bool:
        upper_name = stock.name.upper()
        return "ST" in upper_name or "退" in stock.name
