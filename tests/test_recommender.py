"""Tests for src/recommender.py. The LLM is faked, so these run without an API key."""
from src import recommender

STRONG = [
    {"ticket_id": "INC1", "title": "Outlook slow", "description": "Outlook is slow", "status": "Resolved",
     "rerank_score": 9, "cause_label": "large mailbox",
     "root_cause": "The mailbox file had grown past its size limit.",
     "resolution": "Archived old mail and compacted the mailbox file."},
    {"ticket_id": "INC2", "title": "Outlook hangs", "description": "Outlook hangs", "status": "Resolved",
     "rerank_score": 7, "cause_label": "large mailbox",
     "root_cause": "Mailbox over quota.", "resolution": "Archived old mail."},
]
TEXT = "Outlook is very slow, other apps are fine"
REAL_QUOTE = "Archived old mail and compacted the mailbox file."


def fake_llm(monkeypatch, paths: list) -> list:
    """Makes the LLM return the given paths. Returns the list the prompts get recorded in."""
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return {"paths": paths}

    monkeypatch.setattr(recommender, "ask_json", ask)
    return prompts


def path(ticket_id: str, quote: str) -> dict:
    """Returns one path the way the LLM writes it."""
    return {"root_cause": "Mailbox too large", "steps": ["Archive old mail", "Compact the mailbox"],
            "evidence": [{"ticket_id": ticket_id, "quote": quote, "reason": "Same symptom"}]}


def test_clarification_asks_a_question_without_the_llm(monkeypatch):
    prompts = fake_llm(monkeypatch, [])
    result = recommender.recommend("help", "needs_clarification", [])
    assert result["clarifying_question"] and result["paths"] == [] and prompts == []


def test_human_review_gives_nothing_without_the_llm(monkeypatch):
    prompts = fake_llm(monkeypatch, [])
    result = recommender.recommend(TEXT, "needs_human_review", STRONG)
    assert result == {"paths": [], "confidence": 0.0, "clarifying_question": None} and prompts == []


def test_real_quote_is_kept_and_confidence_comes_from_the_cited_ticket(monkeypatch):
    fake_llm(monkeypatch, [path("INC1", REAL_QUOTE)])
    result = recommender.recommend(TEXT, "answered", STRONG)
    assert result["paths"][0]["evidence"][0]["ticket_id"] == "INC1"
    assert result["paths"][0]["steps"] == ["Archive old mail", "Compact the mailbox"]
    assert result["confidence"] == 0.9


def test_invented_quote_is_dropped(monkeypatch):
    fake_llm(monkeypatch, [path("INC1", "Reinstalled Outlook from the software centre.")])
    assert recommender.recommend(TEXT, "answered", STRONG)["paths"] == []


def test_unknown_ticket_is_dropped(monkeypatch):
    fake_llm(monkeypatch, [path("INC999", "Archived old mail.")])
    assert recommender.recommend(TEXT, "answered", STRONG)["paths"] == []


def test_weak_ticket_cannot_be_cited(monkeypatch):
    weak = [{**STRONG[0], "rerank_score": 5}]
    fake_llm(monkeypatch, [path("INC1", REAL_QUOTE)])
    assert recommender.recommend(TEXT, "answered", weak)["paths"] == []


def test_prompt_has_no_personal_data(monkeypatch):
    prompts = fake_llm(monkeypatch, [])
    recommender.recommend(TEXT + " mail ravi.c@example.com", "answered", STRONG)
    assert "ravi.c@example.com" not in prompts[0]
