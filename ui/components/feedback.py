"""Feedback buttons: useful, incorrect, unresolved. Saved to the audit database."""
import streamlit as st

from src.store import save_feedback

VERDICTS = ["useful", "incorrect", "unresolved"]


def show_feedback(analysis_id: int, target: str, key_prefix: str, with_comment: bool = False) -> None:
    """Show the three buttons for one target: "recommendation" or a ticket ID.
    A click saves the verdict against the analysis."""
    comment = ""
    if with_comment:
        comment = st.text_input("Comment (optional)", key=f"{key_prefix}_comment")

    columns = st.columns(3)
    for column, verdict in zip(columns, VERDICTS):
        with column:
            if st.button(verdict.capitalize(), key=f"{key_prefix}_{verdict}",
                         use_container_width=True):
                try:
                    save_feedback(analysis_id, target, verdict, comment)
                    st.success(f"Saved: {verdict}.")
                except ValueError as error:
                    st.error(f"Feedback was not saved: {error}")
