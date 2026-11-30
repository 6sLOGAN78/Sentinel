"""Verify private output of benchmark reports through the existing reporter."""

from __future__ import annotations

import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2] / "bench"
sys.path.insert(0, str(BENCH))

import report  # type: ignore[import-not-found]  # noqa: E402
import run  # type: ignore[import-not-found]  # noqa: E402

RAW = Path(__file__).resolve().parent / "fixtures/bench_raw_reconciled.json"


def test_default_and_explicit_results_paths(tmp_path: Path) -> None:
    defaults = run._parser().parse_args(["run", "--scenario", "overload", "--run", "example"])
    assert defaults.results_dir is None
    assert run._report_args(RAW, supersede=False) == ["--raw", str(RAW), "--out", str(run.RESULTS)]
    arguments = run._parser().parse_args(
        ["run", "--scenario", "overload", "--run", "example", "--results-dir", str(tmp_path)]
    )
    assert arguments.results_dir == tmp_path
    report_args = run._report_args(RAW, results_dir=arguments.results_dir, supersede=False)
    assert report.main(report_args) == 0
    assert len(list(tmp_path.glob("*.md"))) == 1
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_report_failure_for_collision_and_invalid_destination(tmp_path: Path) -> None:
    args = run._report_args(RAW, results_dir=tmp_path, supersede=False)
    assert report.main(args) == 0
    content = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert report.main(args) != 0
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == content

    invalid = tmp_path / "file"
    invalid.write_text("existing file", encoding="utf-8")
    assert report.main(run._report_args(RAW, results_dir=invalid, supersede=False)) != 0
    assert invalid.read_text(encoding="utf-8") == "existing file"
