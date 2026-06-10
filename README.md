# Quant Stock Trend Screener

Python trend-following stock screener with a pluggable data-source layer.

The default data provider is `baostock`. Other providers can be added by
implementing `quant_stock.data_sources.base.DataSource`.

## Install

```powershell
pip install -r requirements.txt
```

## Run

Screen all currently listed A-share stocks:

```powershell
python -m quant_stock.cli --start-date 2025-01-01 --end-date 2026-05-24 --top 30
```

Screen selected symbols:

```powershell
python -m quant_stock.cli --symbols sh.600519 sz.000001 --start-date 2025-01-01 --end-date 2026-05-24
```

Save result:

```powershell
python -m quant_stock.cli --start-date 2025-01-01 --end-date 2026-05-24 --output results.csv
```

Run with pre-filters and periodic checkpoints:

```powershell
python -m quant_stock.cli --start-date 2025-01-01 --end-date 2026-05-22 --output results.csv --min-listing-days 180 --checkpoint-interval 50
```

Screen industry sectors by the same trend logic before stock-level scans:

```powershell
python -m quant_stock.sector_trend_cli --start-date 2025-01-01 --end-date 2026-05-24 --output results\sector_trend_2026-05-24.csv --top 30
```

Screen hot industry sectors by heat score:

```powershell
python -m quant_stock.sector_cli --start-date 2026-01-01 --end-date 2026-05-22 --output results\sector_heat_2026-05-22.csv --top 30
```

If the Eastmoney endpoint is unstable, switch to TongHuaShun:

```powershell
python -m quant_stock.sector_cli --provider ths --start-date 2026-01-01 --end-date 2026-05-22 --output results\sector_heat_2026-05-22_ths.csv --top 30
```

Default pre-filters:

- Exclude ST and delisting-risk names.
- Exclude stocks listed fewer than 180 calendar days.
- Require active listing status when baostock provides it.
- Keep Shanghai/Shenzhen main board, STAR Market, and ChiNext.
- Northbound Beijing Exchange-style symbols are not included by default.

Useful switches:

```powershell
--include-st
--min-listing-days 365
--exclude-star
--exclude-chinext
--exclude-main-board
```

## Trend Strategy

The bundled `TrendSelectionStrategy` selects stocks using:

- Close price above short, middle, and long moving averages.
- Moving-average bullish alignment: `MA_short > MA_mid > MA_long`.
- Positive recent return over the configured momentum window.
- Optional volume expansion filter.
- Optional drawdown limit from recent high.
- Optional minimum traded amount filter.

The final score ranks stronger trend candidates higher.

## Sector Trend Strategy

Use `quant_stock.sector_trend_cli` to run the same trend-following rule on
industry-sector indexes first. This is much faster than scanning every stock and
can be used to decide which industries deserve a follow-up stock-level scan.

## Sector Heat Strategy

The bundled `SectorHeatStrategy` ranks sectors before stock-level screening.
It uses AkShare Eastmoney industry-sector daily bars and scores each sector by:

- 20-day sector return.
- 5-day sector return.
- Short-vs-mid moving-average trend strength.
- Latest amount versus 20-day average amount.
- Drawdown from recent high.

Default labels:

- `hot`: score >= 80
- `strong`: score >= 60
- `neutral`: score >= 40
- `weak`: score < 40

## Add Another Data Source

Create a class that implements:

```python
from quant_stock.data_sources.base import DataSource

class MyDataSource(DataSource):
    def connect(self): ...
    def close(self): ...
    def list_symbols(self, date=None): ...
    def query_daily_bars(self, symbol, start_date, end_date, adjust_flag="2"): ...
```

Then pass it into `TrendScreener(data_source=MyDataSource())`.
