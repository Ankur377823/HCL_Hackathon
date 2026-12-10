"""Show one analysis result: labels, outcome, recommendation with evidence, similar tickets."""
import streamlit as st

from components.feedback import show_feedback

LOW_CONFIDENCE = 0.6  # below this the analyst is asked to confirm the label

LABELS = [("Category", "category"), ("Subcategory", "subcategory"),
          ("Priority", "priority"), ("Assignment Group", "assignment_group")]

# outcome -> (how to show it, message)
OUTCOMES = {
    "answered": (st.success, "A recommendation is available, backed by past tickets."),
    "multiple_paths": (st.info, "Past tickets point to more than one possible cause."),
    "needs_clarification": (st.warning, "The ticket is too vague. More information is needed."),
    "needs_human_review": (st.error, "No strong evidence was found. Send to the assignment "
                                     "group for human review."),
}


def show_labels(result: dict) -> None:
    """Show the four predicted labels, each with its confidence."""
    st.subheader("Ticket Classification")
    classification = result["classification"]
    for column, (label, key) in zip(st.columns(4), LABELS):
        confidence = float(classification["confidence"].get(key) or 0)
        with column:
            st.markdown(f"**{label}:** {classification.get(key) or 'Unknown'}")
            st.progress(confidence)
            st.caption(f"Confidence: {confidence:.0%} of the 5 nearest tickets agree")
            if confidence < LOW_CONFIDENCE:
                st.warning("Low confidence. Please confirm.")


def show_outcome(result: dict) -> None:
    """Show the evidence gate's decision as a coloured message."""
    st.subheader("Analysis Outcome")
    show, message = OUTCOMES[result["outcome"]]
    show(message)


def show_recommendation(result: dict) -> None:
    """Show the resolution paths with their evidence, or the clarifying question."""
    recommendation = result["recommendation"]

    if recommendation["clarifying_question"]:
        st.subheader("Question for the User")
        st.info(recommendation["clarifying_question"])
        return
    if not recommendation["paths"]:
        return

    st.subheader("Recommended Resolution")
    st.caption(f"Recommendation confidence: {recommendation['confidence']:.0%}")

    for number, path in enumerate(recommendation["paths"], start=1):
        st.markdown(f"#### Path {number}: {path['root_cause']}")
        for step in path["steps"]:
            st.markdown(f"- {step}")
        for evidence in path["evidence"]:
            with st.expander(f"Evidence from {evidence['ticket_id']}"):
                st.markdown(f"**Quote:** \"{evidence['quote']}\"")
                st.markdown(f"**Why it matches:** {evidence['reason']}")

    st.markdown("**Was this recommendation helpful?**")
    show_feedback(result["analysis_id"], "recommendation", "recommendation", with_comment=True)


def show_similar(result: dict) -> None:
    """Show the similar past tickets with their scores and feedback buttons."""
    st.subheader("Similar Past Tickets")
    if not result["similar"]:
        st.info("No similar tickets were found for these filters.")
        return

    for ticket in result["similar"]:
        ticket_id = ticket["ticket_id"]
        heading = f"{ticket_id}: {ticket['title']} (match score {ticket['rerank_score']}/10)"
        with st.expander(heading):
            if ticket["status"] == "Open":
                st.warning("This ticket is still open: a possible duplicate of a live incident.")
            st.write(ticket["description"])
            st.write(f"**Status:** {ticket['status']} | **Application:** {ticket['application']} "
                     f"| **Cause:** {ticket['cause_label']}")
            if ticket["resolution"]:
                st.write(f"**Resolution:** {ticket['resolution']}")
            st.caption(f"Why it was found: keyword rank {ticket['bm25_rank']}, "
                       f"meaning rank {ticket['vector_rank']}, match score {ticket['rerank_score']}/10")
            show_feedback(result["analysis_id"], ticket_id, f"similar_{ticket_id}")


def display_result(result: dict) -> None:
    """Show the whole result, top to bottom."""
    show_labels(result)
    st.divider()
    show_outcome(result)
    show_recommendation(result)
    st.divider()
    show_similar(result)
    st.caption(f"Audit record: analysis {result['analysis_id']}")
