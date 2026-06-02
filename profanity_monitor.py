from __future__ import annotations

import argparse
import os
import queue
import re
import smtplib
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable
from urllib import request as urlrequest
from urllib.error import URLError

TURKISH_PROVINCES = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya",
    "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik",
    "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli",
    "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep",
    "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul", "İzmir",
    "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kilis", "Kırıkkale",
    "Kırklareli", "Kırşehir", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa", "Mardin",
    "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya",
    "Samsun", "Şanlıurfa", "Siirt", "Sinop", "Şırnak", "Sivas", "Tekirdağ", "Tokat", "Trabzon",
    "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
]


@dataclass(frozen=True)
class Settings:
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    alert_to: str
    alert_from: str
    dry_run_email: bool
    alert_cooldown_seconds: int
    curse_word_file: Path
    glossary_dir: Path
    transcript_log: Path
    corrected_transcript_log: Path
    enable_ai_correction: bool
    ollama_url: str
    ollama_model: str
    whisper_model: str
    language: str
    device: str
    compute_type: str
    beam_size: int
    beam_patience: float
    hallucination_silence_threshold: float
    whisper_hotwords: str
    sample_rate: int
    chunk_seconds: int
    overlap_seconds: int
    huggingface_token: str | None
    diarization_model: str


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str
    speaker: str = "Unknown"


def load_settings() -> Settings:
    load_env_file()
    alert_from = os.getenv("ALERT_FROM") or os.getenv("SMTP_USER", "")
    dry_run_email = parse_bool(os.getenv("DRY_RUN_EMAIL", "false"))
    return Settings(
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com") if dry_run_email else require_env("SMTP_HOST"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=os.getenv("SMTP_USER", "dry-run@example.com") if dry_run_email else require_env("SMTP_USER"),
        smtp_password=os.getenv("SMTP_PASSWORD", "") if dry_run_email else require_env("SMTP_PASSWORD"),
        alert_to=os.getenv("ALERT_TO", "efeskanerx16@gmail.com"),
        alert_from=alert_from,
        dry_run_email=dry_run_email,
        alert_cooldown_seconds=int(os.getenv("ALERT_COOLDOWN_SECONDS", "60")),
        curse_word_file=Path(os.getenv("CURSE_WORD_FILE", "turkish_curse_words.txt")),
        glossary_dir=Path(os.getenv("GLOSSARY_DIR", "glossaries")),
        transcript_log=Path(os.getenv("TRANSCRIPT_LOG", "conversation_transcript.txt")),
        corrected_transcript_log=Path(
            os.getenv("CORRECTED_TRANSCRIPT_LOG", "conversation_transcript_corrected.txt")
        ),
        enable_ai_correction=parse_bool(os.getenv("ENABLE_AI_CORRECTION", "false")),
        ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1"),
        whisper_model=os.getenv("WHISPER_MODEL", "medium"),
        language=os.getenv("LANGUAGE", "tr"),
        device=os.getenv("DEVICE", "cpu"),
        compute_type=os.getenv("COMPUTE_TYPE", "int8"),
        beam_size=int(os.getenv("BEAM_SIZE", "5")),
        beam_patience=float(os.getenv("BEAM_PATIENCE", "1.0")),
        hallucination_silence_threshold=float(os.getenv("HALLUCINATION_SILENCE_THRESHOLD", "1.0")),
        whisper_hotwords=os.getenv("WHISPER_HOTWORDS", ""),
        sample_rate=int(os.getenv("SAMPLE_RATE", "16000")),
        chunk_seconds=int(os.getenv("CHUNK_SECONDS", "20")),
        overlap_seconds=int(os.getenv("OVERLAP_SECONDS", "2")),
        huggingface_token=os.getenv("HUGGINGFACE_TOKEN") or None,
        diarization_model=os.getenv("DIARIZATION_MODEL", "pyannote/speaker-diarization-3.1"),
    )


def assert_email_ready(settings: Settings) -> None:
    missing = []
    if not settings.smtp_host:
        missing.append("SMTP_HOST")
    if not settings.smtp_user or settings.smtp_user == "your_sender_email@gmail.com":
        missing.append("SMTP_USER")
    if not settings.smtp_password or settings.smtp_password == "your_app_password":
        missing.append("SMTP_PASSWORD")
    if not settings.alert_from or settings.alert_from == "your_sender_email@gmail.com":
        missing.append("ALERT_FROM")

    if missing and not settings.dry_run_email:
        names = ", ".join(missing)
        raise RuntimeError(f"Real email is enabled, but these .env values still need to be set: {names}")


def parse_bool(value: str) -> bool:
    return value.strip().casefold() in {"1", "true", "yes", "y", "on"}


def load_env_file(path: Path = Path(".env")) -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            name, value = stripped.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))
    else:
        load_dotenv(path)


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def normalize_turkish(text: str) -> str:
    lowered = text.casefold().translate(str.maketrans({
        "ı": "i",
        "ğ": "g",
        "ü": "u",
        "ş": "s",
        "ö": "o",
        "ç": "c",
    }))
    stripped = "".join(
        character for character in unicodedata.normalize("NFKD", lowered)
        if not unicodedata.combining(character)
    )
    return re.sub(r"\s+", " ", stripped)


def load_curse_patterns(path: Path) -> list[re.Pattern[str]]:
    terms = []
    for line in path.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        if term and not term.startswith("#"):
            terms.append(normalize_turkish(term))

    patterns = compile_term_patterns(terms)
    patterns.extend(load_builtin_curse_patterns())
    return patterns


def compile_term_patterns(terms: Iterable[str]) -> list[re.Pattern[str]]:
    patterns = []
    for term in sorted({normalize_turkish(term) for term in terms}, key=len, reverse=True):
        escaped = re.escape(term).replace(r"\ ", r"\s+")
        patterns.append(re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE))
    return patterns


def load_glossary(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def load_glossaries(settings: Settings) -> dict[str, list[str]]:
    names = [
        "city_names",
        "district_names",
        "company_names",
        "customer_names",
        "product_names",
        "misheard_curse_variants",
    ]
    return {
        name: load_glossary(settings.glossary_dir / f"{name}.txt")
        for name in names
    }


def load_builtin_curse_patterns() -> list[re.Pattern[str]]:
    return [
        re.compile(r"(?<!\w)sik\w*(?!\w)", re.IGNORECASE),
        re.compile(r"(?<!\w)amin(?:a|i|iza)?\s*(?:koy\w*|koyayim)?(?!\w)", re.IGNORECASE),
        re.compile(r"(?<!\w)orospu\w*(?!\w)", re.IGNORECASE),
        re.compile(r"(?<!\w)pic\w*(?!\w)", re.IGNORECASE),
        re.compile(r"(?<!\w)got\w*(?!\w)", re.IGNORECASE),
    ]


def detect_curse_words(text: str, patterns: Iterable[re.Pattern[str]]) -> list[str]:
    normalized = normalize_turkish(text)
    return sorted({match.group(0) for pattern in patterns for match in pattern.finditer(normalized)})


class EmailAlerter:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.last_sent_at = 0.0

    def send(self, matches: list[str], segment: TranscriptSegment, conversation: list[TranscriptSegment]) -> None:
        now = time.time()
        if now - self.last_sent_at < self.settings.alert_cooldown_seconds:
            return

        message = EmailMessage()
        message["Subject"] = "Turkish curse word detected"
        message["From"] = self.settings.alert_from
        message["To"] = self.settings.alert_to
        message.set_content(
            "\n".join(
                [
                    "A Turkish curse word was detected.",
                    "",
                    f"Matched term(s): {', '.join(matches)}",
                    f"Speaker: {segment.speaker}",
                    f"Time: {segment.start:.1f}s - {segment.end:.1f}s",
                    f"Text: {segment.text.strip()}",
                    "",
                    "Recent conversation:",
                    format_conversation(conversation[-10:]),
                ]
            )
        )

        if self.settings.dry_run_email:
            print("\nDRY RUN EMAIL\n-------------", flush=True)
            print(message, flush=True)
            self.last_sent_at = now
            return

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port) as smtp:
            smtp.starttls()
            smtp.login(self.settings.smtp_user, self.settings.smtp_password)
            smtp.send_message(message)
        self.last_sent_at = now


def send_startup_test_email(settings: Settings) -> None:
    segment = TranscriptSegment(start=0.0, end=0.0, text="Startup test email", speaker="System")
    EmailAlerter(settings).send(["test"], segment, [segment])


AI_CORRECTION_SYSTEM_PROMPT = """You correct Turkish speech-to-text transcripts.

Rules:
- Preserve the speaker's meaning exactly.
- Do not remove, soften, censor, or replace profanity.
- Do not paraphrase or add new meaning.
- Keep the same words unless there is an obvious transcription/orthography error.
- Fix Turkish characters, punctuation, capitalization, and spacing.
- Keep names, numbers, emails, and technical words as close to the original as possible.
- Convert dictated punctuation commands like "nokta", "virgül", and "yeni satır" into punctuation only when they are clearly commands.
- Return only the corrected transcript text, with no explanation.

Example:
Input: bugun turkce karakterleri olmayan bir test cumlesi soyledim nokta
Output: Bugün Türkçe karakterleri olmayan bir test cümlesi söyledim."""


AI_CORRECTION_SYSTEM_PROMPT_V2 = """You correct Turkish speech-to-text transcripts.

Rules:
- Preserve the speaker's meaning exactly.
- Do not remove, soften, censor, or replace profanity.
- Do not paraphrase or add new meaning.
- Keep the same words unless there is an obvious transcription or spelling error.
- Fix Turkish characters, punctuation, capitalization, and spacing when confident.
- Keep names, numbers, emails, and technical words as close to the original as possible.
- Correct Turkish province names only when the spoken word is clearly intended to be a province.
- If uncertain, preserve the original wording instead of guessing.
- Convert dictated punctuation commands like "nokta", "virgul", and "yeni satir" only when they are clearly commands.
- Return only the corrected transcript text, with no explanation.

Canonical Turkish province names:
{province_names}"""


def correct_text_with_ollama(text: str, settings: Settings) -> str:
    if not settings.enable_ai_correction or not text.strip():
        return text

    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "options": {
            "temperature": 0,
            "top_p": 0.1,
        },
        "messages": [
            {
                "role": "system",
                "content": AI_CORRECTION_SYSTEM_PROMPT_V2.format(
                    province_names=", ".join(TURKISH_PROVINCES),
                ),
            },
            {"role": "user", "content": f"Input: {text}\nOutput:"},
        ],
    }
    body = json_dumps(payload).encode("utf-8")
    req = urlrequest.Request(
        f"{settings.ollama_url}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlrequest.urlopen(req, timeout=120) as response:
            data = json_loads(response.read().decode("utf-8"))
            return data["message"]["content"].strip() or text
    except (KeyError, TimeoutError, URLError, OSError) as exc:
        print(f"AI correction skipped: {exc}", flush=True)
        return text


FINAL_CORRECTION_SYSTEM_PROMPT = """You are a strict Turkish transcript editor.

Correct the complete conversation transcript after speech recognition.

Rules:
- Preserve meaning exactly. Do not summarize, paraphrase, censor, soften, or invent information.
- Preserve profanity exactly as written in the raw transcript.
- Correct Turkish letters, spelling, punctuation, capitalization, and obvious speech-recognition errors.
- Use surrounding conversation context to resolve words only when confident.
- Correct Turkish province names and suffixes when clearly intended.
- Preserve timestamps and speaker labels exactly.
- Keep one transcript row per input row.
- Return only the corrected transcript rows, with no explanation.

Canonical Turkish province names:
{province_names}"""


def correct_conversation_with_ollama(segments: list[TranscriptSegment], settings: Settings) -> str:
    raw_conversation = format_conversation(segments)
    if not settings.enable_ai_correction or not raw_conversation.strip():
        return raw_conversation
    glossaries = load_glossaries(settings)

    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "options": {
            "temperature": 0,
            "top_p": 0.1,
        },
        "messages": [
            {
                "role": "system",
                "content": FINAL_CORRECTION_SYSTEM_PROMPT.format(
                    province_names=", ".join(glossaries["city_names"] or TURKISH_PROVINCES),
                ) + format_glossaries_for_ai(glossaries),
            },
            {"role": "user", "content": raw_conversation},
        ],
    }
    body = json_dumps(payload).encode("utf-8")
    req = urlrequest.Request(
        f"{settings.ollama_url}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        print("Running final whole-conversation AI correction...", flush=True)
        with urlrequest.urlopen(req, timeout=600) as response:
            data = json_loads(response.read().decode("utf-8"))
            corrected = data["message"]["content"].strip()
            return corrected or raw_conversation
    except (KeyError, TimeoutError, URLError, OSError) as exc:
        print(f"Final AI correction skipped: {exc}", flush=True)
        return raw_conversation


def json_dumps(value: object) -> str:
    import json

    return json.dumps(value, ensure_ascii=False)


def json_loads(value: str) -> dict:
    import json

    return json.loads(value)


def format_conversation(segments: Iterable[TranscriptSegment]) -> str:
    return "\n".join(
        f"[{segment.start:07.2f}-{segment.end:07.2f}] {segment.speaker}: {segment.text.strip()}"
        for segment in segments
    )


class ProfanityMonitor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = None
        self.diarizer = self._load_diarizer()
        self.patterns = load_curse_patterns(settings.curse_word_file)
        self.patterns.extend(
            compile_term_patterns(
                load_glossary(settings.glossary_dir / "misheard_curse_variants.txt")
            )
        )
        self.alerter = EmailAlerter(settings)
        self.conversation: list[TranscriptSegment] = []
        self.settings.transcript_log.write_text("", encoding="utf-8")
        self.settings.corrected_transcript_log.write_text("", encoding="utf-8")

    def _get_model(self):
        if self.model is None:
            from faster_whisper import WhisperModel

            model_name_or_path = self.settings.whisper_model
            local_model_path = Path("models") / "faster-whisper-large-v3"
            if self.settings.whisper_model == "large-v3" and local_model_path.exists():
                model_name_or_path = str(local_model_path)

            print(
                f"Loading STT model {model_name_or_path} "
                f"on {self.settings.device} with {self.settings.compute_type}...",
                flush=True,
            )
            self.model = WhisperModel(
                model_name_or_path,
                device=self.settings.device,
                compute_type=self.settings.compute_type,
            )
            print("STT model loaded.", flush=True)
        return self.model

    def _load_diarizer(self):
        if not self.settings.huggingface_token:
            return None

        from pyannote.audio import Pipeline

        return Pipeline.from_pretrained(
            self.settings.diarization_model,
            use_auth_token=self.settings.huggingface_token,
        )

    def process_text(self, text: str) -> TranscriptSegment:
        segment = TranscriptSegment(start=0.0, end=0.0, text=text, speaker="Test speaker")
        self._handle_segment(segment)
        return segment

    def process_file(
        self,
        audio_path: Path,
        offset_seconds: float = 0.0,
        preserve_context: bool = True,
    ) -> list[TranscriptSegment]:
        accuracy_first = preserve_context
        transcribe_options = {
            "language": self.settings.language,
            "beam_size": 10 if accuracy_first else self.settings.beam_size,
            "patience": 2.0 if accuracy_first else self.settings.beam_patience,
            "vad_filter": True,
            "vad_parameters": {
                "min_silence_duration_ms": 700,
                "speech_pad_ms": 200,
            },
            "word_timestamps": True,
            "condition_on_previous_text": preserve_context,
            "temperature": [0.0, 0.2, 0.4] if accuracy_first else 0,
            "repetition_penalty": 1.2 if accuracy_first else 1.1,
            "compression_ratio_threshold": 2.2,
            "log_prob_threshold": -0.8,
            "no_speech_threshold": 0.65,
            "hallucination_silence_threshold": self.settings.hallucination_silence_threshold,
            "hotwords": build_whisper_hotwords(self.settings) or None,
        }
        segments, _ = self._get_model().transcribe(str(audio_path), **transcribe_options)
        try:
            segments = list(segments)
        except ValueError as exc:
            if "maximum decoding length" not in str(exc) or not transcribe_options["hotwords"]:
                raise
            print("Whisper hotword prompt was too long. Retrying without hotwords.", flush=True)
            transcribe_options["hotwords"] = None
            segments, _ = self._get_model().transcribe(str(audio_path), **transcribe_options)
            segments = list(segments)
        transcript_segments = [
            TranscriptSegment(
                start=float(segment.start) + offset_seconds,
                end=float(segment.end) + offset_seconds,
                text=segment.text,
            )
            for segment in segments
            if is_useful_segment(segment.text)
        ]

        if self.diarizer:
            transcript_segments = self.assign_speakers(audio_path, transcript_segments, offset_seconds)

        for segment in transcript_segments:
            self._handle_segment(segment)
        return transcript_segments

    def assign_speakers(
        self,
        audio_path: Path,
        segments: list[TranscriptSegment],
        offset_seconds: float,
    ) -> list[TranscriptSegment]:
        diarization = self.diarizer(str(audio_path), num_speakers=2)
        speaker_turns = [
            (float(turn.start) + offset_seconds, float(turn.end) + offset_seconds, speaker)
            for turn, _, speaker in diarization.itertracks(yield_label=True)
        ]

        assigned = []
        for segment in segments:
            speaker = best_speaker_for_segment(segment, speaker_turns)
            assigned.append(
                TranscriptSegment(
                    start=segment.start,
                    end=segment.end,
                    text=segment.text,
                    speaker=speaker,
                )
            )
        return assigned

    def _handle_segment(self, segment: TranscriptSegment) -> None:
        if self._is_recent_duplicate(segment):
            return

        self.conversation.append(segment)
        matches = detect_curse_words(segment.text, self.patterns)
        line = format_conversation([segment])
        print("RAW " + line, flush=True)
        with self.settings.transcript_log.open("a", encoding="utf-8") as log:
            log.write(line + "\n")
        if matches:
            print(f"Detected curse word(s): {', '.join(matches)}", flush=True)
            self.alerter.send(matches, segment, self.conversation)

    def finalize_conversation(self) -> None:
        corrected = correct_conversation_with_ollama(self.conversation, self.settings)
        self.settings.corrected_transcript_log.write_text(
            corrected + ("\n" if corrected else ""),
            encoding="utf-8",
        )
        if corrected:
            print("\nAI-CORRECTED CONVERSATION\n-------------------------", flush=True)
            print(corrected, flush=True)

    def _is_recent_duplicate(self, segment: TranscriptSegment) -> bool:
        normalized = normalize_turkish(segment.text)
        if not normalized:
            return True
        for previous in self.conversation[-8:]:
            previous_text = normalize_turkish(previous.text)
            if normalized == previous_text:
                return True
            if len(normalized) > 12 and (normalized in previous_text or previous_text in normalized):
                return True
        return False

    def listen(self) -> None:
        import numpy as np
        import sounddevice as sd
        import soundfile as sf

        self._get_model()
        audio_queue: queue.Queue[np.ndarray] = queue.Queue()
        chunk_frames = self.settings.sample_rate * self.settings.chunk_seconds
        overlap_frames = self.settings.sample_rate * self.settings.overlap_seconds

        def callback(indata, frames, time_info, status) -> None:
            if status:
                print(status, flush=True)
            audio_queue.put(indata.copy().reshape(-1))

        print("Listening. Press Ctrl+C to stop.", flush=True)
        buffer = np.empty(0, dtype=np.float32)
        chunk_start_seconds = 0.0
        try:
            with sd.InputStream(
                channels=1,
                samplerate=self.settings.sample_rate,
                dtype="float32",
                callback=callback,
            ):
                while True:
                    buffer = np.concatenate([buffer, audio_queue.get()])
                    if len(buffer) < chunk_frames:
                        continue

                    chunk = buffer[:chunk_frames]
                    buffer = buffer[max(0, chunk_frames - overlap_frames):]
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                        temp_path = Path(tmp.name)
                    try:
                        sf.write(temp_path, chunk, self.settings.sample_rate)
                        self.process_file(temp_path, offset_seconds=chunk_start_seconds, preserve_context=False)
                    finally:
                        temp_path.unlink(missing_ok=True)
                    chunk_start_seconds += self.settings.chunk_seconds - self.settings.overlap_seconds
        except KeyboardInterrupt:
            print("\nStopping live monitor.", flush=True)
            self.finalize_conversation()

    def microphone_test(self, seconds: int) -> list[TranscriptSegment]:
        import sounddevice as sd
        import soundfile as sf

        frames = self.settings.sample_rate * seconds
        print(f"Recording microphone for {seconds} seconds...", flush=True)
        audio = sd.rec(frames, samplerate=self.settings.sample_rate, channels=1, dtype="float32")
        sd.wait()

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            sf.write(temp_path, audio, self.settings.sample_rate)
            print("Recording complete. Transcribing now...", flush=True)
            return self.process_file(temp_path)
        finally:
            temp_path.unlink(missing_ok=True)


def best_speaker_for_segment(segment: TranscriptSegment, speaker_turns: list[tuple[float, float, str]]) -> str:
    overlaps: dict[str, float] = {}
    for start, end, speaker in speaker_turns:
        overlap = max(0.0, min(segment.end, end) - max(segment.start, start))
        if overlap > 0:
            overlaps[speaker] = overlaps.get(speaker, 0.0) + overlap
    if not overlaps:
        return "Unknown"
    return max(overlaps, key=overlaps.get)


def is_useful_segment(text: str) -> bool:
    normalized = normalize_turkish(text)
    if len(normalized) < 2:
        return False
    hallucinations = {
        "abone olmayi unutmayin",
        "izlediginiz icin tesekkurler",
        "altyazi m k",
        "altyazi ekleyen",
    }
    return normalized not in hallucinations


def build_whisper_hotwords(settings: Settings) -> str:
    # Whisper has a limited decoder context. Keep STT hints compact and leave
    # the complete glossaries to the final AI correction pass.
    glossaries = load_glossaries(settings)
    compact_terms = (
        glossaries["misheard_curse_variants"][:20]
        + glossaries["company_names"][:10]
        + glossaries["product_names"][:10]
    )
    hotwords = " ".join([settings.whisper_hotwords.strip(), *compact_terms]).strip()
    return hotwords[:500]


def format_glossaries_for_ai(glossaries: dict[str, list[str]]) -> str:
    labels = {
        "city_names": "Cities",
        "district_names": "Districts",
        "company_names": "Companies and brands",
        "customer_names": "Customer names",
        "product_names": "Products",
        "misheard_curse_variants": "Commonly misheard profanity variants",
    }
    blocks = []
    for key, label in labels.items():
        terms = glossaries.get(key, [])
        if terms:
            blocks.append(f"{label}: {', '.join(terms)}")
    return "\n\nEditable glossary hints:\n" + "\n".join(blocks)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcribe two-speaker Turkish audio and email on profanity.")
    parser.add_argument("--file", type=Path, help="Process an existing audio file instead of live microphone input.")
    parser.add_argument("--report", action="store_true", help="Generate an HTML report after processing a text/audio input.")
    parser.add_argument("--text", help="Process plain text for a fast detection/email test.")
    parser.add_argument("--mic-test", type=int, metavar="SECONDS", help="Record the microphone briefly, then transcribe it.")
    parser.add_argument("--send-test-email", action="store_true", help="Send a real startup test email using .env SMTP settings.")
    parser.add_argument("--skip-email-check", action="store_true", help="Skip real SMTP validation for local text/audio tests.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings()
    if not args.skip_email_check:
        assert_email_ready(settings)

    if args.send_test_email:
        send_startup_test_email(settings)
        print(f"Sent test email to {settings.alert_to}")
        return

    monitor = ProfanityMonitor(settings)
    if args.text:
        monitor.process_text(args.text)
        monitor.finalize_conversation()
        if args.report:
            from conversation_report import main as generate_report

            generate_report()
    elif args.mic_test:
        segments = monitor.microphone_test(args.mic_test)
        print("\nTranscript\n----------")
        print(format_conversation(segments))
        monitor.finalize_conversation()
        if args.report:
            from conversation_report import main as generate_report

            generate_report()
    elif args.file:
        segments = monitor.process_file(args.file)
        print("\nTranscript\n----------")
        print(format_conversation(segments))
        monitor.finalize_conversation()
        if args.report:
            from conversation_report import main as generate_report

            generate_report()
    else:
        monitor.listen()


if __name__ == "__main__":
    main()
