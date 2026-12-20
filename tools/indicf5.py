"""Optional AI4Bharat IndicF5. Keep its Python 3.10 dependencies outside PULSE."""
from __future__ import annotations

import atexit
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import threading

REVISION = "fb652a96e508091045890dae5bb99fe511facbcf"
PYTHON = Path.home() / ".local/share/pulse-indicf5/bin/python"
_lock = threading.Lock()
_worker = None


def _serve():
    # The pipe carries only JSON. Model progress belongs on stderr.
    output = sys.stdout
    sys.stdout = sys.stderr
    import numpy as np
    import soundfile as sf
    from transformers import AutoModel

    model = AutoModel.from_pretrained("ai4bharat/IndicF5", revision=REVISION, trust_remote_code=True)
    for line in sys.stdin:
        try:
            text, sample, transcript, destination = json.loads(line)
            if text:
                audio = np.asarray(model(text, ref_audio_path=sample, ref_text=transcript)).squeeze()
                if audio.ndim != 1 or not audio.size or not np.isfinite(audio).all() or not audio.any():
                    raise ValueError("Invalid waveform")
                if audio.dtype == np.int16:
                    audio = audio.astype(np.float32) / 32768.0
                sf.write(destination, audio.astype(np.float32), 24000, subtype="PCM_16")
            print("ok", flush=True, file=output)
        except Exception:
            print("error", flush=True, file=output)


def available():
    return PYTHON.is_file() and os.access(PYTHON, os.X_OK)


def _stop():
    global _worker
    if _worker is not None:
        if _worker.poll() is None:
            _worker.kill()
        _worker.wait()
        _worker.stdin.close()
        _worker.stdout.close()
        _worker = None


def release():
    with _lock:
        active = _worker is not None
        _stop()
        return int(active)


def _request(payload):
    global _worker
    with _lock:
        if not available():
            raise RuntimeError("Install the optional IndicF5 environment. See docs/indicf5.md.")
        if _worker is None or _worker.poll() is not None:
            _stop()
            env = {k: os.environ[k] for k in ("HOME", "PATH", "HF_HOME", "TMPDIR", "LANG") if k in os.environ}
            env["HF_HUB_OFFLINE"] = "1"
            _worker = subprocess.Popen([str(PYTHON), "-I", str(Path(__file__).resolve())], env=env,
                                       cwd=PYTHON.parent.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True)
        try:
            _worker.stdin.write(json.dumps(payload) + "\n")
            _worker.stdin.flush()
            if not select.select([_worker.stdout], [], [], 120)[0] or _worker.stdout.readline().strip() != "ok":
                raise RuntimeError("IndicF5 failed. Check cached weights, dependencies and reference audio.")
        except Exception:
            _stop()
            raise


def warm():
    _request(["", "", "", ""])


def _generate_indicf5(text, output_path, tts_config):
    from tools.tts_tool_delivery import _section, _write_wav_bytes_as
    settings = _section(tts_config, "indicf5")
    sample = Path(str(settings.get("reference_audio") or "")).expanduser()
    transcript = str(settings.get("reference_text") or "").strip()
    if not sample.is_absolute() or not sample.is_file() or sample.suffix.lower() != ".wav" or not transcript:
        raise ValueError("Select an authorised reference WAV and its exact transcript in Voice settings.")
    from tools.transcription_tools import _read_block_error
    if _read_block_error(str(sample.resolve())):
        raise ValueError("Protected files cannot be used as voice references.")
    with tempfile.TemporaryDirectory(prefix="pulse-indic-") as tmp:
        destination = Path(tmp) / "voice.wav"
        _request([text, str(sample), transcript, str(destination)])
        return _write_wav_bytes_as(destination.read_bytes(), output_path)


if __name__ == "__main__":
    _serve()
else:
    atexit.register(release)
