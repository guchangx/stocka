"""Abstract data-source interface for sector market data.
行业板块市场数据源的抽象接口。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class SectorInfo:
    """Basic sector metadata used by sector screeners.
    板块筛选器使用的基础板块元数据。
    """

    code: str
    name: str
    source: str = ""


class SectorDataSource(ABC):
    """Sector data provider contract.
    板块数据提供方接口契约。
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
    def list_sectors(self) -> Iterable[SectorInfo]:
        """Return available sectors from the provider.
        返回数据提供方可用的板块列表。
        """

    @abstractmethod
    def query_sector_daily_bars(
        self,
        sector: SectorInfo,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Return sector daily OHLCV bars.
        返回板块日线 OHLCV 行情数据。

        Expected columns:
        date, open, high, low, close, volume, amount, pct_chg
        期望列：
        date, open, high, low, close, volume, amount, pct_chg
        """

    @abstractmethod
    def query_index_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Return index daily OHLCV bars used as a benchmark.
        返回作为基准的大盘指数日线 OHLCV 行情数据。

        Expected columns:
        date, open, high, low, close, volume, amount, pct_chg
        期望列：
        date, open, high, low, close, volume, amount, pct_chg
        """
