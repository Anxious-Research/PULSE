import sys
from unittest.mock import Mock

import pytest

from pulse_cli import config, desktop_voice_setup as setup
from tools import kokoro_voice


@pytest.mark.skipif(sys.platform == "win32", reason="Mac setup uses flock")
@pytest.mark.parametrize("provider,expected", [(None, True), ("edge", False), ("kokoro", False), ("kokoro_82m", True)])
def test_setup_preserves_saved_voice(monkeypatch, tmp_path, provider, expected):
    monkeypatch.setattr("pulse_constants.get_process_pulse_home", lambda: tmp_path)
    monkeypatch.setattr("pm.install.lazy_installs_allowed", lambda: True)
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    raw = {"tts": {"provider": provider}} if provider else {}
    monkeypatch.setattr(config, "read_raw_config", lambda: raw)
    monkeypatch.setattr(config, "load_config", lambda: raw or {"tts": {"provider": "edge"}})
    whisper, kokoro = Mock(side_effect=OSError), Mock()
    monkeypatch.setattr(setup, "_whisper", whisper)
    monkeypatch.setattr(setup, "_kokoro", kokoro)
    setup._run()
    whisper.assert_called_once_with("tiny")
    assert kokoro.called is expected
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    setup._run()
    assert whisper.call_count == 1


def test_repeat_launch_reuses_runtime(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DEFAULT_CONFIG", {"tts": {"provider": "edge"}})
    monkeypatch.setattr(config, "_LOAD_CONFIG_CACHE", {"old": 1})
    monkeypatch.setattr(kokoro_voice, "ready", lambda: True)
    monkeypatch.setattr(setup, "_exec", lambda *args: pytest.fail("unexpected install"))
    setup._kokoro(tmp_path)
    assert config.DEFAULT_CONFIG["tts"]["provider"] == "kokoro_82m"
    assert not config._LOAD_CONFIG_CACHE


def test_failed_setup_never_publishes_partial_runtime(monkeypatch, tmp_path):
    monkeypatch.setattr(kokoro_voice, "ready", lambda: False)
    monkeypatch.setattr(kokoro_voice, "interpreter", lambda: None)
    monkeypatch.setattr(setup.shutil, "which", lambda name: "uv")
    monkeypatch.setattr(setup, "_exec", Mock(side_effect=OSError))
    with pytest.raises(OSError):
        setup._kokoro(tmp_path)
    assert not list((tmp_path / "tts/kokoro").iterdir())
