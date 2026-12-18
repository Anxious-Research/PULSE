from agent.brain import life, prospects, user_model
from agent.brain.vault import BrainVault
import pytest


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setattr(life, "get_pulse_home", lambda: tmp_path)
    vault = BrainVault(tmp_path / "brain")
    vault.ensure_vault_structure()
    monkeypatch.setattr(life, "_source", lambda: (vault, "connected"))
    monkeypatch.setattr(life, "_jobs", lambda: [{"enabled": True, "status": "error"}])
    return vault


def test_review(vault):
    life.review_if_due(1000)
    assert not life._review_log()
    life.change("enable")
    life.review_if_due(1000)
    life.review_if_due(1100)
    assert life._review_log()["checked"] == 1000
    life.review_if_due(2000)
    assert len(life._review_log()["history"]) == 1
    assert life.snapshot()["summary"]["failed"] == 1
    life.change("pause")
    life.review_if_due(3000)
    assert life._review_log()["checked"] == 2000


def test_real_memory_correction(vault):
    user_model.record_user_fact(vault, "Prefer short answers", scope="Atlas")
    fact = life.snapshot()["facts"][0]
    life.change("correct", fact["id"], "Prefer long answers")
    facts = life.snapshot()["facts"]
    assert len(facts) == 1
    assert facts[0]["scope"] == "Atlas"
    assert "long answers" in facts[0]["content"]
    with pytest.raises(ValueError):
        life.change("correct", fact["id"], "stale")


def test_complete(vault):
    prospects.capture_intention(vault, "review Atlas", cue="project")
    item = life.snapshot()["intentions"][0]
    life.change("complete", item["id"])
    assert not life.snapshot()["intentions"]
    with pytest.raises(ValueError):
        life.change("complete", "../escape")
