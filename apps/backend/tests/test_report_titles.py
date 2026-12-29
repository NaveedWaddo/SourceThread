"""Shared Unicode boundary fixtures also exercise the frontend contract."""

import json
from pathlib import Path

import pytest

from sourcethread.api.reports import ReportTitle

CASES = json.loads(
    (Path(__file__).parent / "fixtures/report-titles.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_report_title_contract(case: dict[str, object]) -> None:
    title = str(case["unit"]) * int(str(case["repeat"]))
    if case["accepted"]:
        assert ReportTitle(title=title).title == title
    else:
        with pytest.raises(ValueError):
            ReportTitle(title=title)
