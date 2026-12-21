from unittest.mock import Mock

import pytest
from tools import qwen_asr, stt_lease, transcription_tools as stt


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(qwen_asr.sys, "platform", "darwin")
    monkeypatch.setattr(qwen_asr.platform, "machine", lambda: "arm64")
    monkeypatch.setenv("PULSE_DESKTOP", "1")


def test_local_auto_and_explicit_choices(mac):
    assert stt._get_provider({}) == "qwen3_asr"
    assert stt._get_provider({"enabled": False}) == "none"
    assert not qwen_asr.selected({"provider": "openai"})
    assert not qwen_asr.selected({"local": {"model": "large-v3"}})
    assert stt._is_local_stt_provider("qwen3_asr", {})


def test_missing_engine_triggers_setup_on_mic_only(mac, monkeypatch):
    install = Mock()
    monkeypatch.setattr(qwen_asr, "start_setup", install)
    monkeypatch.setattr(qwen_asr, "ready", lambda: False)
    assert stt._get_provider({}) == "qwen3_asr"
    install.assert_not_called()
    assert stt_lease.warm_stt_provider({})["action"] == "preparing"
    install.assert_called_once_with()


def test_warm_reuses_engine(mac, monkeypatch):
    monkeypatch.setattr(qwen_asr, "ready", lambda: True)
    request = Mock()
    monkeypatch.setattr(qwen_asr, "request", request)
    assert stt_lease.warm_stt_provider({})["warmed"]
    request.assert_called_once_with()


def test_offline_setup_does_not_install(monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(qwen_asr, "ready", lambda: False)
    with pytest.raises(RuntimeError, match="requires downloads"):
        qwen_asr.setup()
