"""Run a real foreground gateway on a temporary home, without messaging credentials."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def check():
    with tempfile.TemporaryDirectory(prefix="pulse-gateway-test-") as folder:
        home = Path(folder)
        profile = home / ".pulse"
        profile.mkdir()
        env = dict(HOME=folder, PULSE_HOME=str(profile), PATH=os.environ["PATH"],
                   PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PULSE_SOAK_HOME=folder)
        subprocess.run([sys.executable, "scripts/life_soak.py", "--grant"],
                       cwd=ROOT, check=True, env=env, timeout=45)
        project = home / "project"
        (project / "in.csv").write_text("code;value\nA;4\nA;4\n")
        start = time.monotonic()
        with (home / "gateway.log").open("w+") as log:
            process = subprocess.Popen([sys.executable, "-m", "pulse_cli.main", "gateway", "run"],
                                       cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT)
            try:
                while time.monotonic()-start < 100 and process.poll() is None:
                    work = json.loads((profile/"life/work.json").read_text())
                    item = work["objectives"][0]
                    if item["status"] == "watching":
                        assert (project/item["output"]).read_text() == "code,value\nA,4\n"
                        print("Gateway verified", item["evidence"], round(time.monotonic()-start, 2), "s")
                        return
                    time.sleep(0.5)
                log.seek(0)
                raise RuntimeError(log.read()[-1800:])
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=60)


if __name__ == "__main__":
    check()
