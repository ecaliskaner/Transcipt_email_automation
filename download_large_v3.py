from __future__ import annotations

import os
import time

from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download


def main() -> None:
    print("HF_HUB_DISABLE_XET=" + str(os.getenv("HF_HUB_DISABLE_XET")), flush=True)
    print("Downloading Systran/faster-whisper-large-v3...", flush=True)

    for attempt in range(1, 11):
        try:
            print(f"Download attempt {attempt}/10", flush=True)
            path = snapshot_download(
                "Systran/faster-whisper-large-v3",
                token=os.getenv("HF_TOKEN"),
                local_dir="models/faster-whisper-large-v3",
                max_workers=1,
            )
            print("Downloaded to " + path, flush=True)
            print("Starting large-v3 CUDA load...", flush=True)
            WhisperModel(path, device="cuda", compute_type="float16")
            print("large-v3 CUDA model loaded successfully", flush=True)
            return
        except Exception as exc:
            print(f"Attempt {attempt} failed: {exc}", flush=True)
            if attempt == 10:
                raise
            print("Retrying in 15 seconds. The next attempt should resume partial downloads.", flush=True)
            time.sleep(15)


if __name__ == "__main__":
    main()
