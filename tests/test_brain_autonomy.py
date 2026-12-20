"""Standing instructions always require a grant, never authority from a model reply."""
import json
import time

import pytest

from agent.brain import life, life_work as work, life_autonomy as auto
from pulse_constants import reset_pulse_home_override, set_pulse_home_override


@pytest.fixture
def project(tmp_path, monkeypatch):
    home = tmp_path/"profile"
    home.mkdir()
    token = set_pulse_home_override(home)
    monkeypatch.setattr(work, "_power_ok", lambda: True)
    root = tmp_path/"Oak"
    root.mkdir()
    try:
        life.change("enable")
        life.change("life_route", "custom:fixture", "Gateway")
        life.change("select_project", value=str(root))
        yield root
    finally:
        reset_pulse_home_override(token)


def care(root, *kinds):
    life.change("care", str(root.resolve()), json.dumps(kinds))


def test_discovery_no_implicit_authority_no_noop_copies(project):
    (project/"orders.csv").write_text("a,b\n1,2\n")
    (project/"notes.md").write_text("- [ ] Work\n- [x] Done\n")
    work.work_once()
    assert not work.read().get("objectives")
    care(project, "csv")
    work.work_once()
    assert not list(project.glob("PULSE-*"))
    (project/"sales.csv").write_text("a,b\n1,2\n1,2\n")
    auto.scan(int(time.time())+65)
    work.work_once()
    obj = work.read()["objectives"][0]
    assert obj["status"] == "verified", obj
    assert (project/obj["output"]).read_text() == "a,b\n1,2\n"
    auto.scan(int(time.time())+130)
    assert len(list(project.glob("PULSE-*"))) == 1
    assert not work.read()["calls"]


def test_notes_skip_code_links_and_completed_items(project):
    (project/"Readme.md").write_text("- [x] shipped\n~~~\n- [ ] example\n~~~\n* [ ] ask owner\n")
    (project/"link.md").symlink_to(project/"Readme.md")
    (project/".hidden.md").write_text("- [ ] private")
    care(project, "notes")
    work.work_once()
    assert work.read()["care"]["eligible"] == 1
    assert next(project.glob("PULSE-*")).read_text() == "5\task owner\n"


def test_stop_before_publication_and_forget(project):
    (project/"bad.json").write_text("[1,]")
    care(project, "json")
    auto.scan(int(time.time()))
    life.change("stop_care")
    work.work_once()
    assert work.read()["objectives"][0]["status"] == "stopped"
    assert not list(project.glob("PULSE-*"))
    care(project,"json")
    life.change("forget_project")
    assert "care" not in work.read()


def test_revision_changed_after_observation_never_runs_stale_task(project):
    src = project/"data.json"
    src.write_text("[1,]")
    care(project, "json")
    auto.scan(int(time.time()))
    src.write_text("[8,]")
    work.work_once()
    assert not list(project.glob("PULSE-*"))
    auto.scan(int(time.time())+70)
    work.work_once()
    assert next(project.glob("PULSE-*")).read_text() == "[8]"


def test_preference_reply_feedback_and_proactive_decision(project, monkeypatch):
    calls = []
    def model(model, prompt, method, **options):
        calls.append((json.loads(prompt), method, options))
        return ("Which release?", "csv")
    monkeypatch.setattr(work, "generate", model)
    care(project,"notes","csv")
    life.change("follow",work.MODELS[0],"Clean sales data before reading notes")
    work.work_once()
    assert work.read()["focus"]["priority"] == "csv"
    assert "context" not in life.snapshot()["work"]["items"][0]
    assert not life.presence()["alert"]
    life.change("alerts_on")
    first = life.presence()["alert"]["id"]
    life.change("remember_reply",first,"I prefer short reports")
    work.work_once()
    assert calls[1][0]["owner_reply"] == "I prefer short reports"
    assert "I prefer short reports" in calls[1][0]["preferences"]
    assert calls[1][0]["previous_message"] == "Which release?"
    assert calls[1][2]["choices"] == ["notes","csv"]
    with pytest.raises(ValueError):
        life.change("focus_reply",first,"Duplicate")
    (project/"a.md").write_text("- [ ] Launch")
    (project/"b.csv").write_text("a,b\n1,2\n1,2\n")
    auto.scan(int(time.time())+65)
    assert work.read()["objectives"][0]["source"] == "b.csv"
    life.change("missed",life.presence()["alert"]["id"])
    assert not work.read()["focus"].get("priority")
    life.change("stop_following")
    assert "focus" not in work.read()
    assert not work.read()["items"]


def test_unchanged_context_is_quiet_and_stop_cancels_inference(project, monkeypatch):
    life.change("follow",work.MODELS[0],"Keep release work moving")
    monkeypatch.setattr(work, "generate", lambda *a,**kw: ("One question", "default"))
    work.work_once()
    auto.reflect(int(time.time())+7200)
    assert len(work.read()["items"]) == 1
    life.change("focus_reply",work.read()["items"][0]["id"],"My answer")
    def stop(*a,**kw):
        life.change("stop_following")
        return "late", "default"
    monkeypatch.setattr(work,"generate",stop)
    work.work_once()
    assert not work.read()["items"]


def test_stale_heartbeat_and_pause(project):
    assert not life.presence()["heartbeat"]["fresh"]
    life.schedule_pass()
    beat = life.presence()["heartbeat"]
    assert beat["fresh"]
    assert not auto.tick_status(work.read(), beat, beat["tick"]+181)["fresh"]
    life.change("pause")
    assert life.presence() == {"enabled":False}


def test_focus_sees_checked_task_and_drops_pending_context_on_revoke(project):
    (project/"beta.md").write_text("- [ ] Find tester\n")
    care(project, "notes")
    work.work_once()
    life.change("follow", work.MODELS[0], "Help ship beta")
    auto.reflect(int(time.time()))
    evidence = json.loads(work.read()["items"][0]["context"])
    assert evidence["verified"][0]["open_task"] == "Find tester"
    life.change("forget_project")
    assert not work.read()["items"]
    auto.reflect(int(time.time()))
    assert not json.loads(work.read()["items"][0]["context"])["verified"]


def test_full_list_rolls_only_completed_automatic_work(project):
    (project/"index.md").write_text("- [ ] Find tester\n")
    care(project, "notes")
    with work.edit() as state:
        state["objectives"] = [
            dict(id=str(n), source=f"{n}.md", output=f"{n}.txt", after="", status="verified",
                 care=state["care"]["id"]) for n in range(20)
        ]
        state["objectives"][-1].pop("care")
        state["objectives"][-1]["after"] = "18"
        state["objectives"][-3]["status"] = "blocked"
    auto.scan(int(time.time()))
    tasks = work.read()["objectives"]
    assert len(tasks) == 20
    assert tasks[0]["source"] == "index.md"
    assert [i["id"] for i in tasks[-4:]] == ["15", "17", "18", "19"]


def test_daily_budget_does_not_drop_changes(project):
    (project/"index.md").write_text("- [ ] Find tester\n")
    care(project, "notes")
    now = int(time.time())
    with work.edit() as state:
        state["care_runs"] = [now] * auto.MAX_DAILY
    auto.scan(now)
    assert not work.read()["objectives"]
    auto.scan(now+86401)
    assert work.read()["objectives"][0]["source"] == "index.md"


def test_previous_profile_keeps_drafts_and_grants_no_new_authority(project):
    # Shape used by 2d801961 with a registered project and an existing draft.
    root = work.directory()
    old = {
        "items": [dict(id="old", text="release", kind="draft", status="review", output="Existing draft")],
        "watch": 0, "continuous": False, "model": work.MODELS[0], "log": [], "calls": [],
        "project": work.read()["project"],
    }
    (root/"work.json").write_text(json.dumps(old))
    (root/"reviews.json").write_text(json.dumps(dict(checked=int(time.time()), history=[])))
    (project/"sales.csv").write_text("name,price\na,5\na,5\n")
    life.schedule_pass()
    work.work_once()
    snapshot = life.snapshot()
    assert snapshot["heartbeat"]["fresh"]
    assert snapshot["work"]["items"] == old["items"]
    assert snapshot["work"]["project"] == old["project"]
    assert not any(snapshot["work"].get(k) for k in ("care", "focus", "alerts", "objectives"))
    assert not list(project.glob("PULSE-*"))


def test_category_conflict_keeps_owner_order_and_accepts_later_clarification(project, monkeypatch):
    care(project, "notes", "csv")
    life.change("follow", work.MODELS[0], "Track open tasks in my release notes")
    monkeypatch.setattr(work, "generate", lambda *args, **kwargs: ("Next step?", "csv"))
    work.work_once()
    assert not work.read()["focus"].get("priority")
    life.change("focus_reply", work.read()["items"][0]["id"], "Do CSV first today")
    work.work_once()
    assert work.read()["focus"]["priority"] == "csv"
    assert auto.checked_priority("python", ["notes", "csv"], {"focus": "Python first"}) == "default"


def test_arrival_does_not_unpause_or_expand_old_scope(project):
    life.change("arrive")
    assert work._allowed() and not work.read().get("care")
    life.change("pause")
    life.change("arrive")
    assert not work._allowed()


def test_home_project_discovers_nested_tests_learns_and_preserves_files(project, monkeypatch):
    prompts = []
    def advise(model, prompt, method, **options):
        prompts.append(json.loads(prompt))
        return "How about the next release?", "examples"
    monkeypatch.setattr(work, "generate", advise)
    (project/"tests").mkdir()
    path = project/"tests"/"test_titles.py"
    test = ('raise RuntimeError("do not execute")\n'
            'def test_title():\n'
            '    assert title(" A b ") == "a-b"\n'
            '    assert title("Coffee") == "coffee"\n'
            '    assert title("TEA pot") == "tea-pot"\n')
    path.write_text(test)
    (project/"README.md").write_text("# Tea shop")
    (project/"tests"/"secrets.json").write_text("[1,]")
    (project/"vendor").mkdir()
    (project/"vendor"/"a.json").write_text("[1,]")
    (project/"nested").symlink_to(project/"tests", target_is_directory=True)
    life.change("workspace", str(project))
    work.work_once()
    first = work.read()["objectives"][0]
    assert first["status"] == "verified" and first["attempts"] > 1
    assert first["source"] == "tests/test_titles.py"
    assert path.read_text() == test
    assert (project/first["output"]).read_text().startswith("def title(value)")
    assert prompts[0]["project"]["structure"] == ["README.md"]
    assert life.snapshot()["home"]["result"] == first["id"]
    assert life.presence()["notice"]
    life.change("missed", work.read()["items"][0]["id"])
    assert work.read()["care"]["feedback"]["examples"] == -1
    (project/"tests"/"test_second.py").write_text(test.replace("title", "slug"))
    auto.scan(int(time.time())+61)
    work.work_once()
    next_item = work.read()["objectives"][0]
    assert next_item["status"] == "verified" and next_item["attempts"] == 1
    auto.scan(int(time.time())+122)
    assert work.read()["care"]["eligible"] == 3
    assert len(list(project.glob("PULSE-*"))) == 2
    life.change("stop_care")
    assert not work.read().get("focus")
    (project/"tests"/"test_third.py").write_text(test)
    work.work_once()
    assert len(list(project.glob("PULSE-*"))) == 2


def test_clean_desktop_opens_with_question_and_no_file_authority(tmp_path):
    profile = tmp_path/"new"
    profile.mkdir()
    token = set_pulse_home_override(profile)
    try:
        life.change("arrive")
        life.change("arrive")
        assert work._allowed()
        assert len(work.read()["log"]) == 1
        assert not work.read().get("project")
        assert "?" in life.snapshot()["home"]["message"]
        assert not work.read()["calls"]
    finally:
        reset_pulse_home_override(token)


def test_chat_to_project_to_new_chat_same_verified_evidence(project, monkeypatch):
    from types import SimpleNamespace
    from agent.brain import session
    from agent.brain.life_workspace import awareness

    owner = SimpleNamespace(platform="desktop", provider="custom:fixture", model="example")
    with work.edit() as state:
        state["route"] = dict(provider=owner.provider, model=owner.model)
    ask = "Mere project ke sales files pe background mein kaam karte raho"
    life.change("conversation", value=ask)
    assert life.presence()["notice"]["folder"]
    assert "care" not in work.read()
    assert not list(project.glob("PULSE-*"))
    (project/"private-sales.csv").write_text("name,count\nBlue,2\nBlue,2\n")
    life.change("workspace", str(project))
    assert work.read()["focus"]["text"] == ask
    monkeypatch.setattr(work, "generate", lambda *a, **kw: ("Did the release go well?", "csv"))
    work.work_once()
    item = work.read()["objectives"][0]
    assert life.presence()["notice"]["result"] == item["id"]
    assert item["output"] in awareness(owner)
    other = SimpleNamespace(platform="desktop", provider="hosted")
    brief = awareness(other)
    assert '"verified_count": 1' in brief and ask not in brief and "private-sales" not in brief
    assert not awareness(SimpleNamespace(platform="telegram"))
    context = session.brain_turn_context(owner, "What work did you finish on my project?", settings=session.BrainSettings())
    assert item["output"] in context
    life.change("conversation", value="pause background work")
    life.change("arrive")
    assert not awareness(owner) and not work._allowed()


def test_chat_ignores_unrelated_and_negative_messages(project):
    for msg in ["Tell me a story", "Don't work on my project", "Mere project pe kaam mat karo"]:
        life.change("conversation", value=msg)
    assert not work.read().get("request")
    assert not work.read().get("focus")


def test_proactive_without_message_or_goal(tmp_path, monkeypatch):
    from agent.brain.life_workspace import review_signals
    token = set_pulse_home_override(tmp_path)
    try:
        monkeypatch.setattr(work, "_power_ok", lambda: True)
        calls = []
        def answer(model, prompt, method):
            calls.append(prompt)
            return "Your check is due tomorrow. Confirm a time."
        monkeypatch.setattr(work, "generate", answer)
        life.change("arrive")
        life.change("life_route", "custom:fixture", "Gateway")
        now = int(time.time())
        reminder = [dict(text="Release check", due=now+3000)]
        review_signals(now, [], [])
        work.work_once()
        assert not calls
        review_signals(now, reminder, [])
        work.work_once()
        review_signals(now+3700, reminder, [])
        work.work_once()
        assert len(calls) == 1 and "Release check" in calls[0]
        assert life.presence()["notice"]
        review_signals(now+3800, [], [])
        assert not life.presence()["notice"]
    finally:
        reset_pulse_home_override(token)


def test_upgrade_respects_old_watch_stop_and_keeps_chat_scope(project):
    life.change("unwatch")
    with work.edit() as state:
        state.pop("proactive", None)
    life.change("arrive")
    assert work.read()["proactive"] is False
    life.change("conversation", value="Keep working on my project")
    assert life.snapshot()["notice"]["folder"]
    assert "care" not in work.read()
    with work.edit() as state:
        state["request"]["at"] -= 86401
    assert not life.snapshot()["notice"]
    assert auto.checked_priority("notes", ["notes", "csv"],
                                 {"direction": "CSV first", "focus": "Sort my notes"}) == "default"


def test_verified_work_continues_inside_same_grant(project, monkeypatch):
    monkeypatch.setattr(work, "generate", lambda *a, **kw: ("Ready", "default"))
    for name in ("orders", "sales", "returns"):
        (project / (name + ".json")).write_text('{"n": 1,}')
    life.change("conversation", value="Keep working on my sales project")
    life.change("workspace", str(project))
    work.work_once()
    tasks = work.read()["objectives"]
    assert tasks[-1]["source"] == "sales.json"
    assert tasks[-1]["selection"] == "matches your current goal"
    assert len(tasks) == 3 and all(task["status"] == "verified" for task in tasks)
    assert all((project / task["source"]).read_text() == '{"n": 1,}' for task in tasks)
    life.change("pause")
    (project / "other.json").write_text('[1,]')
    work.work_once()
    assert len(work.read()["objectives"]) == 3


def test_decision_uses_only_current_project_history():
    from agent.brain.life_workspace import prioritize
    state = dict(care=dict(id="this", kinds=["csv", "json"]),
                 objectives=[dict(care="other", recipe="csv", verified=1, status="verified"),
                             dict(care="this", recipe="json", verified=1, status="verified")])
    changes = [("csv", "orders.csv", 1), ("json", "data.json", 2)]
    prioritize(changes, state, None)
    assert changes[0][0] == "json"
    state["focus"] = dict(direction="Prioritize orders")
    prioritize(changes, state, "json")
    assert changes[0][0] == "csv"
