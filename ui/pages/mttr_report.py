"""MTTR page: manual baseline from history against the assistant's recorded times."""
import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "ui"))

from components.metrics import display_mttr_report
from src.store import mttr_report

st.set_page_config(page_title="MTTR Report", page_icon="📊", layout="wide")
st.title("MTTR Report")
st.write("Mean time to resolve: the manual baseline from past tickets, compared with "
         "tickets handled with the assistant.")
st.divider()

display_mttr_report(mttr_report())
