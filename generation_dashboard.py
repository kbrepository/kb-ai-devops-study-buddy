import json
from statistics import mean

import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="RAG Evaluation Dashboard",
    layout="wide",
)

st.title("RAG Evaluation Dashboard")

uploaded = st.file_uploader(
    "Upload a generation evaluation report",
    type=["json"],
)

if uploaded is None:
    st.info("Upload generation-comparison-judged.json")
    st.stop()

try:
    report = json.load(uploaded)
    results = report["results"]
except (ValueError, KeyError, TypeError):
    st.error("Invalid evaluation report.")
    st.stop()


def average(values):
    valid = [v for v in values if v is not None]
    return mean(valid) if valid else None


completed = [
    row for row in results
    if row.get("judge_status") == "completed"
]

col1, col2, col3, col4 = st.columns(4)

col1.metric("Questions", report["question_count"])
col2.metric("Evaluation cases", len(results))
col3.metric("Completed judgments", len(completed))
col4.metric(
    "Judge completion",
    f"{len(completed) / len(results):.1%}"
    if results else "N/A",
)

st.caption(
    f"Generator: {report['generation_model']} | "
    f"Judge: {report.get('judge_model', 'Not evaluated')}"
)

st.warning(
    "LLM judge scores are experimental. "
    "Completed judgments may still contain errors. "
    "Failed evaluations are excluded from score averages."
)

summary = []

for method in ("faiss", "bm25", "hybrid"):
    rows = [
        row for row in results
        if row["retriever"] == method
    ]

    if not rows:
        continue

    generated = [
        row for row in rows
        if row["status"] == "generated"
    ]

    judged = [
        row for row in generated
        if row.get("judge_status") == "completed"
    ]

    evidence = average([
        row["evaluation"]["evidence"]["evidence_coverage"]
        for row in rows
    ])

    concepts = average([
        row["evaluation"]["concepts"]["concept_coverage"]
        for row in rows
        if row["evaluation"]["concepts"] is not None
    ])

    summary.append({
        "Retriever": method.upper(),
        "Cases": len(rows),
        "Generated": len(generated),
        "Judged": len(judged),
        "Evidence coverage (%)":
            evidence * 100 if evidence is not None else None,
        "Concept coverage (%)":
            concepts * 100 if concepts is not None else None,
        "Retrieval (s)": average([
            row["retrieval_seconds"] for row in rows
        ]),
        "Generation (s)": average([
            row["generation_seconds"] for row in generated
        ]),
        "End-to-end (s)": average([
            row["end_to_end_seconds"] for row in generated
        ]),
    })

df = pd.DataFrame(summary).set_index("Retriever")

st.subheader("Retrieval and Generation Comparison")
st.dataframe(df.round(4))

left, right = st.columns(2)

with left:
    st.subheader("Evidence and Concept Coverage")
    st.bar_chart(df[[
        "Evidence coverage (%)",
        "Concept coverage (%)",
    ]])

with right:
    st.subheader("Response Latency")
    st.bar_chart(df[[
        "Retrieval (s)",
        "Generation (s)",
    ]])

st.subheader("Experimental Judge Scores")

judge_rows = []

for item in summary:
    rows = [
        row for row in completed
        if row["retriever"].upper() == item["Retriever"]
    ]

    entry = {
        "Retriever": item["Retriever"],
        "Judged answers": len(rows),
    }

    for metric in (
        "correctness",
        "faithfulness",
        "relevance",
        "completeness",
    ):
        entry[metric.capitalize()] = average([
            row["judge"][metric] for row in rows
        ])

    judge_rows.append(entry)

st.dataframe(pd.DataFrame(judge_rows))

st.subheader("Inspect Individual Answers")

question_ids = list(dict.fromkeys(
    row["id"] for row in results
))

selected = st.selectbox(
    "Evaluation question",
    question_ids,
)

for row in results:
    if row["id"] != selected:
        continue

    with st.expander(
        row["retriever"].upper(),
        expanded=True,
    ):
        st.write("**Question:**", row["question"])
        st.write("**Category:**", row["category"])

        st.markdown("#### Reference answer")
        st.write(row["reference_answer"])

        st.markdown("#### Generated answer")
        st.write(
            row["generated_answer"]
            or "No generated answer"
        )

        st.markdown("#### Retrieved context")
        st.code(row["context"])

        st.markdown("#### Deterministic evaluation")
        st.json(row["evaluation"])

        st.markdown("#### LLM judge result")

        if row.get("judge_status") == "completed":
            st.json(row["judge"])
        else:
            st.warning(
                row.get("judge_error", "Not evaluated")
            )

        st.caption(
            f"RAG latency: "
            f"{row['end_to_end_seconds']:.4f}s"
        )