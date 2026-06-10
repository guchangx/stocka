"""Stock-level screener orchestration for trend strategies.
个股级趋势策略筛选编排模块。
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from quant_stock.data_sources.base import DataSource, StockInfo
from quant_stock.filters import StockUniverseFilter
from quant_stock.strategies.trend import TrendSelectionStrategy


class TrendScreener:
    """Run a trend strategy against symbols from a data source.
    对数据源中的股票代码执行趋势筛选策略。
    """

    def __init__(
        self,
        data_source: DataSource,
        strategy: TrendSelectionStrategy | None = None,
        universe_filter: StockUniverseFilter | None = None,
    ) -> None:
        self.data_source = data_source
        self.strategy = strategy or TrendSelectionStrategy()
        self.universe_filter = universe_filter

    def screen(
        self,
        start_date: str,
        end_date: str,
        symbols: Iterable[str] | None = None,
        adjust_flag: str = "2",
        selected_only: bool = True,
        limit: int | None = None,
        progress_output: str | Path | None = None,
        checkpoint_interval: int = 100,
    ) -> pd.DataFrame:
        """Evaluate the configured stock universe and return ranked results.
        评估配置的股票池，并返回排序后的筛选结果。
        """
        stock_infos = self._resolve_symbols(symbols, end_date)
        if symbols is None and self.universe_filter is not None:
            stock_infos = self.universe_filter.filter(stock_infos, as_of_date=end_date)
        if limit is not None:
            stock_infos = stock_infos[:limit]

        results: list[dict] = []

        for index, stock in enumerate(stock_infos, start=1):
            try:
                bars = self.data_source.query_daily_bars(
                    stock.symbol,
                    start_date=start_date,
                    end_date=end_date,
                    adjust_flag=adjust_flag,
                )
                evaluation = self.strategy.evaluate(bars)
            except Exception as exc:
                evaluation = {
                    "selected": False,
                    "reason": f"error:{exc}",
                    "score": 0.0,
                }

            if selected_only and not evaluation["selected"]:
                continue

            results.append(
                {
                    "symbol": stock.symbol,
                    "name": stock.name,
                    **evaluation,
                }
            )
            if progress_output and index % checkpoint_interval == 0:
                self._save_results(results, progress_output)

        result = self._build_result_frame(results)
        if progress_output:
            result.to_csv(progress_output, index=False, encoding="utf-8-sig")
        return result

    @staticmethod
    def _build_result_frame(results: list[dict]) -> pd.DataFrame:
        if not results:
            return pd.DataFrame()
        return (
            pd.DataFrame(results)
            .sort_values(["selected", "score"], ascending=[False, False])
            .reset_index(drop=True)
        )

    def _save_results(self, results: list[dict], output: str | Path) -> None:
        self._build_result_frame(results).to_csv(output, index=False, encoding="utf-8-sig")

    def _resolve_symbols(
        self,
        symbols: Iterable[str] | None,
        date: str,
    ) -> list[StockInfo]:
        if symbols is not None:
            return [StockInfo(symbol=symbol) for symbol in symbols]
        return list(self.data_source.list_symbols(date=date))
