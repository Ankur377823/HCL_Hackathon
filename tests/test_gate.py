"""Tests for src/gate.py. Plain rules, so no API key is needed."""
from src.gate import gate, is_vague, strong_matches

CLEAR_TEXT = "Outlook is slow when opening emails"


def candidate(score: int, cause: str = "stale credentials", status: str = "Resolved") -> dict:
    """Returns a reranked candidate with the fields the gate reads."""
    return {"ticket_id": "INC1", "status": status, "rerank_score": score, "cause_label": cause}


def test_generic_words_are_vague():
    assert is_vague("help, system not working please fix")


def test_specific_words_are_not_vague():
    assert not is_vague(CLEAR_TEXT)


def test_vague_ticket_asks_for_clarification_even_with_strong_matches():
    assert gate("it is not working", [candidate(10)]) == "needs_clarification"


def test_no_candidates_goes_to_human_review():
    assert gate(CLEAR_TEXT, []) == "needs_human_review"


def test_score_below_threshold_goes_to_human_review():
    assert gate(CLEAR_TEXT, [candidate(6)]) == "needs_human_review"


def test_open_ticket_is_not_evidence():
    assert strong_matches([candidate(10, status="Open")]) == []


def test_one_cause_is_answered():
    candidates = [candidate(9), candidate(7, cause="Stale Credentials ")]
    assert gate(CLEAR_TEXT, candidates) == "answered"


def test_two_causes_give_multiple_paths():
    candidates = [candidate(9), candidate(8, cause="oversized mailbox")]
    assert gate(CLEAR_TEXT, candidates) == "multiple_paths"
