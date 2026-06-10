"""Table output helpers for readable TSV files.
可读 TSV 表格输出辅助函数。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def tsv_output_path(output: str | Path) -> Path:
    """Return a normalized TSV output path.
    返回标准化后的 TSV 输出路径。
    """
    output_path = Path(output)
    if output_path.suffix.lower() == ".tsv":
        return output_path
    return output_path.with_suffix(".tsv")


def save_tsv(frame: pd.DataFrame, output: str | Path) -> Path:
    """Save a DataFrame as a tab-separated UTF-8 table.
    将 DataFrame 保存为 UTF-8 制表符分隔表格。
    """
    output_path = tsv_output_path(output)
    frame.to_csv(output_path, index=False, sep="\t", encoding="utf-8-sig")
    return output_path
