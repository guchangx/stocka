"""Command-line entry point for stock-level trend screening.
个股趋势筛选的命令行入口。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from quant_stock.data_sources.baostock_source import BaostockDataSource
from quant_stock.filters import StockFilterConfig, StockUniverseFilter
from quant_stock.screener import TrendScreener
from quant_stock.strategies.trend import TrendConfig, TrendSelectionStrategy


def parse_args() -> argparse.Namespace:
    """Parse command-line options for the trend stock screener.
    解析趋势选股命令行参数。
    """
    parser = argparse.ArgumentParser(description="Trend stock screener")
    parser.add_argument("--start-date", required=True, help="Start date, e.g. 2025-01-01")
    parser.add_argument("--end-date", required=True, help="End date, e.g. 2026-05-24")
    parser.add_argument("--symbols", nargs="*", help="Optional symbols, e.g. sh.600519 sz.000001")
    parser.add_argument("--top", type=int, default=50, help="Number of rows to display")
    parser.add_argument("--output", help="Optional CSV output path")
    parser.add_argument("--show-all", action="store_true", help="Include rejected stocks")
    parser.add_argument("--limit", type=int, help="Optional max number of symbols to scan")
    parser.add_argument(
        "--checkpoint-interval",
        type=int,
        default=100,
        help="Write partial results every N scanned symbols when --output is set",
    )
    parser.add_argument("--short-window", type=int, default=20)
    parser.add_argument("--mid-window", type=int, default=60)
    parser.add_argument("--long-window", type=int, default=120)
    parser.add_argument("--momentum-window", type=int, default=20)
    parser.add_argument("--min-momentum", type=float, default=0.03)
    parser.add_argument("--max-drawdown", type=float, default=0.15)
    parser.add_argument("--min-amount", type=float, default=50_000_000)
    parser.add_argument(
        "--min-listing-days",
        type=int,
        default=180,
        help="Exclude stocks listed fewer than N calendar days",
    )
    parser.add_argument("--include-st", action="store_true", help="Do not exclude ST stocks")
    parser.add_argument("--include-inactive", action="store_true", help="Do not filter by active listing status")
    parser.add_argument("--exclude-star", action="store_true", help="Exclude STAR Market sh.68 stocks")
    parser.add_argument("--exclude-chinext", action="store_true", help="Exclude ChiNext sz.30 stocks")
    parser.add_argument("--exclude-main-board", action="store_true", help="Exclude main-board sh.60/sz.00 stocks")
    parser.add_argument(
        "--no-volume-expansion",
        action="store_true",
        help="Do not require latest volume above moving average",
    )
    return parser.parse_args()


def main() -> None:
    """Run the trend screener CLI workflow.
    运行趋势选股命令行工作流。
    """
    args = parse_args()
    config = TrendConfig(
        short_window=args.short_window,
        mid_window=args.mid_window,
        long_window=args.long_window,
        momentum_window=args.momentum_window,
        min_history_days=max(args.long_window, args.mid_window, args.momentum_window) + 10,
        min_momentum=args.min_momentum,
        max_drawdown_from_high=args.max_drawdown,
        min_amount=args.min_amount,
        require_volume_expansion=not args.no_volume_expansion,
    )

    data_source = BaostockDataSource()
    data_source.connect()
    try:
        universe_filter = None
        if not args.symbols:
            universe_filter = StockUniverseFilter(
                StockFilterConfig(
                    exclude_st=not args.include_st,
                    min_listing_days=args.min_listing_days,
                    require_active_status=not args.include_inactive,
                    include_main_board=not args.exclude_main_board,
                    include_star_market=not args.exclude_star,
                    include_chinext=not args.exclude_chinext,
                )
            )
        screener = TrendScreener(
            data_source=data_source,
            strategy=TrendSelectionStrategy(config),
            universe_filter=universe_filter,
        )
        result = screener.screen(
            start_date=args.start_date,
            end_date=args.end_date,
            symbols=args.symbols,
            selected_only=not args.show_all,
            limit=args.limit,
            progress_output=args.output,
            checkpoint_interval=args.checkpoint_interval,
        )
    finally:
        data_source.close()

    if args.output:
        output = Path(args.output)
        print(f"saved: {output}")

    with pd.option_context("display.max_columns", None, "display.width", 160):
        print(result.head(args.top).to_string(index=False))


if __name__ == "__main__":
    main()
