"""Baostock implementation of the stock data-source interface.
股票数据源接口的 Baostock 实现。
"""

from __future__ import annotations

from typing import Iterable

import pandas as pd

from quant_stock.data_sources.base import DataSource, StockInfo


class BaostockDataSource(DataSource):
    """Baostock-backed data source.
    基于 Baostock 的股票数据源。

    Baostock symbols use the form `sh.600000` or `sz.000001`.
    Baostock 股票代码格式为 `sh.600000` 或 `sz.000001`。
    """

    def __init__(self) -> None:
        self._bs = None
        self._connected = False

    def connect(self) -> None:
        """Open a Baostock login session.
        打开 Baostock 登录会话。
        """
        import baostock as bs

        if self._connected:
            return

        result = bs.login()
        if result.error_code != "0":
            raise RuntimeError(f"baostock login failed: {result.error_msg}")

        self._bs = bs
        self._connected = True

    def close(self) -> None:
        """Close the active Baostock session.
        关闭当前 Baostock 会话。
        """
        if self._connected and self._bs is not None:
            self._bs.logout()
        self._connected = False
        self._bs = None

    def list_symbols(self, date: str | None = None) -> Iterable[StockInfo]:
        """Load common A-share symbols and enrich them with basic metadata.
        加载普通 A 股代码，并补充基础元数据。
        """
        self._ensure_connected()
        rs = self._bs.query_all_stock(day=date or "")
        self._raise_on_error(rs, "query_all_stock")

        basic_info = self._query_basic_info()
        rows: list[StockInfo] = []
        while rs.next():
            item = dict(zip(rs.fields, rs.get_row_data()))
            code = item.get("code", "")
            if not self._is_common_a_share(code):
                continue
            basic = basic_info.get(code, {})
            rows.append(
                StockInfo(
                    symbol=code,
                    name=basic.get("code_name", item.get("code_name", "")),
                    ipo_date=basic.get("ipoDate", item.get("ipoDate", "")),
                    out_date=basic.get("outDate", item.get("outDate", "")),
                    type=basic.get("type", item.get("type", "")),
                    status=basic.get("status", item.get("status", "")),
                )
            )
        return rows

    def query_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust_flag: str = "2",
    ) -> pd.DataFrame:
        """Load normalized daily bars for a single stock symbol.
        加载单只股票标准化后的日线行情数据。
        """
        self._ensure_connected()
        fields = ",".join(
            [
                "date",
                "code",
                "open",
                "high",
                "low",
                "close",
                "preclose",
                "volume",
                "amount",
                "adjustflag",
                "turn",
                "tradestatus",
                "pctChg",
                "peTTM",
                "pbMRQ",
                "psTTM",
                "pcfNcfTTM",
                "isST",
            ]
        )
        rs = self._bs.query_history_k_data_plus(
            symbol,
            fields,
            start_date=start_date,
            end_date=end_date,
            frequency="d",
            adjustflag=adjust_flag,
        )
        self._raise_on_error(rs, f"query_history_k_data_plus({symbol})")

        rows: list[list[str]] = []
        while rs.next():
            rows.append(rs.get_row_data())

        frame = pd.DataFrame(rows, columns=rs.fields)
        if frame.empty:
            return self._empty_bars()

        frame = frame.rename(columns={"code": "symbol", "pctChg": "pct_chg"})
        for col in [
            "open",
            "high",
            "low",
            "close",
            "preclose",
            "volume",
            "amount",
            "turn",
            "pct_chg",
            "peTTM",
            "pbMRQ",
            "psTTM",
            "pcfNcfTTM",
        ]:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")

        frame["date"] = pd.to_datetime(frame["date"])
        frame = frame[frame["tradestatus"] == "1"].copy()
        frame = frame.sort_values("date").reset_index(drop=True)
        return frame

    def _ensure_connected(self) -> None:
        if not self._connected or self._bs is None:
            raise RuntimeError("data source is not connected")

    def _query_basic_info(self) -> dict[str, dict[str, str]]:
        rs = self._bs.query_stock_basic()
        self._raise_on_error(rs, "query_stock_basic")

        rows: dict[str, dict[str, str]] = {}
        while rs.next():
            item = dict(zip(rs.fields, rs.get_row_data()))
            code = item.get("code", "")
            if code:
                rows[code] = item
        return rows

    @staticmethod
    def _raise_on_error(result, operation: str) -> None:
        if result.error_code != "0":
            raise RuntimeError(f"baostock {operation} failed: {result.error_msg}")

    @staticmethod
    def _is_common_a_share(symbol: str) -> bool:
        return symbol.startswith(("sh.60", "sh.68", "sz.00", "sz.30"))

    @staticmethod
    def _empty_bars() -> pd.DataFrame:
        return pd.DataFrame(
            columns=[
                "date",
                "symbol",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "amount",
                "turn",
                "pct_chg",
            ]
        )
