"""Kokoro-82M on CPU. One private subprocess per gateway, with no socket or PID files."""
from __future__ import annotations

import atexit
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import threading

_lock = threading.Lock()
_worker = None


def interpreter():
    from pulse_constants import get_process_pulse_home
    home = Path.home()
    for root in (home / ".local/share/pulse-kokoro", get_process_pulse_home() / "tts/kokoro/venv"):
        python = root / "bin/python"
        if python.is_file() and os.access(python, os.X_OK) and (root / "lib/python3.12/site-packages/kokoro").is_dir():
            return python
    return None


def ready():
    """Passive probe. Never install packages or fetch weights on startup."""
    if not interpreter():
        return False
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface")
    repo = home / "hub/models--hexgrad--Kokoro-82M"
    try:
        revision = (repo / "refs/main").read_text().strip()
        if not re.fullmatch("[0-9a-f]{40}", revision):
            return False
        snapshot = repo / "snapshots" / revision
        return all((snapshot / name).is_file() for name in (
            "config.json", "kokoro-v1_0.pth", "voices/hf_alpha.pt"))
    except OSError:
        return False


def _serve():
    output = sys.stdout
    sys.stdout = sys.stderr
    import numpy as np
    import soundfile
    from kokoro import KPipeline

    from misaki.espeak import EspeakG2P
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from speech_text import phrases
    pipeline = None
    language = None
    for line in sys.stdin:
        try:
            text, voice, speed, path = json.loads(line)
            code = "h" if voice[0] in "abh" else voice[0]
            if language != code:
                pipeline = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M", device="cpu")
                language = code
            if text:
                parts = []
                if code == "h":
                    english = EspeakG2P("en-gb" if voice[0] in "bh" else "en-us")
                    sounds = " ".join((pipeline.g2p if lang == "hi" else english)(part)[0]
                                      for lang, part in phrases(text))
                    import textwrap
                    chunks = (result for chunk in textwrap.wrap(sounds, width=490)
                              for result in pipeline.generate_from_tokens(chunk, voice=voice, speed=speed))
                else:
                    chunks = pipeline(text, voice=voice, speed=speed)
                for _, _, audio in chunks:
                    if audio is None:
                        continue
                    if parts:
                        parts.append(np.zeros(2880, dtype=np.float32))
                    parts.append(audio.detach().cpu().numpy().reshape(-1))
                wave = np.concatenate(parts)
                peak = np.max(np.abs(wave))
                if not np.isfinite(peak) or peak == 0:
                    raise ValueError("No usable audio")
                soundfile.write(path, wave / max(1, peak / 0.98), 24000, subtype="PCM_16")
            else:
                pipeline.load_voice(voice)
            print("ok", file=output, flush=True)
        except Exception:
            print("error", file=output, flush=True)


def _close():
    global _worker
    if _worker is None:
        return 0
    if _worker.poll() is None:
        _worker.kill()
    _worker.wait()
    _worker.stdin.close()
    _worker.stdout.close()
    _worker = None
    return 1


def release():
    with _lock:
        return _close()


def _request(config, text="", path=""):
    global _worker
    settings = config.get("kokoro_82m") or {}
    voice = str(settings.get("voice") or "hf_alpha")
    if not re.fullmatch(r"[abefhip][fm]_[a-z0-9_]{1,40}", voice):
        raise ValueError("Choose a Kokoro voice ID such as hf_alpha.")
    speed = float(config.get("speed") or 1.0)
    if not 0.25 <= speed <= 4:
        raise ValueError("Invalid Kokoro speech rate")
    with _lock:
        if _worker is None or _worker.poll() is not None:
            _close()
            python = interpreter()
            if not python:
                raise RuntimeError("Set up Kokoro-82M first. See docs/kokoro.md.")
            env = {k: os.environ[k] for k in ("HOME", "PATH", "HF_HOME", "TMPDIR", "LANG") if k in os.environ}
            env.update(HF_HUB_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
            _worker = subprocess.Popen([str(python), "-I", "-B", str(Path(__file__).resolve())],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       text=True, cwd=python.parent.parent, env=env)
        try:
            _worker.stdin.write(json.dumps([text, voice, speed, path]) + "\n")
            _worker.stdin.flush()
            if not select.select([_worker.stdout], [], [], 120)[0] or _worker.stdout.readline().strip() != "ok":
                raise RuntimeError("Kokoro could not load the voice or generate speech. Check docs/kokoro.md.")
        except Exception:
            _close()
            raise


def warm(config):
    _request(config)


def synthesize(text, output_path, config):
    from tools.tts_tool_delivery import _write_wav_bytes_as
    with tempfile.TemporaryDirectory(prefix="pulse-kokoro-") as folder:
        wav = Path(folder) / "reply.wav"
        _request(config, text, str(wav))
        return _write_wav_bytes_as(wav.read_bytes(), output_path)


if __name__ == "__main__":
    _serve()
else:
    atexit.register(release)
