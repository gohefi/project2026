"""Dataset quality analyzer.

Reads a CSV dataset, validates its schema, computes data-quality metrics
and emits a JSON summary plus a Markdown report. Pure standard library,
fully deterministic -- no network, no external services.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_COLUMNS = ("id", "category", "value")


@dataclass
class Issue:
    code: str
    message: str
    severity: str  # "error" or "warning"


@dataclass
class AnalysisResult:
    source: str
    total_rows: int
    columns: list[str]
    column_fill: dict[str, float]
    categories: dict[str, int]
    duplicate_ids: list[str]
    empty_required_rows: int
    issues: list[Issue] = field(default_factory=list)
    quality_score: float = 0.0

    def to_summary(self) -> dict:
        return {
            "source": self.source,
            "total_rows": self.total_rows,
            "columns": self.columns,
            "column_fill_percent": {
                k: round(v, 1) for k, v in self.column_fill.items()
            },
            "categories": self.categories,
            "duplicate_ids": self.duplicate_ids,
            "empty_required_rows": self.empty_required_rows,
            "issue_count": len(self.issues),
            "quality_score": round(self.quality_score, 1),
        }


def _read_records(source: Path) -> tuple[list[str], list[dict]]:
    with source.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("Файл не содержит заголовок CSV")
        columns = list(reader.fieldnames)
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise ValueError(f"Отсутствуют обязательные столбцы: {', '.join(missing)}")
        records = list(reader)
    return columns, records


def analyze(source: Path) -> AnalysisResult:
    """Validate the CSV schema and compute data-quality metrics."""
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(f"Входной файл не найден: {source}")

    columns, records = _read_records(source)
    if not records:
        raise ValueError("Входной CSV не содержит ни одной строки данных")

    total = len(records)
    column_fill: dict[str, float] = {}
    for col in columns:
        filled = sum(1 for row in records if (row.get(col) or "").strip() != "")
        column_fill[col] = (filled / total) * 100.0

    categories = dict(sorted(Counter(row["category"] for row in records).items()))

    seen: set[str] = set()
    duplicates: list[str] = []
    for row in records:
        rid = (row.get("id") or "").strip()
        if rid and rid in seen and rid not in duplicates:
            duplicates.append(rid)
        if rid:
            seen.add(rid)

    empty_required = 0
    for row in records:
        if any((row.get(col) or "").strip() == "" for col in REQUIRED_COLUMNS):
            empty_required += 1

    issues: list[Issue] = []
    if duplicates:
        issues.append(
            Issue(
                "DUPLICATE_ID",
                f"Найдены повторяющиеся id: {', '.join(duplicates)}",
                "error",
            )
        )
    if empty_required:
        issues.append(
            Issue(
                "EMPTY_REQUIRED",
                f"Пустые обязательные поля в {empty_required} строках",
                "error",
            )
        )
    low_fill = [c for c, v in column_fill.items() if v < 100.0]
    if low_fill:
        issues.append(
            Issue(
                "PARTIAL_FILL",
                f"Неполное заполнение столбцов: {', '.join(low_fill)}",
                "warning",
            )
        )

    score = 100.0
    score -= 10.0 * len(duplicates)
    score -= 5.0 * empty_required
    score -= 3.0 * (1 if low_fill else 0)
    score = max(0.0, min(100.0, score))

    return AnalysisResult(
        source=source.name,
        total_rows=total,
        columns=columns,
        column_fill=column_fill,
        categories=categories,
        duplicate_ids=duplicates,
        empty_required_rows=empty_required,
        issues=issues,
        quality_score=score,
    )


def write_report(result: AnalysisResult, output: Path) -> Path:
    """Write summary.json and report.md into *output*; return the directory."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)

    summary_path = output / "summary.json"
    summary_path.write_text(
        json.dumps(result.to_summary(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Отчёт о качестве данных",
        "",
        f"- **Источник:** `{result.source}`",
        f"- **Всего строк:** {result.total_rows}",
        f"- **Итоговый score качества:** {result.quality_score:.1f} / 100",
        "",
        "## Заполненность столбцов",
        "",
        "| Столбец | Заполнено, % |",
        "|---|---|",
    ]
    for col in result.columns:
        lines.append(f"| {col} | {result.column_fill[col]:.1f} |")

    lines += ["", "## Распределение по категориям", ""]
    if result.categories:
        lines += ["| Категория | Число |", "|---|---|"]
        for cat, cnt in result.categories.items():
            label = cat if cat else "(пусто)"
            lines.append(f"| {label} | {cnt} |")

    lines += ["", "## Замечания по качеству", ""]
    if result.issues:
        lines += ["| Код | Уровень | Сообщение |", "|---|---|---|"]
        for issue in result.issues:
            lines.append(f"| {issue.code} | {issue.severity} | {issue.message} |")
    else:
        lines.append("Проблем не обнаружено.")

    lines.append("")
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return output
