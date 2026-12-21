# Kokoro-82M on Mac

PULSE prefers Kokoro with the Hindi voice hf_alpha when it detects the Python 3.12 environment and cached model at startup and no provider is saved. Existing choices, including a custom command named kokoro, stay selected. Without the runtime and weights the default remains Edge, which uses a network service.

PULSE checks ~/.local/share/pulse-kokoro first and then tts/kokoro/venv in the PULSE home directory. Skip setup if you already have a working environment and weights.

## Automatic desktop setup

On Apple Silicon, the first desktop launch after install or update starts setup in the background. Leave PULSE open with internet access. The app uses uv to create an isolated Python 3.12 environment and downloads the public Kokoro model and Hindi voice from Hugging Face. Local Qwen3-ASR downloads separately for the default desktop voice conversation. These files are stored outside the app and reused on updates.

A saved provider takes priority. Selecting another voice provider skips Kokoro setup. Disabling STT or choosing a different transcription provider skips Qwen setup. Automatic setup respects security.allow_lazy_installs and HF_HUB_OFFLINE. If setup fails, the next launch retries. While Kokoro is downloading, the existing voice provider remains available.

## Switch local speech models

Open **Settings → Voice → Text to speech** and choose Kokoro or Chatterbox. Select a voice, choose **Download** if files are missing, then **Use now**. The previous selection stays active during a download. To change transcription, follow the same steps under **Speech to text**. Keep PULSE running until the download finishes. After an interrupted download, select the same option and retry.

- Kokoro offers Hindi male voices Omega and Psi and female voices Alpha and Beta. Hindi and English presets use separate Hindi and English pronunciation rules while retaining the selected speaker. For best results, write Hindi in Devanagari and English in Latin script. Common Roman Hindi phrases are recognized using a small dictionary, so ambiguous words can be misread.
- Chatterbox on Apple Silicon uses MLX. Multilingual v3 supports Hindi and English. Turbo 4-bit supports English only. The model downloads are about 2.71 GB and 415 MB respectively, plus a shared 495 MB speech tokenizer. The first installation also needs the MLX runtime and Kokoro. The speaker presets use synthetic Kokoro audio, without recording your voice. Generation runs locally in a separate process each time and can be slower than Kokoro.
- Qwen3-ASR targets Hindi and English. An unexpected script or detected language triggers one Hindi retry. Very short words may be missed by the noise filter. Choose a different transcription engine for other languages.

## Manual setup with uv

Run these commands in Terminal with network access and a new environment directory.

```sh
voice="$HOME/.local/share/pulse-kokoro"
uv venv --python 3.12 "$voice" &&
uv pip install --python "$voice/bin/python" 'kokoro==0.9.4' 'misaki==0.9.4' 'soundfile==0.14.0' 'espeakng-loader==0.2.4' &&
"$voice/bin/python" -c 'from huggingface_hub import snapshot_download; snapshot_download("hexgrad/Kokoro-82M", allow_patterns=["config.json","kokoro-v1_0.pth","voices/hf_alpha.pt"])'
```

Restart PULSE. Select Kokoro-82M in voice settings to replace a saved provider. The built-in provider ID is `kokoro_82m`. Its worker reuses the CPU model between replies and produces 24 kHz WAV. Other voices require their own cached weights and may need additional language packages.

## Speech input

On Apple Silicon Desktop, automatic STT and the legacy local Tiny default use Qwen3-ASR 0.6B (4-bit MLX) and Silero VAD. No language selection or speech API key is required. The microphone uses the existing macOS desktop capture path with echo cancellation and noise suppression. Allow microphone access when prompted.

The first setup needs internet for the isolated Python runtime and about 708 MB of model weights. The local speech worker stays loaded across turns. A missing runtime triggers another setup attempt on microphone activation. Existing explicit remote providers, macOS Dictation and larger local Whisper selections are preserved. The connected chat gateway receives the final submitted text.

In local conversation mode, provisional text comes from rolling WebM snapshots. Only the final transcript is submitted. Silence ends a turn and the existing interruption setting controls speaking over a reply. Preview decoding is skipped when busy. Older backends and unsupported formats keep final transcription. Test with a short English phrase, a Hindi phrase, a mixed-language project request, silence, and a spoken interruption during playback.
