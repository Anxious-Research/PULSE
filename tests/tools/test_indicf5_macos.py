import json
from pathlib import Path
import wave

from tools import indicf5, transcription_tools, tts_tool


def test_indicf5_wav_delivery_and_missing_reference(monkeypatch, tmp_path):
    sample = tmp_path / "sample.wav"
    with wave.open(str(sample), "wb") as audio:
        audio.setparams((1, 2, 24000, 0, "NONE", ""))
        audio.writeframes(b"\x04\x10" * 2400)
    settings = {"provider": "indicf5", "indicf5": {}}
    monkeypatch.setattr(tts_tool, "_load_tts_config", lambda: settings)
    monkeypatch.setattr(tts_tool, "_indicf5_available", lambda: True)
    monkeypatch.setattr(tts_tool, "_session_platform", lambda: ("desktop", False))
    calls = []

    def synthesize(payload):
        text, path, transcript, destination = payload
        calls.append((text, path, transcript))
        Path(destination).write_bytes(sample.read_bytes())

    monkeypatch.setattr(indicf5, "_request", synthesize)
    out = tmp_path / "out.wav"
    assert not json.loads(tts_tool.text_to_speech_tool("नमस्ते", str(out)))["success"]
    assert not calls
    settings["indicf5"].update(reference_audio=str(sample), reference_text="reference")
    result = json.loads(tts_tool.text_to_speech_tool("नमस्ते", str(out)))
    assert result["success"], result
    assert calls == [("नमस्ते", str(sample), "reference")]
    assert out.read_bytes() == sample.read_bytes()


def test_macos_dispatch_is_local_and_honours_locale(monkeypatch):
    cfg = {"provider": "macos", "enabled": True, "macos": {"language": "hi-IN"}}
    assert transcription_tools._get_provider(cfg) == "macos"
    assert transcription_tools._is_local_stt_provider("macos", cfg)
    monkeypatch.setattr(transcription_tools, "_transcribe_macos", lambda *args, **kw: kw)
    assert transcription_tools._dispatch_stt_provider("sample.wav", "macos", cfg)["language"] == "hi-IN"


def test_optional_worker_warms_and_releases(monkeypatch):
    from tools import tts_tool_lifecycle as lifecycle
    calls = []
    monkeypatch.setattr(indicf5, "_request", calls.append)
    assert lifecycle.warm_tts_provider({"provider": "indicf5"})["warmed"]
    assert calls == [["", "", "", ""]]
    assert lifecycle.release_tts_provider("indicf5") == {"released": 0}
