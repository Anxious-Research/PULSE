"""Allowlisted local voice assets. Probes never initiate downloads."""
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading

from tools import kokoro_voice, qwen_asr

VOICES = """hf_alpha hf_beta hm_omega hm_psi af_alloy af_aoede af_bella af_heart af_jessica
af_kore af_nicole af_nova af_river af_sarah af_sky am_adam am_echo am_eric am_fenrir
am_liam am_michael am_onyx am_puck am_santa bf_alice bf_emma bf_isabella bf_lily
bm_daniel bm_fable bm_george bm_lewis ef_dora em_alex em_santa ff_siwis if_sara
im_nicola pf_dora pm_alex pm_santa""".split()
MODELS = {
    "multilingual": ("chatterbox-multilingual-v3", "03565773edd72e949572557597af8063bb49a18a",
                     2711113780, "config.json tokenizer.json Cangjie5_TC.json"),
    "turbo": ("chatterbox-turbo-4bit", "c63817725071d7b5269c7b558772d6e8cbf59cec",
              414992166, "config.json merges.txt vocab.json added_tokens.json conds.safetensors "
              "model.safetensors.index.json special_tokens_map.json tokenizer_config.json"),
}
TOKENIZER_BYTES = 494868984
WHISPER = ("tiny", "base", "small", "medium", "large-v3")
_jobs = {}
_lock = threading.Lock()
_install = threading.Lock()


def hub():
    return Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface") / "hub"


def snapshot(model):
    repo, revision, *_ = MODELS[model]
    return hub() / f"models--mlx-community--{repo}/snapshots" / revision


def tokenizer_ready():
    root = hub() / "models--mlx-community--S3TokenizerV2"
    try:
        rev = (root / "refs/main").read_text().strip()
        return (len(rev) == 40 and rev.isalnum()
                and (root / "snapshots" / rev / "model.safetensors").stat().st_size == TOKENIZER_BYTES)
    except OSError:
        return False


def model_ready(model):
    if model in WHISPER:
        try:
            from faster_whisper.utils import download_model
            path = Path(download_model(model, local_files_only=True))
            return all((path / name).is_file() for name in ("config.json", "model.bin", "tokenizer.json"))
        except Exception:
            return False
    if model == "qwen":
        return qwen_asr.ready()
    if model == "kokoro":
        return kokoro_voice.ready()
    folder = snapshot(model)
    python = qwen_asr._paths()[0]
    try:
        return (tokenizer_ready() and python.is_file() and not qwen_asr._missing(python)
                and (folder / "model.safetensors").stat().st_size == MODELS[model][2]
                and all((folder / name).is_file() for name in MODELS[model][3].split()))
    except OSError:
        return False


def voice_ready(voice):
    root = hub() / "models--hexgrad--Kokoro-82M"
    try:
        rev = (root / "refs/main").read_text().strip()
        return len(rev) == 40 and rev.isalnum() and (root / "snapshots" / rev / "voices" / f"{voice}.pt").is_file()
    except OSError:
        return False


def download(model, voice):
    from pm.install import lazy_installs_allowed
    from pulse_cli.desktop_voice_setup import _kokoro, _exec
    from pulse_constants import get_process_pulse_home
    if not lazy_installs_allowed() or os.getenv("HF_HUB_OFFLINE", "").lower() in ("1", "yes", "true"):
        raise RuntimeError("Downloads disabled")
    if model in WHISPER:
        from tools import transcription_tools as stt
        if not stt._HAS_FASTER_WHISPER and not stt._try_lazy_install_stt():
            raise RuntimeError("Whisper unavailable")
        from faster_whisper.utils import download_model
        download_model(model)
        return
    if model == "qwen":
        qwen_asr.setup()
        return
    if not kokoro_voice.ready():
        _kokoro(get_process_pulse_home())
    if not voice_ready(voice):
        _exec(kokoro_voice.interpreter(), "-I", "-c",
              "import sys; from huggingface_hub import hf_hub_download; "
              "hf_hub_download('hexgrad/Kokoro-82M', 'voices/'+sys.argv[1]+'.pt')", voice)
    if model in MODELS and not model_ready(model):
        python = qwen_asr._paths()[0]
        if not python.is_file() or qwen_asr._missing(python):
            qwen_asr.setup(runtime_only=True)
        if not tokenizer_ready():
            _exec(python, "-I", "-c",
                  "from huggingface_hub import snapshot_download; "
                  "snapshot_download('mlx-community/S3TokenizerV2', allow_patterns=['*.json','*.safetensors'])")
        repo, rev, *_ = MODELS[model]
        _exec(python, "-I", "-c",
              "import sys; from huggingface_hub import snapshot_download; "
              "snapshot_download(sys.argv[1], revision=sys.argv[2], "
              "allow_patterns=['*.json','*.safetensors','*.txt'])", "mlx-community/" + repo, rev)


def _partial(root, size):
    try:
        return min(size, max((p.stat().st_size for p in root.glob("*.incomplete")), default=0))
    except OSError:  # HF atomically renames completed downloads
        return 0


def _progress(model):
    if model in MODELS:
        folder = snapshot(model)
        size = MODELS[model][2]
        tokenizer = hub() / "models--mlx-community--S3TokenizerV2/blobs"
        total = size + TOKENIZER_BYTES
        done = TOKENIZER_BYTES if tokenizer_ready() else _partial(tokenizer, TOKENIZER_BYTES)
        done += size if (folder / "model.safetensors").is_file() else _partial(folder.parents[1] / "blobs", size)
    elif model == "qwen":
        folder = qwen_asr._paths()[1]
        total = 708236945
        done = _partial(folder / ".cache/huggingface/download", total)
    else:
        return {}
    return dict(downloaded=done, total=total)


def status(model, voice, start=False):
    if model not in (*MODELS, *WHISPER, "kokoro", "qwen") or voice not in VOICES:
        raise ValueError("Unknown speech asset")
    if model in (*WHISPER, "qwen"):
        voice = "hf_alpha"
    key = (model, voice)

    def preset_ready():
        return model in (*WHISPER, "qwen") or (
            voice_ready(voice) and (model == "kokoro" or kokoro_voice.ready()))

    supported = model in (*WHISPER, "kokoro") or (sys.platform == "darwin" and platform.machine() == "arm64")

    def run():
        try:
            with _install:
                download(model, voice)
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Speech download failed")
        finally:
            with _lock:
                if model_ready(model) and preset_ready():
                    _jobs.pop(key, None)
                else:
                    _jobs[key] = "failed"

    with _lock:
        weights = model_ready(model)
        preset = preset_ready()
        state = _jobs.get(key, "missing")
        if weights and preset:
            state = "ready"
        elif not supported:
            state = "unsupported"
        elif model == "qwen" and qwen_asr.status() == "preparing":
            state = "downloading"
        elif start and state != "downloading":
            _jobs[key] = state = "downloading"
            threading.Thread(target=run, daemon=True).start()
        progress = _progress(model) if not weights else {}
        return dict(state=state, model=weights, voice=preset, **progress)
