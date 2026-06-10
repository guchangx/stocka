"""AkShare implementation of the sector data-source interface.
行业板块数据源接口的 AkShare 实现。
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable

import pandas as pd

from quant_stock.data_sources.sector_base import SectorDataSource, SectorInfo


class AkShareIndustrySectorDataSource(SectorDataSource):
    """AkShare industry-sector data source.
    基于 AkShare 的行业板块数据源。

    Supported providers:
    - `em`: Eastmoney industry sectors
    - `ths`: TongHuaShun industry sectors
    支持的数据提供方：
    - `em`: 东方财富行业板块
    - `ths`: 同花顺行业板块
    """

    def __init__(
        self,
        provider: str = "em",
        retries: int = 3,
        retry_delay: float = 1.5,
    ) -> None:
        if provider not in {"em", "ths"}:
            raise ValueError("provider must be one of: em, ths")
        self.provider = provider
        self.retries = retries
        self.retry_delay = retry_delay
        self._ak = None

    def connect(self) -> None:
        """Load the AkShare module for later data requests.
        加载 AkShare 模块，以供后续数据请求使用。
        """
        import akshare as ak

        self._ak = ak

    def close(self) -> None:
        """Release the cached AkShare module reference.
        释放缓存的 AkShare 模块引用。
        """
        self._ak = None

    def list_sectors(self) -> Iterable[SectorInfo]:
        """Return industry sectors for the configured provider.
        返回当前配置数据提供方的行业板块列表。
        """
        self._ensure_connected()
        if self.provider == "ths":
            return self._list_ths_sectors()
        return self._list_em_sectors()

    def query_sector_daily_bars(
        self,
        sector: SectorInfo,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Load normalized daily bars for one industry sector.
        加载单个行业板块标准化后的日线行情数据。
        """
        self._ensure_connected()
        if self.provider == "ths":
            return self._query_ths_daily_bars(sector, start_date, end_date)
        return self._query_em_daily_bars(sector, start_date, end_date)

    def query_index_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Load normalized daily bars for a market benchmark index.
        加载市场基准指数标准化后的日线行情数据。
        """
        self._ensure_connected()
        frame = self._retry(
            self._ak.stock_zh_index_daily,
            symbol=symbol,
        )
        for column in ["volume", "amount", "pct_chg"]:
            if column not in frame.columns:
                frame[column] = pd.NA
        frame = self._normalize_bars(frame)
        if frame.empty:
            return frame
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        return frame[(frame["date"] >= start) & (frame["date"] <= end)].reset_index(drop=True)

    def _list_em_sectors(self) -> list[SectorInfo]:
        frame = self._retry(self._ak.stock_board_industry_name_em)
        if frame.empty:
            return []

        code_col = self._find_column(frame, ["板块代码", "代码"])
        name_col = self._find_column(frame, ["板块名称", "名称"])
        return [
            SectorInfo(
                code=str(row.get(code_col, "")),
                name=str(row.get(name_col, "")),
                source="akshare:em_industry",
            )
            for _, row in frame.iterrows()
        ]

    def _list_ths_sectors(self) -> list[SectorInfo]:
        frame = self._retry(self._ak.stock_board_industry_name_ths)
        if frame.empty:
            return []

        name_col = self._find_column(frame, ["name", "名称", "板块", "行业"])
        code_col = self._optional_column(frame, ["code", "代码", "板块代码"])
        sectors: list[SectorInfo] = []
        for index, row in frame.iterrows():
            name = str(row.get(name_col, ""))
            code = str(row.get(code_col, "")) if code_col else f"ths_{index}"
            if name:
                sectors.append(SectorInfo(code=code, name=name, source="akshare:ths_industry"))
        return sectors

    def _query_em_daily_bars(
        self,
        sector: SectorInfo,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        frame = self._retry(
            self._ak.stock_board_industry_hist_em,
            symbol=sector.name,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
            period="日k",
            adjust="",
        )
        return self._normalize_bars(frame)

    def _query_ths_daily_bars(
        self,
        sector: SectorInfo,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        frame = self._retry(
            self._ak.stock_board_industry_index_ths,
            symbol=sector.name,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
        )
        return self._normalize_bars(frame)

    def _normalize_bars(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Normalize provider-specific sector bar columns into the project schema.
        将供应商特有的板块行情列标准化为项目统一字段。
        """
        if frame.empty:
            return self._empty_bars()

        rename_map = {
            "日期": "date",
            "开盘": "open",
            "开盘价": "open",
            "收盘": "close",
            "收盘价": "close",
            "最高": "high",
            "最高价": "high",
            "最低": "low",
            "最低价": "low",
            "成交量": "volume",
            "成交额": "amount",
            "涨跌幅": "pct_chg",
            "涨跌额": "change",
            "换手率": "turn",
            "date": "date",
            "open": "open",
            "close": "close",
            "high": "high",
            "low": "low",
            "volume": "volume",
            "amount": "amount",
        }
        frame = frame.rename(columns=rename_map)
        required = ["date", "open", "high", "low", "close", "volume", "amount", "pct_chg"]
        for required_col in required:
            if required_col not in frame.columns:
                if required_col == "pct_chg":
                    frame[required_col] = pd.NA
                else:
                    raise KeyError(f"missing required sector bar column: {required_col}")

        frame = frame[required].copy()
        for col in ["open", "high", "low", "close", "volume", "amount", "pct_chg"]:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame["date"] = pd.to_datetime(frame["date"])
        frame["pct_chg"] = frame["pct_chg"].fillna(frame["close"].pct_change() * 100)
        return frame.sort_values("date").reset_index(drop=True)

    def _ensure_connected(self) -> None:
        if self._ak is None:
            raise RuntimeError("sector data source is not connected")

    def _retry(self, func: Callable, *args, **kwargs):
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                last_error = exc
                if attempt < self.retries:
                    time.sleep(self.retry_delay * attempt)
        raise RuntimeError(f"akshare request failed after {self.retries} attempts: {last_error}")

    @staticmethod
    def _find_column(frame: pd.DataFrame, candidates: list[str]) -> str:
        for candidate in candidates:
            if candidate in frame.columns:
                return candidate
        raise KeyError(
            f"missing columns, expected one of {candidates}, actual columns: {list(frame.columns)}"
        )

    @staticmethod
    def _optional_column(frame: pd.DataFrame, candidates: list[str]) -> str | None:
        for candidate in candidates:
            if candidate in frame.columns:
                return candidate
        return None

    @staticmethod
    def _empty_bars() -> pd.DataFrame:
        return pd.DataFrame(
            columns=["date", "open", "high", "low", "close", "volume", "amount", "pct_chg"]
        )
