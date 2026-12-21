"""Private, offline MLX worker. Only its parent writes requests over stdin."""
import io
import json
from pathlib import Path
import sys

import av
import numpy as np
import onnxruntime as ort


def decode(path):
    frames = []
    resample = av.AudioResampler(format="flt", layout="mono", rate=16000)
    with av.open(io.BytesIO(Path(path).read_bytes()), options={"protocol_whitelist": "pipe"}) as stream:
        for frame in stream.decode(audio=0):
            frames.extend(out.to_ndarray().reshape(-1) for out in resample.resample(frame))
            if len(frames) > 40000:
                raise ValueError("Audio too long")
        frames.extend(out.to_ndarray().reshape(-1) for out in resample.resample(None))
    return np.concatenate(frames) if frames else np.empty(0, dtype=np.float32)


def detect(vad, samples):
    state = np.zeros((2, 1, 128), dtype=np.float32)
    padded = np.pad(samples, (64, 512))
    spans = []
    first = last = None
    voiced = 0
    for start in range(0, len(samples), 512):
        score, state = vad.run(None, {"input": padded[None, start:start+576],
                                      "state": state, "sr": np.array(16000, dtype=np.int64)})
        if score.item() > 0.65:
            # A new phrase can switch languages. Re-detect instead of
            # forcing the second phrase into the first phrase's script.
            if last is not None and start - last >= 6400:
                if voiced >= 5:
                    spans.append((first, last))
                voiced = 0
            if not voiced:
                first = start
            voiced += 1
            last = start + 512
    if voiced >= 5:
        spans.append((first, last))
    if not spans:
        return [], 0
    return [samples[max(0, a-3200):b+3200] for a, b in spans], max(0, len(samples)-spans[-1][1])//16


def transcribe(model, audio, limit):
    # Leave English and code-switching intact. Retry unexpected scripts once.
    def supported(text):
        return all(not c.isalpha() or c.isascii() or "ऀ" <= c <= "ॿ" for c in text)

    result = model.generate(audio, max_tokens=limit)
    languages = result.language or []
    if isinstance(languages, str):
        languages = [languages]
    if not supported(result.text) or any(
        lang and lang.lower() not in ("hindi", "english", "en", "hi") for lang in languages
    ):
        result = model.generate(audio, max_tokens=limit, language="Hindi")
    return result.text.strip() if supported(result.text) else ""


def serve():
    output = sys.stdout
    sys.stdout = sys.stderr
    from mlx_audio.stt import load
    import mlx.core as mx

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    asset = Path(sys.prefix) / "lib/python3.12/site-packages/silero_vad/data/silero_vad.onnx"
    vad = ort.InferenceSession(str(asset), options, providers=["CPUExecutionProvider"])
    model = load(sys.argv[1])
    for line in sys.stdin:
        try:
            path = json.loads(line)
            text, quiet = "", 0
            if path:
                phrases, quiet = detect(vad, decode(path))
                parts = []
                for speech in phrases:
                    parts.append(transcribe(model, mx.array(speech), min(4096, 48 + len(speech)//1200)))
                text = " ".join(parts).strip()
            print(json.dumps({"transcript": text, "silence_ms": quiet}), file=output, flush=True)
        except Exception as exc:
            print(json.dumps({"error": type(exc).__name__}), file=output, flush=True)


if __name__ == "__main__":
    serve()
