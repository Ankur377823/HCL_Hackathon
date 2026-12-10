"""The ticket form: title, description and the search filters."""
import streamlit as st

from src.data import load_tickets, taxonomy

# Filter label on screen -> (key sent to the search, key in taxonomy())
FILTERS = {
    "Application": ("application", "applications"),
    "Category": ("category", "categories"),
    "Assignment Group": ("assignment_group", "assignment_groups"),
    "Status": ("status", "statuses"),
    "Environment": ("environment", "environments"),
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
        filters = {}
        columns = st.columns(3)
        for position, (label, (key, options_key)) in enumerate(FILTERS.items()):
            with columns[position % 3]:
                filters[key] = st.multiselect(label, options[options_key])
        with columns[2]:
            date_range = st.date_input("Created between", value=[])

        submitted = st.form_submit_button("Analyze Ticket", type="primary",
                                          use_container_width=True)

    if not submitted:
        return None
    if not title.strip() or not description.strip():
        st.error("Please enter both a ticket title and a description.")
        return None

    if len(date_range) >= 1:
        filters["date_from"] = date_range[0].isoformat()
    if len(date_range) == 2:
        filters["date_to"] = date_range[1].isoformat()

    filters = {key: value for key, value in filters.items() if value}  # drop empty filters
    return {"title": title.strip(), "description": description.strip(), "filters": filters}
