"""Synthetic evidence-review demo; no Spark execution or LLM calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import duckdb
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from ai_investigation import load_signals, input_fingerprint, InvestigationReport, validate_report

MONTH = "2025-05-01"
CASES = {
    "DEMO-001": [
        ("FREQUENCY_SPIKE", 12, 4, 3, None, "Current-month count versus average of preceding 3 calendar months", 12, 0),
        ("VOLUME_SPIKE", 180000, 50000, 3.6, "CHF", "Positive amounts; same-currency comparison to prior 3 months", 12, 0),
        ("NEW_DESTINATION_COUNTRY", 1, None, None, None, "New destinations: TURKEY", 2, 0),
        ("REPEATED_SCREENING_ALERTS", 4, None, None, None, "Multiple distinct screening alerts in the same calendar month", 0, 4),
    ],
    "DEMO-002": [
        ("VOLUME_SPIKE", 90000, 30000, 3, "EUR", "Positive amounts; same-currency comparison to prior 3 months", 6, 0),
    ],
    "DEMO-003": [
        ("REPEATED_SCREENING_ALERTS", 3, None, None, None, "Multiple distinct screening alerts in the same calendar month", 0, 3),
    ],
}
QUESTIONS = {
    "FREQUENCY_SPIKE": "What explains the increase in transaction frequency?",
    "VOLUME_SPIKE": "Does the increase align with documented business activity?",
    "NEW_DESTINATION_COUNTRY": "What is the documented purpose of the new destination relationship?",
    "REPEATED_SCREENING_ALERTS": "What were the underlying screening alert outcomes?",
}


def demo_signals(customer_id):
    if customer_id not in CASES:
        raise ValueError("Select a predefined synthetic case")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "demo_signals.parquet"
        with duckdb.connect() as con:
            con.execute("""CREATE TABLE signals (
                CustomerID VARCHAR, Month DATE, Indicator VARCHAR,
                ObservedValue DOUBLE, BaselineValue DOUBLE, Ratio DOUBLE,
                Currency VARCHAR, Evidence VARCHAR, TransactionCount BIGINT, AlertCount BIGINT
            )""")
            con.executemany("INSERT INTO signals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(cid, MONTH, *row) for cid, rows in CASES.items() for row in rows])
            con.execute("COPY signals TO '" + str(path).replace("'", "''") + "' (FORMAT PARQUET)")
        return load_signals(path, customer_id, MONTH)


def run_demo(customer_id):
    signals = demo_signals(customer_id)
    report = InvestigationReport(
        customer_id=customer_id, month=MONTH,
        summary=f"{len(signals)} illustrative indicator rows selected for human review.",
        findings=[{"observation": s["Evidence"] + f". Observed value: {s['ObservedValue']:g}" +
                   (f" {s['Currency']}" if s["Currency"] else "") +
                   (f"; baseline: {s['BaselineValue']:g}" if s["BaselineValue"] is not None else ""),
                   "evidence_ids": [s["evidence_id"]]} for s in signals],
        review_questions=[QUESTIONS[s["Indicator"]] for s in signals],
        limitations=["Hand-authored synthetic signal fixtures, not outputs from a new PySpark run.",
                     "No transaction-level records, alert decisions or KYC profile supplied.",
                     "Structural checks do not validate narrative truth or wrongdoing."],
        human_review_required=True,
    )
    validate_report(report, signals)
    return signals, report, input_fingerprint(signals)


def main():
    st.set_page_config(page_title="Transaction Risk Pattern Flagger", layout="wide")
    st.title("Transaction Risk Pattern Flagger")
    st.caption("Financial Crime Compliance | Synthetic portfolio demonstration")
    st.info("Offline evidence review. Illustrative precomputed signal fixtures; no live PySpark, Databricks or LLM execution.")
    case = st.selectbox("Select a synthetic customer-month", list(CASES), format_func=lambda c: f"{c} | May 2025")
    if st.button("Run investigation", type="primary"):
        st.session_state["review_case"] = case
    if st.session_state.get("review_case") != case:
        return
    signals, report, fingerprint = run_demo(case)
    st.metric("Indicator rows selected", len(signals))
    st.subheader("Evidence retrieved through DuckDB")
    st.dataframe(signals, hide_index=True)
    st.caption("TransactionCount and AlertCount are indicator-specific and must not be summed across rows.")
    st.subheader("Deterministic investigation draft")
    st.write(report.summary)
    for finding in report.findings:
        st.write(f"[{', '.join(finding.evidence_ids)}] {finding.observation}")
    st.subheader("Questions for the analyst")
    for question in report.review_questions:
        st.write("• " + question)
    st.warning("Human review required. No finding of wrongdoing or sanctions breach is made.")
    with st.expander("Limitations and structured report"):
        st.json(report.model_dump())
        st.write("Evidence SHA-256:", fingerprint)
        st.caption("A fingerprint is not immutable audit storage.")


if __name__ == "__main__":
    main()
