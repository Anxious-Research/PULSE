# Kokoro-82M on Mac

PULSE prefers Kokoro with the Hindi voice hf_alpha when it detects the Python 3.12 environment and cached model at startup and no provider is saved. Existing choices, including a custom command named kokoro, stay selected. Without the runtime and weights the default remains Edge, which uses a network service.

PULSE checks ~/.local/share/pulse-kokoro first and then tts/kokoro/venv in the PULSE home directory. Skip setup if you already have a working environment and weights.

## Automatic desktop setup

On Apple Silicon, the first desktop launch after install or update starts setup in the background. Leave PULSE open with internet access. The app uses uv to create an isolated Python 3.12 environment and downloads the public Kokoro model and Hindi voice from Hugging Face. Local Whisper Tiny downloads separately. These files are stored outside the app and reused on updates.

A saved provider takes priority. Selecting another voice provider skips Kokoro setup. Disabling STT or choosing a different transcription provider skips Whisper setup. Automatic setup respects security.allow_lazy_installs and HF_HUB_OFFLINE. If setup fails, the next launch retries. While Kokoro is downloading, the existing voice provider remains available.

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

Select local Whisper for microphone transcription. On Mac the default local model is tiny with automatic language detection. First use may require a download. For short Hindi phrases, try a Hindi language hint and a larger multilingual model if accuracy is poor. Microphone permission is separate from speech playback.
