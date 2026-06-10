"""Sector heat ranking strategy based on return, trend, and liquidity.
基于收益、趋势和流动性的板块热度排序策略。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SectorHeatConfig:
    """Configuration for sector heat scoring thresholds and rolling windows.
    板块热度评分阈值和滚动窗口配置。
    """

    short_window: int = 5
    mid_window: int = 20
    amount_window: int = 20
    min_history_days: int = 30
    hot_score_threshold: float = 80.0
    strong_score_threshold: float = 60.0
    max_drawdown_from_high: float = 0.12


class SectorHeatStrategy:
    """Rank sectors by recent return, relative strength, and volume expansion.
    按近期收益、相对强度和成交额放大情况对板块排序。
    """

    def __init__(self, config: SectorHeatConfig | None = None) -> None:
        self.config = config or SectorHeatConfig()

    def evaluate_many(self, sector_frames: list[dict]) -> pd.DataFrame:
        """Evaluate multiple sectors and return a heat-ranked DataFrame.
        批量评估多个板块，并返回按热度排序的数据表。
        """
        rows = [self._features(item["name"], item["code"], item["bars"]) for item in sector_frames]
        rows = [row for row in rows if row is not None]
        if not rows:
            return pd.DataFrame()

        frame = pd.DataFrame(rows)
        frame["return_20d_rank"] = self._percent_rank(frame["return_20d"])
        frame["return_5d_rank"] = self._percent_rank(frame["return_5d"])
        frame["amount_ratio_rank"] = self._percent_rank(frame["amount_ratio"])
        frame["trend_rank"] = self._percent_rank(frame["trend_strength"])
        frame["drawdown_rank"] = 100 - self._percent_rank(frame["drawdown_from_high"])
        frame["heat_score"] = (
            frame["return_20d_rank"] * 0.4
            + frame["trend_rank"] * 0.2
            + frame["amount_ratio_rank"] * 0.2
            + frame["return_5d_rank"] * 0.1
            + frame["drawdown_rank"] * 0.1
        ).round(4)
        frame["heat_level"] = frame["heat_score"].map(self._heat_level)
        frame["is_hot"] = frame["heat_score"] >= self.config.hot_score_threshold
        return frame.sort_values("heat_score", ascending=False).reset_index(drop=True)

    def _features(self, name: str, code: str, bars: pd.DataFrame) -> dict | None:
        """Build heat-ranking features for one sector.
        构建单个板块的热度排序特征。
        """
        cfg = self.config
        if bars.empty or len(bars) < cfg.min_history_days:
            return None

        data = bars.sort_values("date").copy()
        data["amount_ma"] = data["amount"].rolling(cfg.amount_window).mean()
        data["ma_short"] = data["close"].rolling(cfg.short_window).mean()
        data["ma_mid"] = data["close"].rolling(cfg.mid_window).mean()
        data["recent_high"] = data["high"].rolling(cfg.mid_window).max()
        data = data.replace([np.inf, -np.inf], np.nan).dropna()
        if data.empty:
            return None

        last = data.iloc[-1]
        return {
            "sector_code": code,
            "sector_name": name,
            "close": float(last["close"]),
            "return_5d": self._window_return(data, cfg.short_window),
            "return_20d": self._window_return(data, cfg.mid_window),
            "amount_ratio": float(last["amount"] / last["amount_ma"]) if last["amount_ma"] else 0.0,
            "trend_strength": float(last["ma_short"] / last["ma_mid"] - 1),
            "drawdown_from_high": float(1 - last["close"] / last["recent_high"]),
            "last_pct_chg": float(last["pct_chg"]) if "pct_chg" in data.columns else 0.0,
        }

    @staticmethod
    def _window_return(data: pd.DataFrame, window: int) -> float:
        if len(data) <= window:
            return 0.0
        return float(data["close"].iloc[-1] / data["close"].iloc[-window - 1] - 1)

    @staticmethod
    def _percent_rank(series: pd.Series) -> pd.Series:
        if len(series) == 1:
            return pd.Series([100.0], index=series.index)
        return (series.rank(pct=True, method="average") * 100).round(4)

    def _heat_level(self, score: float) -> str:
        if score >= self.config.hot_score_threshold:
            return "hot"
        if score >= self.config.strong_score_threshold:
            return "strong"
        if score >= 40:
            return "neutral"
        return "weak"
