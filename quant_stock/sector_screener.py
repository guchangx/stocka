"""Sector heat screener orchestration.
板块热度筛选编排模块。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from quant_stock.data_sources.sector_base import SectorDataSource
from quant_stock.strategies.sector_heat import SectorHeatStrategy


class SectorHeatScreener:
    """Screen hot sectors without fetching every constituent stock.
    在不拉取全部成分股的情况下筛选热点板块。
    """

    def __init__(
        self,
        data_source: SectorDataSource,
        strategy: SectorHeatStrategy | None = None,
    ) -> None:
        self.data_source = data_source
        self.strategy = strategy or SectorHeatStrategy()

    def screen(
        self,
        start_date: str,
        end_date: str,
        limit: int | None = None,
        output: str | Path | None = None,
        checkpoint_interval: int = 20,
    ) -> pd.DataFrame:
        """Evaluate available sectors and return heat-ranked results.
        评估可用板块，并返回按热度排序的结果。
        """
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
                latest_result = self.strategy.evaluate_many(sector_frames)
                latest_result.to_csv(output, index=False, encoding="utf-8-sig")

        result = self.strategy.evaluate_many(sector_frames)
        if output:
            if result.empty:
                result = self._empty_result(
                    status="no_data",
                    message="no sector bars matched the configured history requirements",
                )
            result.to_csv(output, index=False, encoding="utf-8-sig")
        return result if not result.empty else latest_result

    @staticmethod
    def _empty_result(status: str, message: str) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "status": status,
                    "message": message,
                    "sector_code": "",
                    "sector_name": "",
                    "heat_score": "",
                    "heat_level": "",
                    "is_hot": "",
                }
            ]
        )
