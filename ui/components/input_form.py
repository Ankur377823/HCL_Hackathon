"""The ticket form: title, description and the search filters."""
import streamlit as st

from src.data import load_tickets, taxonomy

# Filter name sent to the search -> (label on screen, key in taxonomy())
FILTERS = {
    "application": ("Application", "applications"),
    "category": ("Category", "categories"),
    "assignment_group": ("Assignment Group", "assignment_groups"),
    "status": ("Status", "statuses"),
    "environment": ("Environment", "environments"),
}


@st.cache_data
def filter_options() -> dict:
    """Returns the allowed values for every filter, read once from the ticket data."""
    return taxonomy(load_tickets())


def create_ticket_form() -> dict | None:
    """Show the form.
    Returns {"title", "description", "filters"} when it is submitted and valid, else None."""
    options = filter_options()
    st.subheader("Submit IT Ticket")

    with st.form("ticket_input_form"):
        title = st.text_input("Ticket Title", placeholder="Example: VPN connection not working")
        description = st.text_area("Ticket Description", height=130,
                                   placeholder="Describe the issue in detail...")

        st.markdown("**Limit the search for similar tickets (optional)**")
        columns = st.columns(3)
        filters = {}
        for position, (name, (label, options_key)) in enumerate(FILTERS.items()):
            with columns[position % 3]:
                filters[name] = st.multiselect(label, options[options_key])
        with columns[2]:
            start_date = st.date_input("Created from", value=None)
            end_date = st.date_input("Created to", value=None)

        submitted = st.form_submit_button("Analyze Ticket", type="primary",
                                          use_container_width=True)

    if not submitted:
        return None
    if not title.strip() or not description.strip():
        st.error("Please enter both a ticket title and a description.")
        return None
    if start_date and end_date and start_date > end_date:
        st.error("The start date cannot be after the end date.")
        return None

    if start_date:
        filters["date_from"] = start_date.isoformat()
    if end_date:
        filters["date_to"] = end_date.isoformat()
    filters = {name: value for name, value in filters.items() if value}  # drop empty filters
    return {"title": title.strip(), "description": description.strip(), "filters": filters}
