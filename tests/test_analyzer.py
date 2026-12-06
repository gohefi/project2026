"""Functional tests for the dataset quality analyzer (real behaviour)."""

from pathlib import Path

import pytest

from src.analyzer import AnalysisResult, analyze

SAMPLE = (
    "id,category,value\n"
    "r1,NLP,0.9\n"
    "r2,MCP,0.7\n"
    "r3,Agents,0.5\n"
    "r1,NLP,0.8\n"
    "r4,,0.3\n"
    "r5,ML,\n"
)


def _write(tmp_path: Path, text: str) -> Path:
    src = tmp_path / "data.csv"
    src.write_text(text, encoding="utf-8")
    return src


def test_analyze_counts_and_categories(tmp_path: Path) -> None:
    result = analyze(_write(tmp_path, SAMPLE))
    assert isinstance(result, AnalysisResult)
    assert result.total_rows == 6
    assert result.categories["NLP"] == 2
    assert result.categories["MCP"] == 1
    assert result.categories["ML"] == 1


def test_analyze_detects_duplicates_and_empty(tmp_path: Path) -> None:
    result = analyze(_write(tmp_path, SAMPLE))
    assert "r1" in result.duplicate_ids
    codes = {issue.code for issue in result.issues}
    assert "DUPLICATE_ID" in codes
    assert "EMPTY_REQUIRED" in codes


def test_analyze_empty_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        analyze(_write(tmp_path, "id,category,value\n"))


def test_analyze_missing_column_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        analyze(_write(tmp_path, "category,value\nNLP,0.9\n"))


def test_quality_score_in_range(tmp_path: Path) -> None:
    result = analyze(_write(tmp_path, SAMPLE))
    assert 0.0 <= result.quality_score <= 100.0
