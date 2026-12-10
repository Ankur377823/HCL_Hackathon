"""Tests for src/reranker.py. The LLM is faked, so these run without an API key."""
from src import reranker


def candidates(count: int) -> list[dict]:
    """Returns simple search results INC1, INC2, ..."""
    return [{"ticket_id": f"INC{n}", "title": "VPN drops", "description": "mail me at a.b@example.com",
             "status": "Resolved", "root_cause": "old client", "resolution": "updated client"}
            for n in range(1, count + 1)]


def fake_llm(monkeypatch, results: list) -> list:
    """Makes the LLM return the given results. Returns the list the prompts get recorded in."""
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return {"results": results}

    monkeypatch.setattr(reranker, "ask_json", ask)
    return prompts


def test_no_candidates_means_no_llm_call(monkeypatch):
    prompts = fake_llm(monkeypatch, [])
    assert reranker.rerank("VPN drops", []) == []
    assert prompts == []


def test_best_score_comes_first_with_cause_label(monkeypatch):
    fake_llm(monkeypatch, [{"ticket_id": "INC1", "score": 3, "cause_label": "DNS"},
                           {"ticket_id": "INC2", "score": 9, "cause_label": " Old Client "}])
    result = reranker.rerank("VPN drops", candidates(2))
    assert [(r["ticket_id"], r["rerank_score"], r["cause_label"]) for r in result] == [
        ("INC2", 9, "old client"), ("INC1", 3, "dns")]


def test_keeps_only_the_top_five(monkeypatch):
    fake_llm(monkeypatch, [{"ticket_id": f"INC{n}", "score": n, "cause_label": "x"} for n in range(1, 9)])
    result = reranker.rerank("VPN drops", candidates(8))
    assert [r["ticket_id"] for r in result] == ["INC8", "INC7", "INC6", "INC5", "INC4"]


def test_bad_scores_are_made_safe(monkeypatch):
    fake_llm(monkeypatch, [{"ticket_id": "INC1", "score": 99}, {"ticket_id": "INC2", "score": "high"},
                           {"ticket_id": "INC999", "score": 10}])  # INC999 was never sent
    result = {r["ticket_id"]: r for r in reranker.rerank("VPN drops", candidates(3))}
    assert set(result) == {"INC1", "INC2", "INC3"}
    assert result["INC1"]["rerank_score"] == 10
    assert result["INC2"]["rerank_score"] == 0
    assert result["INC3"]["rerank_score"] == 0 and result["INC3"]["cause_label"] == "unknown"


def test_prompt_has_no_personal_data(monkeypatch):
    prompts = fake_llm(monkeypatch, [])
    reranker.rerank("VPN drops, call +91-90000-00011", candidates(1))
    assert "a.b@example.com" not in prompts[0] and "90000" not in prompts[0]
