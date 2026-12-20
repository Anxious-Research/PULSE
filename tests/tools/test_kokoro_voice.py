import pytest

from tools import kokoro_voice, transcription_tools, tts_tool


def test_mac_preference_requires_cached_voice_and_preserves_config(monkeypatch, tmp_path):
    from pulse_cli import config_defaults
    monkeypatch.setattr(config_defaults, "_MAC", True)
    monkeypatch.setattr(kokoro_voice, "interpreter", lambda: "/venv/bin/python")
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    assert config_defaults._speech_default() == "edge"
    root = tmp_path / "hub/models--hexgrad--Kokoro-82M"
    revision = "a" * 40
    (root / "refs").mkdir(parents=True)
    (root / "refs/main").write_text(revision)
    snapshot = root / "snapshots" / revision
    (snapshot / "voices").mkdir(parents=True)
    for item in ("config.json", "kokoro-v1_0.pth", "voices/hf_alpha.pt"):
        (snapshot / item).write_bytes(b"test")
    assert config_defaults._speech_default() == "kokoro_82m"
    custom = {"provider": "kokoro", "providers": {"kokoro": {"type": "command", "command": "my-command"}}}
    assert tts_tool._resolve_command_provider_config(tts_tool._get_provider(custom), custom)
    assert tts_tool._get_provider({"provider": "openai"}) == "openai"


def test_kokoro_refuses_file_voice_before_loading():
    with pytest.raises(ValueError):
        kokoro_voice.warm({"kokoro_82m": {"voice": "/tmp/sample.pt"}})


def test_missing_whisper_only_retries_for_active_local_input(monkeypatch):
    monkeypatch.setattr(transcription_tools, "_get_provider", lambda config: "none")
    resolve = transcription_tools._recording_provider
    assert resolve({"provider": "local", "enabled": True}) == "local"
    assert resolve({"provider": "local", "enabled": False}) == "none"
    assert resolve({"provider": "openai"}) == "none"
