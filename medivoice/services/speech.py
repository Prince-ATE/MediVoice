"""
Module 3 - Transcription  (DFD process P3)
Module 4 - Translation    (DFD process P4)
==========================================
Speech-to-text and Hindi-to-English translation providers.

Local provider (default): **OpenAI Whisper** via ``faster-whisper``
(CTranslate2 inference engine).  Whisper is a multilingual model that can
both *transcribe* Hindi speech to Devanagari text and *translate* Hindi
speech directly to English, entirely offline.  The model is downloaded once
(~1.5 GB for ``medium``) and cached in ``~/.cache/huggingface``.

Optional cloud providers: Amazon Transcribe and Amazon Translate.

Every provider exposes the same small interface so that the pipeline
(``pipeline.py``) does not care which one is active::

    transcriber.transcribe(audio_path, language) -> (text, duration_seconds)
    translator.translate(text, source_language, audio_path) -> english_text
"""
import threading
import time
import uuid

# ---------------------------------------------------------------------------
# Whisper (local)
# ---------------------------------------------------------------------------
_model_cache = {}
_model_lock = threading.Lock()
_inference_lock = threading.Lock()  # one Whisper decode at a time (CPU/GPU bound)


def _candidate_devices(device, compute_type):
    """Ordered (device, compute_type) choices for ``WHISPER_DEVICE``.

    ``auto`` prefers an NVIDIA GPU (cuda), then the Apple-Silicon GPU (mps),
    and always ends with the portable CPU int8 back-end.
    """
    import platform
    if device != "auto":
        return [(device, compute_type), ("cpu", "int8")]
    choices = [("cuda", "float16")]
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        choices.append(("mps", "float16"))
    return choices + [("cpu", "int8")]


def _whisper_model(name, device, compute_type):
    """Load a Whisper model once and share it (thread-safe singleton)."""
    key = (name, device, compute_type)
    with _model_lock:
        if key not in _model_cache:
            from faster_whisper import WhisperModel  # heavy import, done lazily
            last_error = None
            for dev, ctype in _candidate_devices(device, compute_type):
                try:
                    _model_cache[key] = WhisperModel(name, device=dev, compute_type=ctype)
                    break
                except (ValueError, RuntimeError) as exc:  # back-end not available here
                    last_error = exc
            else:
                raise RuntimeError(f"Could not load Whisper model '{name}': {last_error}")
        return _model_cache[key]


class _WhisperBase:
    def __init__(self, model_name, device, compute_type, beam_size=5):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size

    def _run(self, audio_path, language, task):
        model = _whisper_model(self.model_name, self.device, self.compute_type)
        with _inference_lock:
            segments, info = model.transcribe(
                audio_path, language=language, task=task, beam_size=self.beam_size,
                vad_filter=True,                    # skip silence -> faster, fewer hallucinations
                condition_on_previous_text=False,   # avoids repetition loops on noisy audio
            )
            text = " ".join(s.text.strip() for s in segments).strip()
        return text, float(info.duration)


class WhisperTranscriber(_WhisperBase):
    @property
    def name(self):
        return f"whisper-{self.model_name}"

    def transcribe(self, audio_path, language="hi"):
        return self._run(audio_path, language, "transcribe")


class WhisperTranslator(_WhisperBase):
    """Uses Whisper's built-in speech translation task (any language -> English)."""

    @property
    def name(self):
        return f"whisper-{self.model_name}-translate"

    def translate(self, text, source_language="hi", audio_path=None):
        if source_language == "en":
            return text
        if not audio_path:
            raise ValueError("Whisper translation needs the original audio")
        english, _ = self._run(audio_path, source_language, "translate")
        return english


# ---------------------------------------------------------------------------
# Pass-through / mock providers (typed text input and automated tests)
# ---------------------------------------------------------------------------
class PassThroughTranslator:
    name = "none (source is English)"

    def translate(self, text, source_language="en", audio_path=None):
        return text


class MockTranscriber:
    """Deterministic provider used by unit tests - never loads a model."""

    name = "mock-transcriber"
    SAMPLE_HINDI = "मुझे तीन दिन से बुखार और खांसी है।"

    def transcribe(self, audio_path, language="hi"):
        return self.SAMPLE_HINDI, 5.0


class MockTranslator:
    name = "mock-translator"
    SAMPLE_ENGLISH = ("My name is Sunita and I am 34 years old. I have fever for 3 days and cough. "
                      "Take paracetamol 500 mg three times a day after food for 5 days.")

    def translate(self, text, source_language="hi", audio_path=None):
        return self.SAMPLE_ENGLISH


# ---------------------------------------------------------------------------
# Amazon Transcribe / Amazon Translate (optional cloud providers)
# ---------------------------------------------------------------------------
class AwsTranscriber:
    name = "aws-transcribe"

    def __init__(self, region, bucket):
        import boto3
        if not bucket:
            raise ValueError("S3_BUCKET_NAME is required for the AWS transcriber")
        self.s3 = boto3.client("s3", region_name=region)
        self.client = boto3.client("transcribe", region_name=region)
        self.bucket = bucket

    def transcribe(self, audio_path, language="hi"):
        import json
        ext = audio_path.rsplit(".", 1)[-1].lower()
        key = f"medivoice-tmp/{uuid.uuid4().hex}.{ext}"
        self.s3.upload_file(audio_path, self.bucket, key, ExtraArgs={"ServerSideEncryption": "AES256"})
        job = f"medivoice-{uuid.uuid4().hex[:12]}"
        try:
            self.client.start_transcription_job(
                TranscriptionJobName=job, LanguageCode=f"{language}-IN",
                MediaFormat="mp4" if ext in ("m4a", "aac") else ext,
                Media={"MediaFileUri": f"s3://{self.bucket}/{key}"},
                OutputBucketName=self.bucket, OutputKey=f"medivoice-tmp/{job}.json")
            delay = 2
            while True:  # poll with exponential back-off
                status = self.client.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]
                if status["TranscriptionJobStatus"] == "COMPLETED":
                    break
                if status["TranscriptionJobStatus"] == "FAILED":
                    raise RuntimeError(status.get("FailureReason", "Transcription failed"))
                time.sleep(delay)
                delay = min(delay * 2, 15)
            body = self.s3.get_object(Bucket=self.bucket, Key=f"medivoice-tmp/{job}.json")["Body"].read()
            text = json.loads(body)["results"]["transcripts"][0]["transcript"]
            return text, None
        finally:
            self.s3.delete_object(Bucket=self.bucket, Key=key)


class AwsTranslator:
    name = "aws-translate"
    MAX_BYTES = 9000  # TranslateText limit is 10 000 bytes

    def __init__(self, region):
        import boto3
        self.client = boto3.client("translate", region_name=region)

    def translate(self, text, source_language="hi", audio_path=None):
        if source_language == "en":
            return text
        chunks, current = [], ""
        for sentence in text.replace("।", "।\n").splitlines():
            if len((current + sentence).encode("utf-8")) > self.MAX_BYTES and current:
                chunks.append(current)
                current = ""
            current += sentence + " "
        if current.strip():
            chunks.append(current)
        return " ".join(self.client.translate_text(Text=c, SourceLanguageCode=source_language,
                                                   TargetLanguageCode="en")["TranslatedText"]
                        for c in chunks)


# ---------------------------------------------------------------------------
# Factories
# ---------------------------------------------------------------------------
def get_transcriber(config):
    provider = config["TRANSCRIBE_PROVIDER"]
    if provider == "mock":
        return MockTranscriber()
    if provider == "aws":
        return AwsTranscriber(config["AWS_REGION"], config["S3_BUCKET_NAME"])
    return WhisperTranscriber(config["WHISPER_TRANSCRIBE_MODEL"] or config["WHISPER_MODEL"],
                              config["WHISPER_DEVICE"], config["WHISPER_COMPUTE_TYPE"],
                              config["WHISPER_BEAM_SIZE"])


def get_translator(config):
    provider = config["TRANSLATE_PROVIDER"]
    if provider == "mock":
        return MockTranslator()
    if provider == "aws":
        return AwsTranslator(config["AWS_REGION"])
    return WhisperTranslator(config["WHISPER_MODEL"], config["WHISPER_DEVICE"],
                             config["WHISPER_COMPUTE_TYPE"], config["WHISPER_BEAM_SIZE"])


def probe_duration(path):
    """Return audio duration in seconds using PyAV, or ``None`` if unreadable."""
    try:
        import av
        with av.open(path) as container:
            if container.duration:
                return container.duration / 1_000_000
            stream = container.streams.audio[0]
            if stream.duration and stream.time_base:
                return float(stream.duration * stream.time_base)
    except Exception:  # noqa: BLE001 - any decoding problem means "unknown"
        return None
    return None
