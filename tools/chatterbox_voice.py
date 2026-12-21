"""Local MLX speech with synthetic Kokoro reference voices only."""
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def ready():
    from tools.voice_assets import MODELS, model_ready
    return any(model_ready(key) for key in MODELS)


@lru_cache(maxsize=4)
def _reference(voice):
    from tools import kokoro_voice
    prompt = ("नमस्ते। मैं आपकी मदद के लिए तैयार हूँ। आज हम मिलकर कुछ नया सीखेंगे।"
              if voice.startswith("h") else
              "Hello, I am ready to help you today. Let's take a moment to plan our day together.")
    with tempfile.TemporaryDirectory(prefix="pulse-reference-") as folder:
        ref = Path(folder) / "voice.wav"
        kokoro_voice.synthesize(prompt, str(ref), {"kokoro_82m": {"voice": voice}})
        return ref.read_bytes()


def synthesize(text, output_path, config):
    from tools import qwen_asr
    from tools.speech_text import phrases
    from tools.tts_tool_delivery import _write_wav_bytes_as
    from tools.voice_assets import snapshot, status
    settings = config.get("chatterbox") or {}
    model = settings.get("model", "multilingual")
    voice = settings.get("voice", "hm_omega")
    if model not in ("multilingual", "turbo") or status(model, voice)["state"] != "ready":
        raise RuntimeError("Download the selected Chatterbox model and voice in Voice settings.")
    parts = list(phrases(text))
    if model == "turbo" and any(lang == "hi" for lang, _ in parts):
        raise ValueError("Choose Chatterbox Multilingual for Hindi.")
    with tempfile.TemporaryDirectory(prefix="pulse-chatterbox-") as folder:
        ref = Path(folder) / "reference.wav"
        wav = Path(folder) / "speech.wav"
        ref.write_bytes(_reference(voice))
        subprocess.run([qwen_asr._paths()[0], "-IB", Path(__file__).resolve(), snapshot(model), ref, wav],
                       input=json.dumps(parts), text=True, check=True, timeout=300,
                       env=dict(os.environ, HF_HUB_OFFLINE="1"), stdout=subprocess.DEVNULL)
        return _write_wav_bytes_as(wav.read_bytes(), output_path)


def render():
    import wave
    import mlx.core as mx
    import numpy as np
    from mlx_audio.tts import load
    model = load(sys.argv[1])
    with wave.open(sys.argv[2]) as source:
        ref = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
    with wave.open(sys.argv[3], "wb") as out:
        out.setparams((1, 2, model.sample_rate, 0, "NONE", ""))
        for lang, phrase in json.load(sys.stdin):
            for result in model.generate(text=phrase, ref_audio=mx.array(ref), lang_code=lang):
                audio = np.asarray(result.audio).reshape(-1)
                if not np.isfinite(audio).all() or not audio.size:
                    raise ValueError("Invalid speech")
                out.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        if not out.getnframes():
            raise ValueError("Empty speech")


if __name__ == "__main__":
    render()
