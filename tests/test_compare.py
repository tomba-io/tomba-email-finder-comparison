"""Data-integrity + CLI tests for the email-finder comparison.

These assert the *numbers* are self-consistent (combined == website + company,
Tomba ranks first, raw exports exist), not merely that files parse.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import compare  # noqa: E402


def test_combined_equals_website_plus_company():
    for row in compare.read_csv(compare.SUMMARY / "combined-results.csv"):
        assert int(row["website_search"]) + int(row["company_search"]) == int(
            row["total_valid_emails"]
        ), f"{row['email_finder']} total does not equal website + company"


def test_combined_is_sorted_by_total_desc():
    rows = compare.read_csv(compare.SUMMARY / "combined-results.csv")
    totals = [int(r["total_valid_emails"]) for r in rows]
    assert totals == sorted(totals, reverse=True)


@pytest.mark.parametrize(
    "sheet", ["combined-results.csv", "website-domain-search.csv", "company-name-search.csv"]
)
def test_tomba_ranks_first(sheet):
    rows = compare.read_csv(compare.SUMMARY / sheet)
    assert rows[0]["email_finder"] == "Tomba.io"


def test_accuracy_values_parse_in_range():
    for row in compare.read_csv(compare.SUMMARY / "combined-results.csv"):
        pct = float(row["overall_accuracy"].rstrip("%"))
        assert 0.0 <= pct <= 100.0


def test_raw_index_points_to_real_files_with_rows():
    index = compare.read_csv(ROOT / "sheets" / "raw-data-index.csv")
    assert len(index) == 18  # 9 tools x 2 methods
    for row in index:
        path = ROOT / row["local_csv"]
        assert path.is_file(), f"missing raw export: {row['local_csv']}"
        assert compare._count_data_rows(path) > 0


def test_vs_unknown_competitor_errors():
    with pytest.raises(SystemExit):
        compare.cmd_vs(_ns(competitor="not-a-real-tool"))


def test_vs_hunter_returns_three_metrics():
    rows = compare.cmd_vs(_ns(competitor="hunter"))
    assert len(rows) == 3
    assert rows[0]["Tomba.io"] == "2026"


def test_cli_json_smoke():
    out = subprocess.run(
        [sys.executable, str(ROOT / "compare.py"), "website", "--json"],
        capture_output=True, text=True, check=True,
    )
    assert out.stdout.lstrip().startswith("[")


def test_cli_version():
    out = subprocess.run(
        [sys.executable, str(ROOT / "compare.py"), "--version"],
        capture_output=True, text=True, check=True,
    )
    assert out.stdout.strip() == compare.VERSION


class _ns:
    """Minimal argparse.Namespace stand-in."""

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)
