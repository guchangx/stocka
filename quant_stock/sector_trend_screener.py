"""Sector trend screener orchestration.
行业趋势筛选编排模块。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from quant_stock.data_sources.sector_base import SectorDataSource
from quant_stock.strategies.sector_trend import SectorTrendStrategy
from quant_stock.table_output import save_tsv


class SectorTrendScreener:
    """Screen industry sectors before running expensive stock-level scans.
    在执行耗时的个股级扫描前，先筛选行业板块。
    """

    def __init__(
        self,
        data_source: SectorDataSource,
        strategy: SectorTrendStrategy | None = None,
    ) -> None:
        self.data_source = data_source
        self.strategy = strategy or SectorTrendStrategy()

    def screen(
        self,
        start_date: str,
        end_date: str,
        benchmark_symbol: str = "sh000001",
        selected_only: bool = True,
        limit: int | None = None,
        output: str | Path | None = None,
        checkpoint_interval: int = 20,
    ) -> pd.DataFrame:
        """Evaluate sector indexes and return trend-selected sectors.
        评估行业指数，并返回趋势筛选后的行业板块。
        """
        benchmark_bars = self.data_source.query_index_daily_bars(
            benchmark_symbol,
            start_date=start_date,
            end_date=end_date,
        )
        sectors = list(self.data_source.list_sectors())
        if limit is not None:
            sectors = sectors[:limit]

        sector_frames: list[dict] = []
        latest_result = pd.DataFrame()
        for index, sector in enumerate(sectors, start=1):
            try:
                bars = self.data_source.query_sector_daily_bars(
                    sector,
                    start_date=start_date,
                    end_date=end_date,
                )
            except Exception:
                continue

            sector_frames.append(
                {
                    "code": sector.code,
                    "name": sector.name,
                    "bars": bars,
                }
            )
            if output and index % checkpoint_interval == 0:
                latest_result = self.strategy.evaluate_many(
                    sector_frames,
                    benchmark_bars=benchmark_bars,
                    selected_only=selected_only,
                )
                save_tsv(latest_result, output)

        result = self.strategy.evaluate_many(
            sector_frames,
            benchmark_bars=benchmark_bars,
            selected_only=selected_only,
        )
        if output:
            if result.empty:
                result = self._empty_result(
                    status="no_match",
                    message="no sectors matched the configured trend requirements",
                )
            save_tsv(result, output)
        return result if not result.empty else latest_result

    @staticmethod
    def _empty_result(status: str, message: str) -> pd.DataFrame:
        """Build a diagnostic result when no sectors can be returned.
        在没有可返回行业时构建诊断结果。
        """
        return pd.DataFrame(
            [
                {
                    "status": status,
                    "message": message,
                    "sector_code": "",
                    "sector_name": "",
                    "selected": "",
                    "reason": "",
                    "selection_score": "",
                    "diagnostic_score": "",
                }
            ]
        )
