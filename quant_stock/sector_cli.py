"""Command-line entry point for sector heat ranking.
板块热度排序的命令行入口。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from quant_stock.data_sources.akshare_sector_source import AkShareIndustrySectorDataSource
from quant_stock.sector_screener import SectorHeatScreener
from quant_stock.strategies.sector_heat import SectorHeatConfig, SectorHeatStrategy


def parse_args() -> argparse.Namespace:
    """Parse command-line options for the sector heat screener.
    解析板块热度筛选命令行参数。
    """
    parser = argparse.ArgumentParser(description="Sector heat screener")
    parser.add_argument("--start-date", required=True, help="Start date, e.g. 2026-01-01")
    parser.add_argument("--end-date", required=True, help="End date, e.g. 2026-05-22")
    parser.add_argument("--top", type=int, default=30, help="Number of rows to display")
    parser.add_argument("--output", help="Optional CSV output path")
    parser.add_argument("--limit", type=int, help="Optional max number of sectors to scan")
    parser.add_argument(
        "--provider",
        choices=["em", "ths"],
        default="em",
        help="Sector provider: em=Eastmoney, ths=TongHuaShun",
    )
    parser.add_argument("--short-window", type=int, default=5)
    parser.add_argument("--mid-window", type=int, default=20)
    parser.add_argument("--amount-window", type=int, default=20)
    parser.add_argument("--hot-score", type=float, default=80.0)
    parser.add_argument("--strong-score", type=float, default=60.0)
    parser.add_argument("--checkpoint-interval", type=int, default=20)
    return parser.parse_args()


def main() -> None:
    """Run the sector heat screener CLI workflow.
    运行板块热度筛选命令行工作流。
    """
    args = parse_args()
    strategy = SectorHeatStrategy(
        SectorHeatConfig(
            short_window=args.short_window,
            mid_window=args.mid_window,
            amount_window=args.amount_window,
            min_history_days=max(args.mid_window, args.amount_window) + 10,
            hot_score_threshold=args.hot_score,
            strong_score_threshold=args.strong_score,
        )
    )
    data_source = AkShareIndustrySectorDataSource(provider=args.provider)
    data_source.connect()
    try:
        screener = SectorHeatScreener(data_source=data_source, strategy=strategy)
        result = screener.screen(
            start_date=args.start_date,
            end_date=args.end_date,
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
            diagnostic.to_csv(args.output, index=False, encoding="utf-8-sig")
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
