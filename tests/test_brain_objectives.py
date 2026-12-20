"""Behavior through the profile actions, real files, Brain and scheduler."""
import json
import time

import pytest

from agent.brain import life, life_objectives, life_work as work
from agent.brain.life_recipes import transform
from pulse_constants import reset_pulse_home_override, set_pulse_home_override


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    token = set_pulse_home_override(tmp_path / "profile")
    monkeypatch.setattr(work, "_power_ok", lambda: True)
    folder = tmp_path / "Oak"
    folder.mkdir()
    try:
        life.change("enable")
        life.change("monitor", value=str(folder))
        yield folder
    finally:
        reset_pulse_home_override(token)


def grant(source, goal, **kwargs):
    value = json.dumps(dict(source=source, goal=goal, **kwargs))
    preview = life.change("preview_objective", value=value)
    return life.change("delegate", preview["token"], value)["id"]


def current():
    return work.read()["objectives"][0]


def test_goal_to_verified_function_and_one_more_case(project):
    examples = [["A  b", "a-b"], [" hi ", "hi"], [" LONG Title ", "long-title"]]
    doc = json.dumps(dict(name="slug", examples=examples))
    (project/"spec.json").write_text(doc)
    key = grant("spec.json", "Build a Python function to normalize titles")
    assert grant("spec.json", "Build a Python function to normalize titles") == key
    work.work_once()
    item = current()
    assert item["status"] == "verified", item
    assert item["runs"] == 1 and "3/3" in item["evidence"]
    assert len(list(project.glob("*.py"))) == 1
    assert (project/"spec.json").read_text() == doc
    assert item["memory"] and item["output_hash"]


def test_crash_after_publish_is_idempotent(project, monkeypatch):
    (project/"data.json").write_text('{"a": [1,], "literal": ",]",}')
    grant("data.json", "Fix trailing JSON commas")
    publish = life_objectives._publish
    def interrupt(*args):
        publish(*args)
        raise SystemExit()
    with monkeypatch.context() as patch:
        patch.setattr(life_objectives, "_publish", interrupt)
        with pytest.raises(SystemExit):
            work.work_once()
    assert current()["status"] == "staged"
    out = project/current()["output"]
    before = out.stat()
    assert json.loads(out.read_text()) == {"a":[1],"literal":",]"}
    work.work_once()
    assert current()["status"] == "verified"
    assert out.stat().st_ino == before.st_ino
    assert len(list(project.glob("PULSE-*"))) == 1


def test_real_fallback_adoption_and_rollback(project):
    def run(n, sep):
        path = project/f"incoming{n}.csv"
        path.write_text(f"city{sep}qty\nOak{sep}{n}\nOak{sep}{n}\n")
        grant(path.name, "Remove duplicate sales records")
        work.work_once()
        item = current()
        assert item["status"] == "verified", item
        assert (project/item["output"]).read_text() == f"city,qty\nOak,{n}\n"
        return item
    original = run(1, ";")
    assert "12/12" in original["lesson"] and original["attempts"] == 2
    for n, sep in enumerate(("|", "\t", ";", ","), start=2):
        learned = run(n, sep)
        assert learned["learned"] and learned["attempts"] == 1, learned
    life.change("reset_csv")
    assert run(6, ";")["attempts"] == 2


def test_event_change_and_stop(project):
    source = project/"tool.py"
    source.write_text("if True\n    print('ok')\n")
    key = grant("tool.py", "Repair missing block colons", repeat=True)
    work.work_once()
    assert current()["status"] == "watching"
    assert (project/current()["output"]).read_text().startswith("if True:")
    for n in (1, 2):
        if n == 2:
            source.write_text("def twice(x)\n    return x*2\n")
        with work.edit() as state:
            state["objectives"][0]["next"] = 0
        work.work_once()
        assert len(list(project.glob("PULSE-*"))) == n
    life.change("stop_objective", key)
    source.write_text("if False\n    pass\n")
    work.work_once()
    assert current()["status"] == "stopped"
    life.change("forget_project")
    assert "objectives" not in work.read()


def test_authority_is_not_inferred(project, tmp_path):
    outside = tmp_path / "Pine.json"
    outside.write_text('{"secret":1}')
    for source, goal in [("../Pine.json","Repair JSON"),("a.json","maybe fix"),("a.json","do stuff"),
                         ("a.json","Fix then upload"),(".private.json","fix")]:
        with pytest.raises(ValueError):
            grant(source, goal)
    (project / "input.json").symlink_to(outside)
    grant("input.json","repair this json")
    work.work_once()
    assert current()["status"] == "blocked"
    assert not list(project.glob("PULSE-*"))
    assert outside.read_text() == '{"secret":1}'


def test_declared_scope_is_pinned(project):
    value = json.dumps(dict(source="a.json",goal="fix json"))
    token = life.change("preview_objective", value=value)["token"]
    with pytest.raises(ValueError):
        life.change("delegate",token,value.replace("a.json","different.json"))
    life.change("forget_project")
    with pytest.raises(ValueError):
        life.change("delegate",token,value)
    assert not work.read().get("objectives")


def test_profile_scope_and_existing_state(project,tmp_path):
    with work.edit() as state:
        state["unknown_future_field"] = 17
    grant("notes.csv", "Remove duplicates")
    other = set_pulse_home_override(tmp_path / "another")
    try:
        work.work_once()
        assert not work.read().get("objectives")
        assert not life.presence()["enabled"]
    finally:
        reset_pulse_home_override(other)
    assert work.read()["unknown_future_field"] == 17
    assert current()["status"] == "queued"


def test_wait_for_dependencies_and_resume(project):
    grant("a.json","fix JSON")
    first = current()["id"]
    (project/"b.json").write_text('{"x": 0,}')
    grant("b.json","fix JSON", after=first, priority="high")
    work.work_once()
    assert current()["status"] == "waiting"
    work.work_once()
    assert work.read()["objectives"][1]["status"] == "waiting"
    (project/"a.json").write_text('{"ready": true}')
    life.change("retry_objective", first)
    work.work_once()
    life.change("retry_objective", current()["id"])
    work.work_once()
    assert all(i["status"] == "verified" for i in work.read()["objectives"])


def test_interrupt_and_pause_preserve_owner_output(project,monkeypatch):
    (project/"data.json").write_text('{"a":1,}')
    grant("data.json", "fix")
    life.change("pause")
    work.work_once()
    assert not list(project.glob("PULSE-*"))
    life.change("enable")
    with monkeypatch.context() as patch:
        patch.setattr(life_objectives, "_publish", lambda *args: (_ for _ in ()).throw(SystemExit()))
        with pytest.raises(SystemExit):
            work.work_once()
    target = project/current()["output"]
    target.write_text("owner data")
    work.work_once()
    assert target.read_text() == "owner data" and current()["status"] == "blocked"


def test_untrusted_input_stays_data():
    for doc in ('{"k":1,"k":2}', '[,]', 'not json'):
        with pytest.raises(ValueError):
            transform("json", doc.encode())
    with pytest.raises(ValueError):
        transform("function", b'{"name":"bad(): pass","examples":[]}')
    with pytest.raises(ValueError):
        transform("csv", b"a,b;c\n1,2;3\n")


def test_triage_provider_recovery(project, monkeypatch):
    life.change("life_route", "custom:fixture", "Gateway")
    monkeypatch.setattr(life, "_jobs", lambda: [{"name":"Example","status":"error"}])
    life.change("watch",work.MODELS[0])
    def offline(*a):
        raise ConnectionError()
    monkeypatch.setattr(work, "generate", offline)
    work.work_once()
    task = work.read()["items"][0]
    assert task["status"] == "queued" and task["retry_at"] > time.time()
    work.work_once()
    assert work.read()["items"][0]["attempts"] == 1
    with work.edit() as state:
        state["items"][0]["retry_at"] = 0
    monkeypatch.setattr(work,"generate",lambda *a:"recovered")
    work.work_once()
    assert work.read()["items"][0]["status"] == "review"
    assert len(work.read()["items"]) == 1


def test_procedure_reuse_is_conditional(project):
    def build(n, rows):
        source = project / f"input{n}.json"
        source.write_text(json.dumps(dict(name="key", examples=rows)))
        grant(source.name, "Build function from examples")
        work.work_once()
        assert current()["status"] == "verified", current()
        return current()
    first = build(1, [["A B", "a-b"], [" Foo ","foo"], ["CaR Test","car-test"]])
    second = build(2, [["REd Bed", "red-bed"], [" A ","a"], ["ED EN","ed-en"]])
    assert second["attempts"] == 1 < first["attempts"]
    assert second["method"] == first["method"]
    different = build(3, [["x", "X"], [" Ab ","AB"], ["pqr", "PQR"]])
    assert different["method"] != first["method"]


def test_scope_change_blocks_before_read(project):
    grant("owner.json", "Fix JSON")
    (project/"different.json").write_text("{}")
    with work.edit() as state:
        state["objectives"][0]["source"] = "different.json"
    work.work_once()
    assert current()["status"] == "blocked"
    assert not list(project.glob("PULSE-*"))


def test_folder_selection_does_not_grant_metadata_or_reads(project, monkeypatch):
    from agent.brain import life_project
    life.change("forget_project")
    monkeypatch.setattr(life_project, "check", lambda *_: pytest.fail("unrequested monitor"))
    life.change("select_project", value=str(project))
    work.project_if_due(int(time.time()) + 600)
    assert not work.read()["project"]["metadata"]
    assert not work.read().get("objectives")
    assert not life.presence()["watching"]


def test_restarted_watch_checks_changed_file_even_before_next_tick(project, monkeypatch):
    source = project/"task.json"
    source.write_text('[1,]')
    grant("task.json", "Fix JSON", repeat=True)
    work.work_once()
    original = current()
    source.write_text('[2,]')
    assert original["next"] > time.time()
    monkeypatch.setattr(life_objectives, "STARTED", original["checked"]+1)
    monkeypatch.setattr(time, "time", lambda: original["checked"]+2)
    work.work_once()
    assert current()["runs"] == 2
    assert json.loads((project/current()["output"]).read_text()) == [2]
    assert not life_objectives.due(work.read(), int(time.time()))
