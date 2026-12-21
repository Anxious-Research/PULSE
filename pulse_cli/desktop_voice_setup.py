"""Background first-launch setup for the local Apple Silicon speech engines."""
import logging
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import threading

log = logging.getLogger(__name__)
_PACKAGES = ("kokoro==0.9.4", "misaki==0.9.4", "soundfile==0.14.0", "espeakng-loader==0.2.4")


def start():
    if sys.platform == "darwin" and platform.machine() == "arm64" and os.getenv("PULSE_DESKTOP") == "1":
        threading.Thread(target=_run, name="desktop-voice-setup", daemon=True).start()


def _run():
    import fcntl
    from pm.install import lazy_installs_allowed
    from pulse_constants import get_process_pulse_home
    from pulse_cli.config import load_config, read_raw_config

    try:
        if not lazy_installs_allowed() or os.getenv("HF_HUB_OFFLINE", "").lower() in ("1", "true", "yes"):
            return
        root = get_process_pulse_home()
        with (root / ".voice-setup.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            cfg = load_config()
            raw = read_raw_config()
            stt = cfg.get("stt") or {}
            tts = cfg.get("tts") or {}
            if stt.get("enabled", True) and stt.get("provider", "local") in ("local", "qwen3_asr") and not stt.get("use_gateway"):
                try:
                    from tools import qwen_asr
                    if qwen_asr.selected(stt):
                        qwen_asr.start_setup()
                    else:
                        _whisper((stt.get("local") or {}).get("model", "tiny"))
                except Exception:
                    log.warning("Local speech setup failed, will retry next launch", exc_info=True)
            saved = raw.get("tts") or {}
            if (tts.get("provider") in ("edge", "kokoro_82m") and not tts.get("use_gateway")
                    and saved.get("provider") in (None, "kokoro_82m")):
                _kokoro(root)
    except Exception:
        log.warning("Desktop voice setup failed, will retry next launch", exc_info=True)


def _whisper(model):
    if model != "tiny":
        return
    from tools import transcription_tools as stt
    if not stt._HAS_FASTER_WHISPER and not stt._try_lazy_install_stt():
        raise RuntimeError("Local Whisper runtime unavailable")
    from faster_whisper.utils import download_model
    try:
        snapshot = Path(download_model("tiny", local_files_only=True))
        if all((snapshot / name).is_file() for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")):
            return
    except OSError:
        pass
    download_model("tiny")


def _kokoro(root):
    from tools import kokoro_voice
    from pulse_cli import config

    if not kokoro_voice.ready():
        python = kokoro_voice.interpreter()
        if python:
            _weights(python)
        else:
            target = root / "tts/kokoro/venv"
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise RuntimeError("Preserving unrecognized Kokoro installation")
            uv = shutil.which("uv") or next(iter(sorted((root / "tools").glob("uv-*-darwin-arm64/uv"))), None)
            if not uv:
                raise RuntimeError("PULSE uv runtime missing")
            with tempfile.TemporaryDirectory(dir=target.parent) as folder:
                stage = Path(folder) / "venv"
                _exec(uv, "venv", "--relocatable", "--python", "3.12", stage)
                python = stage / "bin/python"
                _exec(uv, "pip", "install", "--python", python, *_PACKAGES)
                _weights(python)
                stage.rename(target)
    if not kokoro_voice.ready():
        raise RuntimeError("Kokoro cache incomplete")
    # Refresh merged defaults only. Saved and managed settings still win.
    with config._CONFIG_LOCK:
        config.DEFAULT_CONFIG["tts"]["provider"] = "kokoro_82m"
        config._LOAD_CONFIG_CACHE.clear()


def _exec(*args):
    subprocess.run(args, check=True, timeout=1200, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, cwd=Path.home())


def _weights(python):
    _exec(python, "-I", "-B", "-c", """
from huggingface_hub import snapshot_download
from kokoro import KPipeline
import soundfile
snapshot_download("hexgrad/Kokoro-82M", allow_patterns=["config.json", "kokoro-v1_0.pth", "voices/hf_alpha.pt"])
KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M", device="cpu").load_voice("hf_alpha")
""")
