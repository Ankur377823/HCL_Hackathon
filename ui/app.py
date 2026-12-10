"""The analyst's screen: submit a ticket, read the analysis, give feedback.

Run from the project root:  streamlit run ui/app.py
"""
import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))          # so "src" can be imported
sys.path.insert(0, str(PROJECT_ROOT / "ui"))   # so "components" can be imported

from components.input_form import create_ticket_form
from components.result_view import display_result
from src.pipeline import analyze

st.set_page_config(page_title="IT Ticket Analysis Assistant", page_icon="🎫", layout="wide")

with st.sidebar:
    st.title("IT Ticket Assistant")
    st.caption("Evidence-backed IT support analysis")
    st.divider()
    st.page_link("pages/mttr_report.py", label="MTTR Report", icon="📊")
    st.divider()
    st.caption("The assistant only analyses and recommends. It never changes a ticket. "
               "All ticket data is synthetic.")

st.title("Intelligent IT Ticket Analysis Assistant")
st.write("Submit an incident to see its classification, similar past tickets, "
         "and a resolution recommendation backed by evidence.")
st.divider()

ticket = create_ticket_form()

if ticket:
    try:
        with st.spinner("Analysing the ticket (about 10 seconds)..."):
            # Kept in the session so the result stays on screen when a feedback button is clicked.
            st.session_state["result"] = analyze(ticket)
    except Exception as error:  # no API key, no network: show the reason, not a stack trace
        st.session_state.pop("result", None)
        st.error(f"The ticket could not be analysed: {error}")

if "result" in st.session_state:
    st.divider()
    display_result(st.session_state["result"])
else:
    st.info("Enter a ticket title and description, then select Analyze Ticket.")
