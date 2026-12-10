"""Show the MTTR report: manual baseline against assisted time."""
import streamlit as st


def hours(value) -> str:
    """Take a number of hours or None. Returns it as text."""
    if value is None:
        return "No data yet"
    if value < 1:
        return f"{value * 60:.0f} minutes"
    return f"{value:.1f} hours"


def display_mttr_report(report: dict) -> None:
    """Take the report from src.store.mttr_report() and show it."""
    manual, assisted = report["manual"], report["assisted"]

    columns = st.columns(3)
    columns[0].metric("Manual MTTR (history)", hours(manual["overall"]),
                      help=f"{manual['count']} resolved tickets, created to resolved")
    columns[1].metric("Assisted time to decision", hours(assisted["overall"]),
                      help=f"{assisted['count']} analyses with analyst feedback")
    saved = report["time_saved_percent"]
    columns[2].metric("Estimated time saved", f"{saved}%" if saved is not None else "No data yet")

    st.subheader("By priority")
    st.table([
        {"Priority": priority,
         "Manual MTTR": hours(manual["by_priority"][priority]),
         "Assisted time to decision": hours(assisted["by_priority"][priority])}
        for priority in manual["by_priority"]
    ])
    st.caption(report["note"])
