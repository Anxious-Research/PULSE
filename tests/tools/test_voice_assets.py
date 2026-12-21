from unittest.mock import Mock

import pytest

from tools import voice_assets as assets
from tools.speech_text import phrases


def test_code_switch():
    assert list(phrases("aaj meeting ka time kya hai?")) == [
        ("hi", "आज"), ("en", "meeting"), ("hi", "का"), ("en", "time"), ("hi", "क्या है?")]
    assert list(phrases("Open the band page")) == [("en", "Open the band page")]
    assert list(phrases("नमस्ते GitHub")) == [("hi", "नमस्ते"), ("en", "GitHub")]


@pytest.mark.parametrize("model,voice", [("../x", "hf_alpha"), ("kokoro", "../file")])
def test_reject_unknown_assets(model, voice):
    with pytest.raises(ValueError):
        assets.status(model, voice, True)


def test_missing_preset_does_not_download_on_read(monkeypatch):
    install = Mock()
    monkeypatch.setattr(assets, "download", install)
    monkeypatch.setattr(assets, "model_ready", lambda _: True)
    monkeypatch.setattr(assets, "voice_ready", lambda v: v == "hm_omega")
    assert assets.status("kokoro", "hm_psi") == dict(model=True, voice=False, state="missing")
    assert assets.status("kokoro", "hm_omega")["state"] == "ready"
    install.assert_not_called()


def test_turbo_rejects_hindi_before_generating(monkeypatch, tmp_path):
    from tools import chatterbox_voice
    monkeypatch.setattr(assets, "status", lambda *args: {"state": "ready"})
    with pytest.raises(ValueError, match="Multilingual"):
        chatterbox_voice.synthesize("नमस्ते", str(tmp_path / "out.wav"), {"chatterbox": {"model": "turbo"}})


def test_reference_is_synthetic_and_cached(monkeypatch):
    from pathlib import Path
    from tools import chatterbox_voice, kokoro_voice

    synth = Mock(side_effect=lambda text, path, cfg: Path(path).write_bytes(b"synthetic"))
    monkeypatch.setattr(kokoro_voice, "synthesize", synth)
    chatterbox_voice._reference.cache_clear()
    try:
        assert chatterbox_voice._reference("hm_omega") == b"synthetic"
        assert chatterbox_voice._reference("hm_omega") == b"synthetic"
        synth.assert_called_once()
    finally:
        chatterbox_voice._reference.cache_clear()
