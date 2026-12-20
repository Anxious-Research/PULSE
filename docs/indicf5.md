# Mac Dictation and IndicF5

These are separate, optional speech providers. Selecting one leaves the other and your chat model alone. Use the standard voice conversation engine with a local Mac gateway. A realtime service that handles its own audio has a separate voice.

## Speech input

In Voice settings choose **Mac Dictation** for transcription. This uses Apple Dictation on macOS 26 or later with Xcode Command Line Tools. The first use compiles a helper and may download language assets. Leave the language empty for the Mac locale or specify a supported locale such as en-US. Microphone access is needed for live input. If your language is unavailable, switch back to the previous provider.

## Speech output

Use [AI4Bharat IndicF5](https://huggingface.co/ai4bharat/IndicF5) only with a voice you have explicit permission to use. Accept the model terms on Hugging Face. Keep voice samples outside version control. The worker runs pinned model code in a separate Python environment. Review upstream code before installing.

On the gateway Mac, with uv installed, prepare a separate runtime and download the model using your own account.

```sh
voice="$HOME/.local/share/pulse-indicf5"
uv venv --python 3.10 "$voice"
uv pip install --python "$voice/bin/python" 'git+https://github.com/AI4Bharat/IndicF5.git@13f7c4d627cc10111aea8fe9c0039462cacacdc7' 'transformers>=4.48,<5' soundfile
"$voice/bin/python" -c 'from huggingface_hub import login; login()'
"$voice/bin/python" -c 'from huggingface_hub import snapshot_download; snapshot_download("ai4bharat/IndicF5", revision="fb652a96e508091045890dae5bb99fe511facbcf")'
"$voice/bin/python" -c 'from transformers import AutoModel; AutoModel.from_pretrained("ai4bharat/IndicF5", revision="fb652a96e508091045890dae5bb99fe511facbcf", trust_remote_code=True)'
```

The last command checks compatibility and prepares model dependencies. PULSE runs the worker with Hugging Face offline mode enabled. If loading fails, keep the existing voice and resolve the setup error before switching.

Choose **AI4Bharat IndicF5** in Voice settings. Set the full path to an authorised WAV file and enter the exact words spoken in that recording. Test with a short Hindi sentence such as “नमस्ते, आज आप कैसे हैं?” Check the audio before using it for conversation. To undo, select your previous voice provider. No token or audio file belongs in this repository.
