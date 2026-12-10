"""Show one analysis result: labels, outcome, recommendation with evidence, similar tickets."""
import streamlit as st

from components.feedback import show_feedback

CONFIDENCE_LIMIT = 0.6  # below this the analyst is asked to confirm the label

LABELS = [("Category", "category"), ("Subcategory", "subcategory"),
          ("Priority", "priority"), ("Assignment Group", "assignment_group")]

# outcome -> (how to show it, message)
OUTCOMES = {
    "answered": (st.success, "Analysis completed. Recommendation available."),
    "multiple_paths": (st.info, "Multiple possible resolution paths identified."),
    "needs_clarification": (st.warning, "Additional information is required."),
    "needs_human_review": (st.error, "Human review is required."),
}


def show_labels(result: dict) -> None:
    """Show the four predicted labels, each with its confidence."""
    st.subheader("Ticket Classification")
    classification = result.get("classification", {})
    for column, (label, key) in zip(st.columns(4), LABELS):
        confidence = float(classification.get("confidence", {}).get(key) or 0)
        with column:
            st.markdown(f"**{label}:** {classification.get(key) or 'Unknown'}")
            st.progress(min(max(confidence, 0.0), 1.0))
            st.caption(f"Confidence: {confidence:.0%}")
            if confidence < CONFIDENCE_LIMIT:
                st.warning("Please confirm this prediction.")


def show_outcome(result: dict) -> None:
    """Show the evidence gate's decision as a coloured message."""
    st.subheader("Analysis Outcome")
    show, message = OUTCOMES.get(result.get("outcome"), (st.warning, "Unknown analysis outcome."))
    show(message)


def show_path(path: dict, number: int) -> None:
    """Show one resolution path: root cause, steps and the evidence behind it."""
    st.markdown(f"### Resolution Path {number}")
    st.markdown(f"**Root Cause:** {path.get('root_cause', 'Not available')}")
    st.markdown("**Recommended Resolution Steps**")
    for step in path.get("steps", []):
        st.markdown(f"- {step}")
    st.markdown("**Supporting Evidence**")
    for evidence in path.get("evidence", []):
        with st.expander(f"Evidence: {evidence.get('ticket_id', 'Unknown')}"):
            st.markdown(f"**Quote:** {evidence.get('quote', 'Not available')}")
            st.markdown(f"**Reason:** {evidence.get('reason', 'Not available')}")


def show_recommendation(result: dict) -> None:
    """Show the recommendation, the clarifying question, or the hand-off message."""
    st.subheader("AI Recommendation")
    outcome = result.get("outcome")
    recommendation = result.get("recommendation", {})

    if outcome == "needs_clarification":
        st.warning("Please provide additional information.")
        if recommendation.get("clarifying_question"):
            st.info(recommendation["clarifying_question"])
        return
    if outcome == "needs_human_review":
        st.error("Please send this ticket to the assignment group for human review.")
        return

    paths = recommendation.get("paths", [])
    if not paths:
        st.info("No recommendation paths available.")
        return

    if recommendation.get("confidence"):
        st.caption(f"Recommendation confidence: {recommendation['confidence']}")
    for number, path in enumerate(paths[:3], start=1):
        show_path(path, number)

    st.markdown("#### Feedback on Recommendation")
    show_feedback(result.get("analysis_id"), "recommendation", "recommendation")


def show_similar(result: dict) -> None:
    """Show the similar past tickets, why each was found, and feedback buttons."""
    st.subheader("Similar Historical Tickets")
    similar = result.get("similar", [])
    if not similar:
        st.info("No similar tickets found.")
        return

    for index, ticket in enumerate(similar):
        ticket_id = ticket.get("ticket_id", "Unknown")
        with st.expander(f"{ticket_id} - {ticket.get('title', 'No title')}", expanded=True):
            if str(ticket.get("status", "")).lower() == "open":
                st.warning("Possible duplicate of an open incident.")
            st.write(f"**Status:** {ticket.get('status', 'Unknown')} | "
                     f"**Cause:** {ticket.get('cause_label', 'Unknown')}")
            if ticket.get("resolution"):
                st.write(f"**Resolution:** {ticket['resolution']}")
            st.caption(f"Why it was found: keyword rank {ticket.get('bm25_rank', 'N/A')}, "
                       f"meaning rank {ticket.get('vector_rank', 'N/A')}, "
                       f"match score {ticket.get('rerank_score', 'N/A')}/10")
            show_feedback(result.get("analysis_id"), ticket_id, f"similar_{index}")


def display_result(result: dict) -> None:
    """Show the whole result, top to bottom."""
    show_labels(result)
    st.divider()
    show_outcome(result)
    st.divider()
    show_recommendation(result)
    st.divider()
    show_similar(result)
