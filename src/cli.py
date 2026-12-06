"""Command-line entry point for the dataset quality analyzer."""

import argparse
from pathlib import Path

from src.analyzer import analyze, write_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Анализ качества CSV-датасета")
    parser.add_argument("--input", type=Path, required=True, help="Путь к входному CSV")
    parser.add_argument(
        "--output", type=Path, required=True, help="Папка для результата"
    )
    args = parser.parse_args()

    result = analyze(args.input)
    out_dir = write_report(result, args.output)

    print(f"[PROJECT] Проанализировано строк: {result.total_rows}")
    print(f"[PROJECT] Score качества: {result.quality_score:.1f} / 100")
    print(f"[PROJECT] Отчёт сохранён в: {out_dir}")


if __name__ == "__main__":
    main()
