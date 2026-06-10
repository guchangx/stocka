"""Sector trend strategy that reuses the stock trend-selection logic.
复用个股趋势筛选逻辑的行业趋势策略。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SectorTrendConfig:
    """Configuration for sector trend-selection thresholds and rolling windows.
    行业趋势筛选阈值和滚动窗口配置。
    """

    short_window: int = 20
    mid_window: int = 60
    long_window: int = 120
    momentum_window: int = 20
    volume_window: int = 20
    min_history_days: int = 120
    min_momentum: float = 0.03
    max_drawdown_from_high: float = 0.15
    min_amount: float = 0.0
    require_volume_expansion: bool = False


class SectorTrendStrategy:
    """Select sectors using trend structure and benchmark-relative momentum.
    使用趋势结构和相对大盘动量筛选行业。
    """

    def __init__(self, config: SectorTrendConfig | None = None) -> None:
        self.config = config or SectorTrendConfig()

    def evaluate_many(
        self,
        sector_frames: list[dict],
        benchmark_bars: pd.DataFrame,
        selected_only: bool = True,
    ) -> pd.DataFrame:
        """Evaluate multiple sectors and return trend-ranked results.
        批量评估多个行业板块，并返回按趋势强度排序的结果。
        """
        rows: list[dict] = []
        for item in sector_frames:
            evaluation = self.evaluate(item["bars"], benchmark_bars)
            diagnostic_score = evaluation.pop("score")
            selection_score = diagnostic_score if evaluation["selected"] else 0.0
            if selected_only and not evaluation["selected"]:
                continue
            rows.append(
                {
                    "sector_code": item["code"],
                    "sector_name": item["name"],
                    "selection_score": selection_score,
                    "diagnostic_score": diagnostic_score,
                    **evaluation,
                }
            )

        if not rows:
            return pd.DataFrame()

        return (
            pd.DataFrame(rows)
            .sort_values(
                ["selection_score", "diagnostic_score"],
                ascending=[False, False],
            )
            .reset_index(drop=True)
        )

    def evaluate(self, bars: pd.DataFrame, benchmark_bars: pd.DataFrame) -> dict:
        """Evaluate one sector using relative momentum versus the benchmark.
        使用相对基准动量评估单个行业板块。
        """
        if bars.empty or len(bars) < self.config.min_history_days:
            return self._reject("not_enough_history")
        if benchmark_bars.empty or len(benchmark_bars) < self.config.momentum_window + 1:
            return self._reject("not_enough_benchmark_history")

        data = self._prepare_features(bars, benchmark_bars)
        if data.empty:
            return self._reject("not_enough_valid_history")

        last = data.iloc[-1]
        checks = {
            "above_ma": bool(
                last["close"] > last["ma_short"] > last["ma_mid"] > last["ma_long"]
            ),
            "positive_momentum": bool(
                last["relative_momentum"] >= self.config.min_momentum
            ),
            "drawdown_ok": bool(
                last["drawdown_from_high"] <= self.config.max_drawdown_from_high
            ),
            "amount_ok": bool(last["amount_ma"] >= self.config.min_amount),
            "volume_ok": bool(
                not self.config.require_volume_expansion
                or last["volume_ratio"] >= 1.0
            ),
        }
        selected = all(checks.values())

        return {
            "selected": selected,
            "reason": "matched" if selected else self._failed_reason(checks),
            "score": self._score(last),
            "above_ma_ok": checks["above_ma"],
            "momentum_ok": checks["positive_momentum"],
            "drawdown_ok": checks["drawdown_ok"],
            "amount_ok": checks["amount_ok"],
            "volume_ok": checks["volume_ok"],
            "close": float(last["close"]),
            "momentum": float(last["relative_momentum"]),
            "sector_momentum": float(last["sector_momentum"]),
            "benchmark_momentum": float(last["benchmark_momentum"]),
            "drawdown_from_high": float(last["drawdown_from_high"]),
            "ma_short": float(last["ma_short"]),
            "ma_mid": float(last["ma_mid"]),
            "ma_long": float(last["ma_long"]),
            "volume_ratio": float(last["volume_ratio"]),
            "amount_ma": float(last["amount_ma"]),
        }

    def _prepare_features(
        self,
        bars: pd.DataFrame,
        benchmark_bars: pd.DataFrame,
    ) -> pd.DataFrame:
        """Build sector trend features and benchmark-relative momentum.
        构建行业趋势特征和相对大盘动量。
        """
        cfg = self.config
        data = bars.sort_values("date").copy()
        data["ma_short"] = data["close"].rolling(cfg.short_window).mean()
        data["ma_mid"] = data["close"].rolling(cfg.mid_window).mean()
        data["ma_long"] = data["close"].rolling(cfg.long_window).mean()
        data["sector_momentum"] = (
            data["close"] / data["close"].shift(cfg.momentum_window) - 1
        )
        data["recent_high"] = data["high"].rolling(cfg.mid_window).max()
        data["drawdown_from_high"] = 1 - data["close"] / data["recent_high"]
        data["volume_ma"] = data["volume"].rolling(cfg.volume_window).mean()
        data["volume_ratio"] = data["volume"] / data["volume_ma"]
        data["amount_ma"] = data["amount"].rolling(cfg.volume_window).mean()

        benchmark = benchmark_bars.sort_values("date")[["date", "close"]].copy()
        benchmark["benchmark_momentum"] = (
            benchmark["close"] / benchmark["close"].shift(cfg.momentum_window) - 1
        )
        benchmark = benchmark[["date", "benchmark_momentum"]]

        data = data.merge(benchmark, on="date", how="left")
        data["relative_momentum"] = (
            data["sector_momentum"] - data["benchmark_momentum"]
        )
        return data.replace([np.inf, -np.inf], np.nan).dropna()

    @staticmethod
    def _score(row: pd.Series) -> float:
        ma_spread = row["ma_short"] / row["ma_long"] - 1
        drawdown_bonus = max(0.0, 0.2 - row["drawdown_from_high"])
        liquidity_bonus = min(row["amount_ma"] / 500_000_000, 1.0) * 0.1
        volume_bonus = min(max(row["volume_ratio"] - 1, 0.0), 1.0) * 0.1
        return round(
            row["relative_momentum"] * 0.5
            + ma_spread * 0.25
            + drawdown_bonus * 0.15
            + liquidity_bonus
            + volume_bonus,
            6,
        )

    @staticmethod
    def _failed_reason(checks: dict[str, bool]) -> str:
        return ",".join(name for name, passed in checks.items() if not passed)

    @staticmethod
    def _reject(reason: str) -> dict:
        return {"selected": False, "reason": reason, "score": 0.0}
