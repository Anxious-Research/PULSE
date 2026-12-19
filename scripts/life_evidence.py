"""Reproduce memory and adaptation measurements in a new temporary profile."""
from __future__ import annotations

import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def seed():
    from agent.brain.session import get_write_vault
    from agent.brain.user_model import record_user_fact
    vault = get_write_vault()
    record_user_fact(vault, "I prefer reports in Spanish", evidence_id="session-one")
    vault.write_node("concept/shipyard", "Meridian launch relies on [[project/oak]].",
                     title="Shipyard", tags=["meridian"])
    vault.write_node("project/oak", "Require an independent accessibility audit.",
                     title="Oak launch", tags=["accessibility"])
    for i in range(2000):
        vault.write_node(f"concept/record-{i}", f"Operational note about dataset {i} and release {i%53}",
                         title=f"Record {i}", tags=[f"release{i%53}"])


def recall(corrected):
    from agent.brain.session import brain_turn_context, get_agent_index, get_agent_vault
    from agent.brain import life
    from agent.brain.recall import recall as search
    from types import SimpleNamespace
    agent = SimpleNamespace(_agent_config={})
    vault = get_agent_vault(agent)
    started = time.monotonic()
    index = get_agent_index(agent, vault)
    indexed = time.monotonic()
    hits = []
    for query in ("Meridian launch", "Shipyard", "Meridian dependencies"):
        ids = search(query, vault=vault, index=index, hops=2).node_ids()
        hits.append("project/oak" in ids)
    elapsed = time.monotonic()-indexed
    block = brain_turn_context(agent, "How do I prefer to receive reports?")
    if corrected:
        assert "Italian" in block and "Spanish" not in block, block[:400]
    else:
        assert "Spanish" in block
        fact = next(f for f in life.snapshot()["facts"] if "Spanish" in f["content"])
        life.change("correct", fact["id"], "I prefer reports in Italian")
    print(json.dumps(dict(corrected=corrected, related_hits=hits, cold_index_s=indexed-started,
                          mean_query_ms=1000*elapsed/3, peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))
    assert all(hits)


def evaluate():
    from agent.brain import life, life_work
    from agent.brain.life_recipes import transform
    folder = Path(os.environ["HOME"])/"project"
    folder.mkdir()
    life.change("enable")
    life.change("monitor", value=str(folder))
    runs = []
    for i, sep in enumerate((";", "|", "\t", ",", ";", "\t", "|", ",")):
        raw = f"product{sep}quantity\nitem-{i}{sep}{i+1}\nitem-{i}{sep}{i+1}\n".encode()
        control = transform("csv", raw, False)
        name = f"table{i}.csv"
        (folder/name).write_bytes(raw)
        value = json.dumps(dict(goal="Remove duplicate records", source=name))
        preview = life.change("preview_objective", value=value)
        life.change("delegate", preview["token"], value)
        life_work.work_once()
        item = life_work.read()["objectives"][0]
        assert item["status"] == "verified", item
        assert (folder/item["output"]).read_bytes() == control.data
        if i:
            runs.append((control.attempts, item["attempts"]))
    print(json.dumps(dict(held_out=len(runs), baseline_first_pass=sum(b==1 for b,_ in runs),
                          learned_first_pass=sum(a==1 for _,a in runs), outputs_equal=True)))
    assert sum(a for _,a in runs) < sum(b for b,_ in runs)
    counts = []
    for n, pairs in enumerate((
        [["A B", "a-b"], [" Hi ", "hi"], ["Test  CASE","test-case"]],
        [["Sky BLUE","sky-blue"], ["  Map ", "map"], ["New   Entry", "new-entry"]],
        [["mix","MIX"], [" sent ", "SENT"], [" job ", "JOB"]],
    )):
        source = folder / f"case{n}.json"
        source.write_text(json.dumps({"name":"key", "examples":pairs}))
        value = json.dumps(dict(goal="Build a Python text function", source=source.name))
        preview = life.change("preview_objective", value=value)
        life.change("delegate", preview["token"], value)
        life_work.work_once()
        item = life_work.read()["objectives"][0]
        assert item["status"] == "verified"
        counts.append(item["attempts"])
    assert counts[0] > counts[1] == 1 and counts[2] > 1
    print(json.dumps(dict(function_search_attempts=counts)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory(prefix="pulse-evidence-") as temp:
            home = Path(temp)/"profile"
            home.mkdir()
            env = dict(HOME=temp, PULSE_HOME=str(home), PATH=os.environ["PATH"],
                       PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PULSE_EVIDENCE_TEMP=temp)
            for phase in ("evaluate", "seed", "recall", "corrected"):
                subprocess.run([sys.executable, __file__, phase], check=True, env=env, timeout=180)
    elif os.environ.get("PULSE_EVIDENCE_TEMP") and os.environ["PULSE_HOME"] == str(Path(os.environ["PULSE_EVIDENCE_TEMP"])/"profile"):
        phase = sys.argv[1]
        if phase == "seed":
            seed()
        elif phase == "evaluate":
            evaluate()
        else:
            recall(phase == "corrected")
