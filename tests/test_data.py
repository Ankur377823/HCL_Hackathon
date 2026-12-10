"""Tests for src/data.py against the real ticket file."""
from src.data import indexable, load_tickets, taxonomy


def test_loads_all_thousand_tickets():
    tickets = load_tickets()
    assert len(tickets) == 1000
    assert tickets[0]["ticket_id"] == "INC00001"


def test_restricted_tickets_are_never_indexed():
    kept = indexable(load_tickets())
    assert len(kept) == 900
    assert not any(str(ticket["is_restricted"]).lower() == "true" for ticket in kept)


def test_taxonomy_lists_the_allowed_values():
    values = taxonomy(load_tickets())
    assert len(values["categories"]) == 5
    assert len(values["assignment_groups"]) == 6
    assert sorted(values["statuses"]) == ["Open", "Resolved"]
    assert sorted(values["environments"]) == ["Dev", "Production", "UAT"]
