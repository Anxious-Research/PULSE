"""Local Mac speech service. Keep MLX off the gateway interpreter."""
import atexit
import json
import os
from pathlib import Path
import platform
import select
import shutil
import subprocess
import sys
import threading
import time

from pulse_constants import get_process_pulse_home

REVISION = "313d850181767edf09f00a9c289becca70e58cd0"
_DEPENDENCIES = {
    "mlx-audio": "mlx_audio", "mlx": "mlx", "av": "av", "transformers": "transformers",
    "numpy": "numpy", "onnxruntime": "onnxruntime", "silero-vad": "silero_vad/data/silero_vad.onnx",
}
_lock = threading.Lock()
_worker = None
_retry_after = 0.0


def selected(cfg):
    return (sys.platform == "darwin" and platform.machine() == "arm64"
            and os.getenv("PULSE_DESKTOP") == "1" and not cfg.get("use_gateway")
            and (cfg.get("provider") == "qwen3_asr" or (
                cfg.get("provider", "local") == "local"
                and (cfg.get("local") or {}).get("model", "tiny") in ("tiny", "qwen3_asr"))))


def _paths():
    root = get_process_pulse_home() / "stt/qwen3-asr"
    return root / "venv/bin/python", root / REVISION


def _missing(python):
    site = python.parents[1] / "lib/python3.12/site-packages"
    return {name for name, file in _DEPENDENCIES.items() if not (site / file).exists()}


def ready():
    python, model = _paths()
    try:
        if (model / "model.safetensors").stat().st_size != 708236945:
            return False
    except OSError:
        return False
    return (python.is_file() and not _missing(python)
            and all((model / name).is_file() for name in (
            "config.json", "vocab.json", "tokenizer_config.json", "merges.txt",
            "preprocessor_config.json", "model.safetensors")))


def setup(*, runtime_only=False):
    global _retry_after
    from pm.install import lazy_installs_allowed
    if ready():
        return
    if not lazy_installs_allowed() or os.getenv("HF_HUB_OFFLINE", "").lower() in ("1", "yes", "true"):
        raise RuntimeError("Local speech setup requires downloads")
    import fcntl

    python, model = _paths()
    root = model.parent
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".setup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if ready():
            return
        if time.monotonic() < _retry_after:
            raise RuntimeError("Retrying speech setup later")
        _retry_after = time.monotonic() + 60
        uv = shutil.which("uv") or next((get_process_pulse_home() / "tools").glob("uv-*-darwin-arm64/uv"), None)
        if not uv:
            raise RuntimeError("Missing uv")

        def run(*args):
            subprocess.run(args, check=True, timeout=1200, cwd=root, stdin=subprocess.DEVNULL)

        missing = _missing(python) if python.is_file() else set()
        if not python.is_file():
            run(uv, "venv", "--allow-existing", "--python", "3.12", python.parents[1])
        repair = [arg for name in sorted(missing - {"silero-vad"}) for arg in ("--reinstall-package", name)]
        run(uv, "pip", "install", "--python", python, *repair,
            "mlx-audio==0.6.9", "onnxruntime==1.32.0", "av==19.0.2")
        run(uv, "pip", "install", "--python", python, "--no-deps",
            *(["--reinstall"] if "silero-vad" in missing else []), "silero-vad==6.2.0")
        if runtime_only or ready():
            _retry_after = 0
            return
        weights = model / "model.safetensors"
        if weights.is_file() and weights.stat().st_size != 708236945:
            weights.replace(model / "model.safetensors.incomplete")
        run(python, "-I", "-c", """
import sys
from huggingface_hub import snapshot_download
snapshot_download('mlx-community/Qwen3-ASR-0.6B-4bit', revision=sys.argv[1],
                  local_dir=sys.argv[2], allow_patterns=['*.json', '*.txt', '*.safetensors'])
""", REVISION, model)
        if not ready():
            raise RuntimeError("Incomplete speech model")
        _retry_after = 0


def _close():
    global _worker
    if _worker is not None:
        try:
            _worker.stdin.close()
            _worker.wait(timeout=2)
        except (BrokenPipeError, subprocess.TimeoutExpired):
            _worker.kill()
            _worker.wait()
        _worker.stdout.close()
        _worker = None


atexit.register(_close)


def request(path=None):
    global _worker
    if not ready():
        raise RuntimeError("Local speech is still being set up")
    with _lock:
        if not _worker or _worker.poll() is not None:
            _close()
            python, model = _paths()
            env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "TMPDIR") if k in os.environ}
            env.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
            _worker = subprocess.Popen([python, "-I", "-B", Path(__file__).with_name("qwen_asr_worker.py"), model],
                                       env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            _worker.stdin.write(json.dumps(str(Path(path).resolve()) if path else None) + "\n")
            _worker.stdin.flush()
            if not select.select([_worker.stdout], [], [], 90)[0]:
                raise TimeoutError("Speech worker timed out")
            reply = json.loads(_worker.stdout.readline())
        except Exception:
            _close()
            raise
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return dict(reply, success=True, provider="qwen3_asr")


_setup_lock = threading.Lock()
_setup_state = "pending"


def status():
    return "ready" if ready() else _setup_state


def start_setup():
    global _setup_state
    if ready() or not _setup_lock.acquire(blocking=False):
        return
    if time.monotonic() < _retry_after:
        _setup_lock.release()
        return
    _setup_state = "preparing"

    def install():
        global _setup_state
        try:
            setup()
        except BlockingIOError:
            pass  # A launch-time installer already owns the lock.
        except Exception as exc:
            _setup_state = "failed"
            import logging
            logging.getLogger(__name__).warning("Speech setup unavailable (%s)", type(exc).__name__)

        finally:
            if _setup_state == "preparing":
                _setup_state = "pending"
            _setup_lock.release()

    threading.Thread(target=install, name="qwen-setup", daemon=True).start()
