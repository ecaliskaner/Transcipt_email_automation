# Turkish Profanity Monitor

This is a local Python automation that listens to microphone audio or processes an audio file, transcribes Turkish speech, optionally separates two speakers, and emails `efeskanerx16@gmail.com` when a configured Turkish curse word is detected.

Important: only record or monitor people when you have the right consent and permission to do so.

## Setup

1. Create and activate a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies.

```powershell
pip install -r requirements.txt
```

3. Copy the env template and fill in your email credentials.

```powershell
Copy-Item .env.example .env
```

For Gmail, use an app password, not your normal account password.

## Speaker Separation

Speaker separation uses `pyannote.audio` and needs a Hugging Face token. Add it to `.env` as `HUGGINGFACE_TOKEN`.

You also need to accept the model terms for:

- `pyannote/speaker-diarization-3.1`

If `HUGGINGFACE_TOKEN` is empty, the script still transcribes and sends alerts, but speaker names will show as `Unknown`.

## Run

This project is configured for accuracy-first STT on your NVIDIA GPU:

- `WHISPER_MODEL=large-v3`
- `DEVICE=cuda`
- `COMPUTE_TYPE=float16`
- `BEAM_SIZE=8`
- `BEAM_PATIENCE=1.2`
- `HALLUCINATION_SILENCE_THRESHOLD=1.0`
- `WHISPER_HOTWORDS`: vocabulary hints for important curse-word phrases

`large-v3` is slower than `large-v3-turbo`, but it is the better choice when the exact text matters most.

Uploaded audio files preserve prior-text context for better continuity. Live microphone chunks reset prior-text context to reduce repeated hallucinations during silence.

Uploaded voice files use a deeper accuracy-first decoding profile: beam size `10`, patience `2.0`, fallback temperatures `0.0`, `0.2`, and `0.4`, repetition penalty `1.2`, VAD, word timestamps, and previous-text context.

Before live monitoring, test that the GPU model loads:

```powershell
.\test_gpu_stt.ps1
```

Fast dry-run test without installing the audio dependencies:

```powershell
python profanity_monitor.py --text "bugun amk dedim"
```

Use `.env.test` if you want dry-run mode again. In dry-run mode, alert emails are printed to the console instead of sent.

For a real microphone and real email test, fill in `.env`:

```powershell
SMTP_USER=your_sender_email@gmail.com
SMTP_PASSWORD=your_app_password
ALERT_FROM=your_sender_email@gmail.com
DRY_RUN_EMAIL=false
```

Then send a real test email:

```powershell
.\test_real_email.ps1
```

Then record a microphone test:

```powershell
.\test_microphone.ps1 -Seconds 10
```

Test local AI correction:

```powershell
.\test_ai_correction.ps1
```

The app detects curse words on raw STT text first. After the dictation finishes, it sends the complete conversation to the local AI and writes the cleaned version to `conversation_transcript_corrected.txt`.

Test Turkish city-name correction:

```powershell
.\test_city_correction.ps1
```

The STT hotword prompt includes all 81 Turkish provinces. The AI correction prompt also receives the canonical province list and is instructed to preserve uncertain wording.

Optional local AI model upgrade:

```powershell
.\install_qwen25_7b.ps1
```

This downloads `qwen2.5:7b` (about 4.7 GB). After the download, set `OLLAMA_MODEL=qwen2.5:7b` in `.env`. Keep `llama3:latest` if you do not want another model download.

For the best local correction quality when latency is not important:

```powershell
.\install_qwen25_14b.ps1
```

This downloads `qwen2.5:14b` (about 9 GB) and updates `.env` automatically. AI correction runs once after the complete dictation is available. Raw STT and profanity alerts are still processed before AI correction.

Generate a conversation report:

```powershell
.\generate_report.ps1
```

The report is saved under `reports/` and includes detected curse words, raw transcript, and AI-corrected transcript.

Start the live monitor:

```powershell
.\start_live_monitor.ps1
```

Process a test file first:

```powershell
.\transcribe_voice_file.ps1 -File .\sample.wav -Report
```

You can use common audio formats supported by `faster-whisper`/FFmpeg, such as `.wav`, `.mp3`, `.m4a`, `.webm`, and `.ogg`.

Then run live:

```powershell
python profanity_monitor.py
```

The console prints the running transcript. When a curse word is detected, the script sends an email with the matched term, speaker label, spoken text, and recent conversation context.

The running transcript is also written to `conversation_transcript.txt` by default. Change `TRANSCRIPT_LOG` in `.env` if you want a different path.

## Customize

Edit `turkish_curse_words.txt` to change what triggers an alert. Keep one word or phrase per line.

Editable Turkey-specific glossaries live under `glossaries/`:

- `city_names.txt`: all 81 Turkish provinces.
- `district_names.txt`: common districts; add districts relevant to your recordings.
- `company_names.txt`: common company and brand names.
- `customer_names.txt`: starter names; only add personal data when permitted.
- `product_names.txt`: commonly mentioned products.
- `misheard_curse_variants.txt`: observed STT variants that should trigger alerts.

Use one term per line. Lines beginning with `#` are comments. Keep files in UTF-8.

The final AI correction receives the complete glossaries. Whisper receives only a short capped subset to avoid exhausting decoder context.

Useful `.env` settings:

- `ALERT_COOLDOWN_SECONDS`: prevents repeated emails too close together.
- `WHISPER_MODEL`: try `small`, `medium`, or `large-v3`.
- `DEVICE`: use `cuda` if you have a compatible NVIDIA GPU.
- `CHUNK_SECONDS`: longer chunks improve context but add delay.
