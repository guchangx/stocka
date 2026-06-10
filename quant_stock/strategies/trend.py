"""Reusable trend-following strategy for OHLCV time series.
可复用的 OHLCV 时间序列趋势跟随策略。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TrendConfig:
    """Configuration for trend-selection thresholds and rolling windows.
    趋势筛选阈值和滚动窗口配置。
    """

    short_window: int = 20
    mid_window: int = 60
    long_window: int = 120
    momentum_window: int = 20
    volume_window: int = 20
    min_history_days: int = 130
    min_momentum: float = 0.03
    max_drawdown_from_high: float = 0.15
    min_amount: float = 50_000_000
    require_volume_expansion: bool = True


class TrendSelectionStrategy:
    """Trend-following stock selector.
    趋势跟随股票选择器。
    """

    def __init__(self, config: TrendConfig | None = None) -> None:
        self.config = config or TrendConfig()

    def evaluate(self, bars: pd.DataFrame) -> dict:
        """Evaluate one stock's daily bars and return a selection decision.
        评估单只股票的日线行情，并返回筛选决策。
        """
        if bars.empty or len(bars) < self.config.min_history_days:
            return self._reject("not_enough_history")

        data = self._prepare_features(bars)
        if data.empty:
            return self._reject("not_enough_valid_history")

        last = data.iloc[-1]

        checks = {
            "above_ma": bool(
                last["close"] > last["ma_short"] > last["ma_mid"] > last["ma_long"]
            ),
            "positive_momentum": bool(last["momentum"] >= self.config.min_momentum),
            "drawdown_ok": bool(last["drawdown_from_high"] <= self.config.max_drawdown_from_high),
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
            "momentum": float(last["momentum"]),
            "drawdown_from_high": float(last["drawdown_from_high"]),
            "ma_short": float(last["ma_short"]),
            "ma_mid": float(last["ma_mid"]),
            "ma_long": float(last["ma_long"]),
            "volume_ratio": float(last["volume_ratio"]),
            "amount_ma": float(last["amount_ma"]),
        }

    def _prepare_features(self, bars: pd.DataFrame) -> pd.DataFrame:
        """Build rolling trend, momentum, liquidity, and drawdown features.
        构建滚动趋势、动量、流动性和回撤特征。
        """
        cfg = self.config
        data = bars.sort_values("date").copy()
        data["ma_short"] = data["close"].rolling(cfg.short_window).mean()
        data["ma_mid"] = data["close"].rolling(cfg.mid_window).mean()
        data["ma_long"] = data["close"].rolling(cfg.long_window).mean()
        data["momentum"] = data["close"] / data["close"].shift(cfg.momentum_window) - 1
        data["recent_high"] = data["high"].rolling(cfg.mid_window).max()
        data["drawdown_from_high"] = 1 - data["close"] / data["recent_high"]
        data["volume_ma"] = data["volume"].rolling(cfg.volume_window).mean()
        data["volume_ratio"] = data["volume"] / data["volume_ma"]
        data["amount_ma"] = data["amount"].rolling(cfg.volume_window).mean()
        data = data.replace([np.inf, -np.inf], np.nan).dropna()
        return data

    @staticmethod
    def _score(row: pd.Series) -> float:
        ma_spread = row["ma_short"] / row["ma_long"] - 1
        drawdown_bonus = max(0.0, 0.2 - row["drawdown_from_high"])
        liquidity_bonus = min(row["amount_ma"] / 500_000_000, 1.0) * 0.1
        volume_bonus = min(max(row["volume_ratio"] - 1, 0.0), 1.0) * 0.1
        return round(
            row["momentum"] * 0.5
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
