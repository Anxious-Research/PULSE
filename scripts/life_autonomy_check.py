"""Gateway scheduler acceptance run with no Desktop, chat requests, or personal data."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def setup(home):
    sys.path.insert(0, str(ROOT))
    from agent.brain import life
    project = home / "Example"
    project.mkdir()
    life.change("enable")
    life.change("select_project", value=str(project))
    life.change("care", str(project.resolve()), json.dumps(["notes", "csv"]))
    if os.environ.get("LOCAL_MODEL"):
        life.change("follow", os.environ["LOCAL_MODEL"], "Help me prepare the Mac beta for testers.")


def run():
    with tempfile.TemporaryDirectory(prefix="pulse-autonomy-") as folder:
        home = Path(folder)
        profile = home / ".pulse"
        profile.mkdir()
        env = dict(HOME=folder, PULSE_HOME=str(profile), PATH=os.environ["PATH"],
                   PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                   LOCAL_MODEL=os.environ.get("PULSE_TEST_LOCAL_MODEL", ""))
        subprocess.run([sys.executable, __file__, "--setup"], cwd=ROOT, env=env, check=True, timeout=45)
        project = home / "Example"
        start = time.monotonic()
        with (home/"gateway.log").open("w+") as log:
            process = subprocess.Popen([sys.executable, __file__, "--worker"],
                                       cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            try:
                phase = 0
                tick = 0
                while time.monotonic() - start < 270 and process.poll() is None:
                    state = json.loads((profile/"life/work.json").read_text())
                    checked = state["care"]["checked"]
                    if checked <= tick:
                        time.sleep(1)
                        continue
                    tick = checked
                    results = [i for i in state.get("objectives", []) if i.get("verified")]
                    print("Elapsed", round(time.monotonic()-start, 1), "verified", len(results),
                          state["care"]["reason"], flush=True)
                    if phase == 0:
                        (project/"launch.md").write_text("- [ ] Confirm Intel test\n- [x] Sign release\n")
                        (project/"config.json").write_text('{"unsupported":true,}')
                        phase = 1
                    elif phase == 1 and results:
                        assert (project/results[0]["output"]).read_text() == "1\tConfirm Intel test\n"
                        (project/"sales.csv").write_text("name;count\nBlue;8\nBlue;8\n")
                        phase = 2
                    elif phase == 2 and len(results) == 2:
                        assert (project/results[0]["output"]).read_text() == "name,count\nBlue,8\n"
                        assert len(list(project.glob("PULSE-*"))) == 2
                        assert (project/"config.json").read_text() == '{"unsupported":true,}'
                        if env["LOCAL_MODEL"]:
                            assert any(i["kind"] == "focus" and i["status"] == "review" for i in state["items"])
                        print("VERIFIED · two new inputs, no messages, no unapproved output")
                        return
                    else:
                        # Inspection can race the separate publication checkpoint.
                        tick = 0
                        time.sleep(1)
                log.seek(0)
                raise RuntimeError(log.read()[-1000:])
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=60)


if __name__ == "__main__":
    if "--setup" in sys.argv or "--worker" in sys.argv:
        home = Path(os.environ["HOME"])
        if not home.name.startswith("pulse-autonomy-") or Path(os.environ["PULSE_HOME"]).parent != home:
            raise SystemExit("Disposable test profile required")
        if "--worker" in sys.argv:
            import threading
            sys.path.insert(0, str(ROOT))
            from cron.scheduler_provider import InProcessCronScheduler
            InProcessCronScheduler().start(threading.Event(), interval=60)
        else:
            setup(home)
    else:
        run()
