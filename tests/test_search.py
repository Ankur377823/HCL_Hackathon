"""Tests for src/search.py with a tiny hand-made index, so no API key is needed."""
import numpy as np
import pytest
from rank_bm25 import BM25Okapi

from src import search


def ticket(ticket_id: str, title: str, environment: str, created_at: str) -> dict:
    """Returns a ticket with the fields the search reads."""
    return {"ticket_id": ticket_id, "title": title, "description": title, "application": "VPN",
            "category": "Network", "status": "Resolved", "assignment_group": "Network Ops",
            "environment": environment, "created_at": created_at, "issue_group": "SECRET_GROUP"}


TICKETS = [
    ticket("INC1", "vpn disconnects on hotel wifi", "Production", "2026-03-01 10:00"),
    ticket("INC2", "printer paper jam tray two", "Production", "2026-06-01 10:00"),
    ticket("INC3", "vpn client will not install", "UAT", "2026-09-01 10:00"),
]
VECTORS = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]])  # one made-up vector per ticket
VPN_QUERY = np.array([1.0, 0.0])  # points at INC1


@pytest.fixture(autouse=True)
def tiny_index(monkeypatch):
    """Replaces the real 900-ticket index with three tickets."""
    index = {"tickets": TICKETS, "vectors": VECTORS,
             "bm25": BM25Okapi([search.tokenize(t["title"]) for t in TICKETS])}
    monkeypatch.setattr(search, "get_index", lambda: index)


def test_ranks_start_at_one_for_the_highest_score():
    assert search.ranks([0, 1, 2], np.array([0.2, 0.9, 0.5])) == {1: 1, 2: 2, 0: 3}


def test_filters_match_exact_values_and_dates():
    assert search.passes_filters(TICKETS[0], {"environment": ["Production"]})
    assert not search.passes_filters(TICKETS[0], {"environment": ["UAT"]})
    assert not search.passes_filters(TICKETS[0], {"date_from": "2026-06-01"})
    assert search.passes_filters(TICKETS[0], {"date_to": "2026-03-01"})
    assert search.passes_filters(TICKETS[0], {})


def test_best_match_is_first_and_explains_itself():
    results = search.search("vpn disconnects", query_vector=VPN_QUERY)
    assert results[0]["ticket_id"] == "INC1"
    assert results[0]["bm25_rank"] == 1 and results[0]["vector_rank"] == 1
    assert results[0]["fused_score"] == round(1 / 61 + 2 / 61, 4)


def test_answer_key_is_never_returned():
    results = search.search("vpn disconnects", query_vector=VPN_QUERY)
    assert all("issue_group" not in result for result in results)


def test_filters_limit_the_results():
    results = search.search("vpn", {"environment": ["UAT"]}, query_vector=VPN_QUERY)
    assert [r["ticket_id"] for r in results] == ["INC3"]


def test_no_ticket_passes_the_filters():
    assert search.search("vpn", {"date_from": "2027-01-01"}, query_vector=VPN_QUERY) == []


def test_exclude_id_leaves_one_ticket_out():
    results = search.search("vpn disconnects", exclude_id="INC1", query_vector=VPN_QUERY)
    assert "INC1" not in [r["ticket_id"] for r in results]


def test_k_limits_how_many_come_back():
    assert len(search.search("vpn", k=2, query_vector=VPN_QUERY)) == 2
