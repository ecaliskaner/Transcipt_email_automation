from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel


def main() -> None:
    model = WhisperModel("models/faster-whisper-large-v3", device="cuda", compute_type="float16")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        audio_path = Path(tmp.name)

    try:
        sf.write(audio_path, np.zeros(16000, dtype=np.float32), 16000)
        segments, _ = model.transcribe(str(audio_path), language="tr", beam_size=1)
        list(segments)
        print("CUDA transcription smoke test passed")
    finally:
        audio_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
