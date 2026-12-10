"""Tests for the HTTP API. The pipeline is faked, so these run without an API key."""
import copy

import pytest
from fastapi.testclient import TestClient

from src import store
from src.api import main
from src.store import SAMPLE_RESULT

client = TestClient(main.app)
TICKET = {"title": "VPN drops", "description": "VPN drops in the hotel"}


@pytest.fixture(autouse=True)
def fake_pipeline(tmp_path, monkeypatch):
    """Points the store at an empty database and replaces analyze() with a saved sample."""
    monkeypatch.setattr(store, "DB_FILE", tmp_path / "api_test.db")

    def analyze(ticket):
        result = copy.deepcopy(SAMPLE_RESULT)
        result["analysis_id"] = store.save_analysis(result)
        return result

    monkeypatch.setattr(main, "analyze", analyze)


def new_analysis() -> int:
    """Posts one ticket. Returns its analysis id."""
    response = client.post("/analyze", json=TICKET)
    assert response.status_code == 200
    return response.json()["analysis_id"]


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_analyze_returns_the_result():
    assert client.post("/analyze", json=TICKET).json()["outcome"] == SAMPLE_RESULT["outcome"]


def test_analyze_needs_a_description():
    assert client.post("/analyze", json={"title": "VPN drops"}).status_code == 422


def test_feedback_is_stored_in_the_audit_record():
    analysis_id = new_analysis()
    body = {"analysis_id": analysis_id, "target": "recommendation", "verdict": "useful"}
    assert client.post("/feedback", json=body).json() == {"saved": True}
    record = client.get(f"/analysis/{analysis_id}").json()
    assert [item["verdict"] for item in record["feedback"]] == ["useful"]


def test_unknown_verdict_is_rejected():
    body = {"analysis_id": new_analysis(), "target": "recommendation", "verdict": "great"}
    assert client.post("/feedback", json=body).status_code == 400


def test_unknown_analysis_is_not_found():
    assert client.get("/analysis/999999").status_code == 404


def test_mttr_report_has_the_manual_baseline():
    report = client.get("/mttr").json()
    assert report["manual"]["overall"] == 37.8
    assert set(report["manual"]["by_priority"]) == {"P1", "P2", "P3", "P4"}
