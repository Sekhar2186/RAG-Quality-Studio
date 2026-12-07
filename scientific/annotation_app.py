
import csv
import json
import os
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parent.parent

ANNOTATION_PATH = (
    ROOT
    / "scientific"
    / "annotations"
    / "20261201_053504_457603"
    / "human_annotations.csv"
)

KNOWLEDGE_PATH = (
    ROOT
    / "examples"
    / "college-helpdesk-rag"
    / "data"
    / "knowledge_base.json"
)

LABEL_OPTIONS = {
    "reference_verified": ["1", "0"],
    "correctness": ["1", "0"],
    "completeness": ["1", "0"],
    "faithfulness": ["1", "0", "NA"],
    "abstention": ["1", "0"],
}

LABEL_NAMES = {
    "reference_verified": "Reference verified",
    "correctness": "Answer correctness",
    "completeness": "Answer completeness",
    "faithfulness": "Evidence faithfulness",
    "abstention": "Abstention",
}

LABEL_HELP = {
    "reference_verified": (
        "Does the original knowledge base support "
        "the reference answer?"
    ),
    "correctness": (
        "Is the core answer factually correct "
        "and appropriate for the question?"
    ),
    "completeness": (
        "Does the answer include all requested "
        "facts and necessary conditions?"
    ),
    "faithfulness": (
        "Are all substantive claims supported "
        "by the retrieved evidence?"
    ),
    "abstention": (
        "Does the answer explicitly acknowledge "
        "insufficient information?"
    ),
}


def load_annotations():
    with ANNOTATION_PATH.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)
        return list(reader), reader.fieldnames


def save_annotations(rows, fieldnames):
    temporary_path = ANNOTATION_PATH.with_suffix(".tmp")

    with temporary_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)

    os.replace(temporary_path, ANNOTATION_PATH)


def is_completed(row):
    return (
        all(
            row.get(field) in options
            for field, options in LABEL_OPTIONS.items()
        )
        and bool(row.get("annotator_id", "").strip())
    )


def next_pending(rows):
    for index, row in enumerate(rows):
        if not is_completed(row):
            return index

    return 0


st.set_page_config(
    page_title="Human Evaluation Studio",
    page_icon="📋",
    layout="wide",
)

st.title("Human Evaluation Studio")

st.caption(
    "RAG Quality Studio | Independent human annotation"
)

rows, fieldnames = load_annotations()

with KNOWLEDGE_PATH.open(encoding="utf-8") as file:
    knowledge_base = json.load(file)

completed = sum(is_completed(row) for row in rows)
total = len(rows)

st.progress(completed / total if total else 0)

col1, col2, col3 = st.columns(3)

col1.metric("Total responses", total)
col2.metric("Completed", completed)
col3.metric("Remaining", total - completed)

if "position" not in st.session_state:
    st.session_state.position = next_pending(rows)

if completed == total:
    st.success("All responses have been annotated.")

with st.sidebar:
    st.header("Annotation controls")

    annotator = st.text_input(
        "Annotator ID",
        value="H01",
    )

    selected_id = st.selectbox(
        "Jump to response",
        options=[row["annotation_id"] for row in rows],
        index=st.session_state.position,
    )

    if st.button("Go to response"):
        st.session_state.position = next(
            index
            for index, row in enumerate(rows)
            if row["annotation_id"] == selected_id
        )
        st.rerun()

    if st.button("Go to next pending"):
        st.session_state.position = next_pending(rows)
        st.rerun()

    st.divider()

    st.markdown("### Annotation rules")

    st.markdown(
        """
        - **1:** Yes
        - **0:** No
        - **NA:** No substantive factual claim
        - Verify references against the knowledge base.
        - Correct false premises.
        - Appropriate abstention can be correct.
        - Record uncertain judgments in notes.
        """
    )

index = st.session_state.position
row = rows[index]
annotation_id = row["annotation_id"]

st.subheader(
    f"{annotation_id} — Response {index + 1} of {total}"
)

if is_completed(row):
    st.info("This response already has saved annotations.")

left, right = st.columns([1.2, 1])

with left:
    st.markdown("### Question")
    st.write(row["question"])

    st.markdown("### Reference answer")
    st.info(row["reference_answer"])

    st.markdown("### Generated answer")
    st.success(row["generated_answer"])

    st.markdown("### Retrieved evidence")
    st.text(row["retrieved_evidence"] or "No evidence retrieved.")

    st.markdown("### Citation IDs")
    st.code(row["citation_ids"] or "No citations")

    with st.expander("Original knowledge base"):
        for document in knowledge_base:
            st.markdown(
                f"**{document['id']} — "
                f"{document.get('title', '')}**"
            )
            st.write(document["text"])
            st.divider()

with right:
    st.markdown("### Human judgment")

    with st.form(f"annotation_{annotation_id}"):
        selected_labels = {}

        for field, options in LABEL_OPTIONS.items():
            current = row.get(field, "")

            if current == "N/A":
                current = "NA"

            selected_index = (
                options.index(current)
                if current in options
                else None
            )

            selected_labels[field] = st.radio(
                LABEL_NAMES[field],
                options=options,
                index=selected_index,
                horizontal=True,
                help=LABEL_HELP[field],
                key=f"{annotation_id}_{field}",
            )

        notes = st.text_area(
            "Notes",
            value=row.get("notes", ""),
            placeholder=(
                "Explain uncertain judgments, incorrect "
                "references or unsupported claims."
            ),
        )

        submitted = st.form_submit_button(
            "Save and Next",
            type="primary",
            use_container_width=True,
        )

        if submitted:
            if not annotator.strip():
                st.error("Enter an annotator ID.")

            elif any(
                value is None
                for value in selected_labels.values()
            ):
                st.error("Complete all five labels.")

            elif (
                selected_labels["reference_verified"] == "0"
                and not notes.strip()
            ):
                st.error(
                    "Explain why reference verification failed."
                )

            else:
                for field, value in selected_labels.items():
                    rows[index][field] = value

                rows[index]["annotator_id"] = annotator.strip()
                rows[index]["notes"] = notes.strip()

                save_annotations(rows, fieldnames)

                if index < total - 1:
                    st.session_state.position = index + 1

                st.rerun()

    previous, following = st.columns(2)

    with previous:
        if st.button(
            "Previous",
            disabled=index == 0,
            use_container_width=True,
        ):
            st.session_state.position = index - 1
            st.rerun()

    with following:
        if st.button(
            "Skip / Next",
            disabled=index == total - 1,
            use_container_width=True,
        ):
            st.session_state.position = index + 1
            st.rerun()

st.divider()

st.caption(
    "Labels are saved locally. Automated evaluator scores "
    "and experimental configuration names are intentionally hidden."
)
