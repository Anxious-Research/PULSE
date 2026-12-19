"""Real elapsed-time test of the gateway scheduler in a disposable profile.

Run with an isolated PULSE development Python. Defaults to seven days.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def grant():
    from agent.brain import life
    project = Path(os.environ["HOME"]) / "project"
    project.mkdir()
    life.change("enable")
    life.change("monitor", value=str(project))
    value = json.dumps(dict(goal="Deduplicate this export", source="in.csv", repeat=True))
    plan = life.change("preview_objective", value=value)
    life.change("delegate", plan["token"], value)


def worker(seconds, crash):
    from cron.scheduler_provider import InProcessCronScheduler
    from agent.brain import life_objectives
    if crash:
        publish = life_objectives._publish

        def interrupt(*args):
            publish(*args)
            os._exit(72)
        life_objectives._publish = interrupt
    stop = threading.Event()
    timer = threading.Timer(seconds, stop.set)
    timer.start()
    try:
        InProcessCronScheduler().start(stop, interval=min(60, max(2, seconds // 3)))
    finally:
        timer.cancel()
    print(json.dumps(dict(cpu_seconds=time.process_time(), maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


def run(seconds, period):
    with tempfile.TemporaryDirectory(prefix="life-soak-") as temp:
        home = Path(temp)
        profile = home / "profile"
        profile.mkdir()
        env = dict(PULSE_SOAK_HOME=temp, HOME=temp, PULSE_HOME=str(profile), PATH=os.environ["PATH"],
                   PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
        command = [sys.executable, str(Path(__file__).resolve())]
        subprocess.run(command + ["--grant"], env=env, check=True, timeout=60)
        project = home / "project"
        start = time.monotonic()
        count = 0
        expected = set()
        while time.monotonic() - start < seconds:
            # Each fresh worker must reconcile changed input at startup,
            # including restarts within the normal five-minute watch interval.
            index = min(count, 19) % 18
            data = f"a;b\n{index};ok\n{index};ok\n"
            (project / "in.csv").write_text(data)
            if count == 0:
                crash = subprocess.run(command + ["--worker", "20", "--crash"], env=env, timeout=55)
                if crash.returncode != 72:
                    raise RuntimeError("Failed to reach the intended interruption")
                first = next(project.glob("PULSE-*.csv")).stat().st_ino
            duration = max(3, min(period, int(seconds - (time.monotonic() - start))+1))
            subprocess.run(command + ["--worker", str(duration)], env=env, timeout=duration+60, check=True)
            item = json.loads((profile / "life/work.json").read_text())["objectives"][0]
            output = project / item["output"]
            if not count and first != output.stat().st_ino:
                raise RuntimeError("Output was recreated")
            if item["status"] not in ("verified", "watching") or output.read_text() != f"a,b\n{index},ok\n":
                raise RuntimeError(f"Unexpected verification at cycle {count}: {item}")
            expected.add(output.name)
            if set(p.name for p in project.glob("PULSE-*.csv")) != expected:
                raise RuntimeError("Extra output")
            from hashlib import sha256
            if sha256(output.read_bytes()).hexdigest() != item["output_hash"]:
                raise RuntimeError("Digest mismatch")
            if item["runs"] != min(count + 1, 20):
                raise RuntimeError("Unexpected duplicate or missed execution")
            count += 1
            print(json.dumps(dict(elapsed=time.monotonic()-start, restarts=count,
                                  files=len(expected), runs=item["runs"], status=item["status"])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=604800)
    parser.add_argument("--period", type=int, default=36000)
    parser.add_argument("--grant", action="store_true")
    parser.add_argument("--worker", type=int)
    parser.add_argument("--crash", action="store_true")
    args = parser.parse_args()
    if args.worker or args.grant:
        profile = Path(os.environ["PULSE_HOME"]).resolve()
        home = Path(os.environ["HOME"]).resolve()
        if not home.name.startswith(("pulse-e2e-", "life-soak-", "pulse-gateway-test-")) or profile.parent != home:
            raise SystemExit("The test worker requires a disposable temporary home")
    if args.grant or args.crash:
        if not os.environ.get("PULSE_SOAK_HOME") or os.environ.get("HOME") != os.environ["PULSE_SOAK_HOME"]:
            raise SystemExit("Fault injection requires the isolated harness")
    if args.grant:
        grant()
    elif args.worker:
        worker(args.worker, args.crash)
    else:
        run(args.seconds, args.period)
