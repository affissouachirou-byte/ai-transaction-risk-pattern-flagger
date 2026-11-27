from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from streamlit_app import run_demo, CASES
import pytest


@pytest.mark.parametrize("customer_id,count", [("DEMO-001",4),("DEMO-002",1),("DEMO-003",1)])
def test_demo(customer_id,count):
    signals, report, fingerprint = run_demo(customer_id)
    assert len(signals) == count
    assert report.customer_id == customer_id
    assert report.human_review_required is True
    assert {i for f in report.findings for i in f.evidence_ids} == {s["evidence_id"] for s in signals}
    assert len(fingerprint) == 64


def test_unknown_case():
    with pytest.raises(ValueError):
        run_demo("UNKNOWN")
