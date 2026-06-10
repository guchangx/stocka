"""Command-line entry point for sector-level trend screening.
行业趋势筛选的命令行入口。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from quant_stock.data_sources.akshare_sector_source import AkShareIndustrySectorDataSource
from quant_stock.sector_trend_screener import SectorTrendScreener
from quant_stock.strategies.sector_trend import SectorTrendConfig, SectorTrendStrategy
from quant_stock.table_output import save_tsv, tsv_output_path


def parse_args() -> argparse.Namespace:
    """Parse command-line options for the sector trend screener.
    解析行业趋势筛选命令行参数。
    """
    parser = argparse.ArgumentParser(description="Sector trend screener")
    parser.add_argument("--start-date", required=True, help="Start date, e.g. 2025-01-01")
    parser.add_argument("--end-date", required=True, help="End date, e.g. 2026-05-24")
    parser.add_argument("--top", type=int, default=30, help="Number of rows to display")
    parser.add_argument("--output", help="Optional TSV output path")
    parser.add_argument("--show-all", action="store_true", help="Include rejected sectors")
    parser.add_argument("--limit", type=int, help="Optional max number of sectors to scan")
    parser.add_argument(
        "--provider",
        choices=["em", "ths"],
        default="em",
        help="Sector provider: em=Eastmoney, ths=TongHuaShun",
    )
    parser.add_argument(
        "--benchmark-symbol",
        default="sh000001",
        help="Benchmark index symbol for relative momentum, e.g. sh000001",
    )
    parser.add_argument(
        "--checkpoint-interval",
        type=int,
        default=20,
        help="Write partial results every N scanned sectors when --output is set",
    )
    parser.add_argument("--short-window", type=int, default=20)
    parser.add_argument("--mid-window", type=int, default=60)
    parser.add_argument("--long-window", type=int, default=120)
    parser.add_argument("--momentum-window", type=int, default=20)
    parser.add_argument(
        "--min-history-days",
        type=int,
        help="Minimum daily bars required; defaults to the largest configured window",
    )
    parser.add_argument("--min-momentum", type=float, default=0.03)
    parser.add_argument("--max-drawdown", type=float, default=0.15)
    parser.add_argument("--min-amount", type=float, default=0.0)
    parser.add_argument(
        "--require-volume-expansion",
        action="store_true",
        help="Require latest volume above moving average",
    )
    return parser.parse_args()


def main() -> None:
    """Run the sector trend screener CLI workflow.
    运行行业趋势筛选命令行工作流。
    """
    args = parse_args()
    if args.output:
        args.output = str(tsv_output_path(args.output))

    config = SectorTrendConfig(
        short_window=args.short_window,
        mid_window=args.mid_window,
        long_window=args.long_window,
        momentum_window=args.momentum_window,
        min_history_days=args.min_history_days
        or max(args.long_window, args.mid_window, args.momentum_window),
        min_momentum=args.min_momentum,
        max_drawdown_from_high=args.max_drawdown,
        min_amount=args.min_amount,
        require_volume_expansion=args.require_volume_expansion,
    )

    data_source = AkShareIndustrySectorDataSource(provider=args.provider)
    data_source.connect()
    try:
        screener = SectorTrendScreener(
            data_source=data_source,
            strategy=SectorTrendStrategy(config),
        )
        result = screener.screen(
            start_date=args.start_date,
            end_date=args.end_date,
            benchmark_symbol=args.benchmark_symbol,
            selected_only=not args.show_all,
            limit=args.limit,
            output=args.output,
            checkpoint_interval=args.checkpoint_interval,
        )
    except Exception as exc:
        if args.output:
            diagnostic = pd.DataFrame(
                [
                    {
                        "status": "error",
                        "provider": args.provider,
                        "start_date": args.start_date,
                        "end_date": args.end_date,
                        "error": str(exc),
                    }
                ]
            )
            save_tsv(diagnostic, args.output)
            print(f"saved diagnostic: {Path(args.output)}")
        raise
    finally:
        data_source.close()

    if args.output:
        print(f"saved: {Path(args.output)}")

    with pd.option_context("display.max_columns", None, "display.width", 180):
        print(result.head(args.top).to_string(index=False))


if __name__ == "__main__":
    main()
