"""Tests for src/pipeline.py. Every step is faked, so these check only the order and the rules."""
import pytest

from src import pipeline, store

FOUND = [{"ticket_id": "INC1", "title": "VPN drops", "description": "Call me on +91-90000-00011",
          "status": "Resolved", "root_cause": "Old client", "resolution": "Updated the client"}]
LABELS = {"category": "Network", "subcategory": "VPN", "priority": "P2", "assignment_group": "Network Ops",
          "confidence": {"category": 1.0, "subcategory": 1.0, "priority": 0.6, "assignment_group": 0.8}}
PATH = {"root_cause": "Old client", "steps": ["Update the client"],
        "evidence": [{"ticket_id": "INC1", "quote": "Updated the client", "reason": "Same symptom"}]}
TICKET = {"title": "VPN drops", "description": "VPN drops at home, mail ravi.c@example.com"}


def fake_rerank(text, found):
    """Gives every found ticket a score of 9 and the same cause."""
    return [{**ticket, "rerank_score": 9, "cause_label": "old client"} for ticket in found]


@pytest.fixture(autouse=True)
def fake_steps(tmp_path, monkeypatch):
    """Fakes search, classify and rerank, and points the store at an empty database."""
    monkeypatch.setattr(store, "DB_FILE", tmp_path / "pipeline_test.db")
    monkeypatch.setattr(pipeline, "search", lambda text, filters, exclude_id=None: [dict(t) for t in FOUND])
    monkeypatch.setattr(pipeline, "classify", lambda text, found: LABELS)
    monkeypatch.setattr(pipeline, "rerank", fake_rerank)


def set_steps(monkeypatch, outcome: str, paths: list) -> None:
    """Makes the gate return this outcome and the recommender return these paths."""
    recommendation = {"paths": paths, "confidence": 0.9, "clarifying_question": None}
    monkeypatch.setattr(pipeline, "gate", lambda text, similar: outcome)
    monkeypatch.setattr(pipeline, "recommend", lambda text, outcome, similar: recommendation)


def test_result_has_every_part_and_is_saved(monkeypatch):
    set_steps(monkeypatch, "answered", [PATH])
    result = pipeline.analyze(TICKET)
    assert result["outcome"] == "answered"
    assert result["classification"] == LABELS
    assert result["similar"][0]["ticket_id"] == "INC1"
    assert result["timestamps"]["created_at"] and result["timestamps"]["recommended_at"]
    assert store.get_analysis(result["analysis_id"])["outcome"] == "answered"


def test_personal_data_is_masked_in_the_result(monkeypatch):
    set_steps(monkeypatch, "answered", [PATH])
    result = pipeline.analyze(TICKET, save=False)
    assert "ravi.c@example.com" not in result["ticket"]["description"]
    assert "90000" not in result["similar"][0]["description"]


def test_save_false_writes_nothing(monkeypatch):
    set_steps(monkeypatch, "answered", [PATH])
    assert "analysis_id" not in pipeline.analyze(TICKET, save=False)


def test_no_checked_evidence_becomes_human_review(monkeypatch):
    set_steps(monkeypatch, "answered", [])
    assert pipeline.analyze(TICKET, save=False)["outcome"] == "needs_human_review"


def test_multiple_paths_with_one_path_becomes_answered(monkeypatch):
    set_steps(monkeypatch, "multiple_paths", [PATH])
    assert pipeline.analyze(TICKET, save=False)["outcome"] == "answered"


def test_two_paths_stay_multiple_paths(monkeypatch):
    set_steps(monkeypatch, "multiple_paths", [PATH, PATH])
    assert pipeline.analyze(TICKET, save=False)["outcome"] == "multiple_paths"
