"""Abstract data-source interface for stock market data.
股票市场数据源的抽象接口。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class StockInfo:
    """Basic stock metadata used by screeners.
    筛选器使用的基础股票元数据。
    """

    symbol: str
    name: str = ""
    ipo_date: str = ""
    out_date: str = ""
    type: str = ""
    status: str = ""


class DataSource(ABC):
    """Market data provider contract.
    市场数据提供方接口契约。

    Keep strategies dependent on this interface rather than a vendor SDK.
    让策略依赖该接口，而不是直接依赖供应商 SDK。
    """

    @abstractmethod
    def connect(self) -> None:
        """Open the provider connection or authenticate with the provider.
        打开数据提供方连接，或完成认证。
        """

    @abstractmethod
    def close(self) -> None:
        """Close the provider connection and release resources.
        关闭数据提供方连接并释放资源。
        """

    @abstractmethod
    def list_symbols(self, date: str | None = None) -> Iterable[StockInfo]:
        """Return tradable stock symbols for the given date.
        返回指定日期可交易的股票代码。
        """

    @abstractmethod
    def query_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust_flag: str = "2",
    ) -> pd.DataFrame:
        """Return daily OHLCV bars.
        返回日线 OHLCV 行情数据。

        Expected columns:
        date, symbol, open, high, low, close, volume, amount, turn, pct_chg
        期望列：
        date, symbol, open, high, low, close, volume, amount, turn, pct_chg
        """
