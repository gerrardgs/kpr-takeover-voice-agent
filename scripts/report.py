"""Rebuild outputs/leads.csv and outputs/report.md from the database."""
import _bootstrap  # noqa: F401
from kpr_caller.config import ROOT
from kpr_caller.report import write_reports
from kpr_caller.storage import Store

if __name__ == "__main__":
    paths = write_reports(Store(ROOT / "outputs" / "calls.db").all_results(), ROOT / "outputs")
    print("wrote", *paths)
