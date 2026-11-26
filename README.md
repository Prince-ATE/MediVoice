# MediVoice – AI-Powered Medical Transcription and Reporting System

MediVoice turns a recorded **Hindi doctor–patient consultation** into a structured **English medical report**. The report carries **ICD‑10‑CM** diagnosis codes and **RxNorm** medication codes, and you can download it as PDF, JSON or HTML.

It runs **entirely on your own computer**: speech recognition, translation, medical coding and report generation work offline, with no cloud account or API key. AWS and Claude can optionally be switched on in `.env`.

> MCA Project (MCSP‑232), Indira Gandhi National Open University.
> Reports are decision-support drafts. A qualified doctor must review them before clinical use.

---

## Features

| Area | What it does |
|---|---|
| Input | Upload MP3/WAV/M4A/AAC/OGG/WEBM/FLAC, **record in the browser**, or type text |
| Transcription | Hindi speech → Devanagari text with OpenAI **Whisper** (local, `faster-whisper`) |
| Translation | Hindi → English with Whisper's speech-translation task |
| Medical NLP | Symptoms, conditions, medicines, tests, procedures and anatomy, with **ICD‑10‑CM / RxNorm** codes, **negation detection** ("no chest pain"), dosage parsing (`1-0-1`, days, before/after food) |
| Privacy | PHI detection (name, age, phone, e‑mail, dates) and a de-identified copy of the text |
| Report | Patient info, allergies, complaints, history, findings, diagnosis, treatment plan, care advice, follow-up and red flags |
| Delivery | PDF, JSON, HTML and print view; clinician "reviewed" sign-off |
| History | Search by patient ID/name, status and date range; REST API |
| Security | Login with roles (doctor/admin), scrypt password hashes, account lock-out, CSRF protection, CSP and security headers, encrypted audio at rest, append-only audit trail |

## Architecture

```
Browser ──► Flask app ──► Pipeline (background thread)
             │              P3 Transcribe ─► P4 Translate ─► P5 Medical NLP ─► P6 Report
             │                 (Whisper)       (Whisper)       (lexicon NLP)     (template / Claude)
             ├─► SQLite  (D1 users … D8 audit_logs)
             └─► Encrypted file storage (audio)
```

Each AI stage uses a **provider**, so it can run locally or in the cloud:

| Stage | Local (default) | Cloud (optional) |
|---|---|---|
| Transcription | `whisper` | `aws` (Amazon Transcribe) |
| Translation | `whisper` | `aws` (Amazon Translate) |
| Medical NLP | `local` | `aws` (Comprehend Medical) |
| Report | `template` | `claude` (Anthropic API) / `bedrock` |

## Quick start

**Requirements:** Python 3.10–3.13, about 3 GB of free disk space (for the Whisper model) and 8 GB RAM. No ffmpeg is needed.

### macOS / Linux
```bash
git clone https://github.com/<your-username>/MediVoice.git
cd MediVoice
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # optional: edit settings
flask --app medivoice download-model   # one-time Whisper download (~1.5 GB)
python run.py
```

### Windows (PowerShell)
```powershell
git clone https://github.com/<your-username>/MediVoice.git
cd MediVoice
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
flask --app medivoice download-model
python run.py
```

Open **http://127.0.0.1:5000**. On the first start the terminal prints the **administrator e‑mail and a generated password**. You can also set `ADMIN_PASSWORD` in `.env` before the first start.

### Typical workflow
1. Log in as admin → **Administration › Users** → create a doctor account.
2. Log in as the doctor → **Dashboard** → upload, record or type a consultation.
3. Watch the four-stage tracker, then review the report, transcript and coded entities.
4. Download the PDF/JSON/HTML, or print, then mark the report as **reviewed**.

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `WHISPER_MODEL` | `medium` | `small` (fast), `medium` (good on noisy Hindi), `large-v3` |
| `WHISPER_TRANSCRIBE_MODEL` | *(same)* | separate model for the Hindi transcript, e.g. `large-v3-turbo` |
| `WHISPER_DEVICE` | `auto` | NVIDIA GPU → Apple Silicon GPU (MPS) → CPU |
| `TRANSCRIBE_PROVIDER` / `TRANSLATE_PROVIDER` | `whisper` | or `aws` |
| `MEDICAL_NLP_PROVIDER` | `local` | or `aws` |
| `REPORT_PROVIDER` | `template` | or `claude` (needs `ANTHROPIC_API_KEY`, `pip install -r requirements-cloud.txt`) |
| `MAX_UPLOAD_SIZE_MB` / `MAX_AUDIO_MINUTES` | `50` / `60` | upload limits |
| `SESSION_TIMEOUT_MINUTES` | `30` | inactivity logout |
| `MAX_LOGIN_ATTEMPTS` / `LOCKOUT_MINUTES` | `5` / `15` | brute-force protection |
| `ENCRYPT_AT_REST` | `true` | encrypt stored audio (Fernet / AES) |

See `.env.example` for the full list.

## Useful commands

| Command | Purpose |
|---|---|
| `flask --app medivoice download-model` | download the Whisper model(s) once |
| `flask --app medivoice create-user --name "Dr X" --email x@clinic.in --role doctor` | create a user from the terminal |
| `flask --app medivoice reanalyse --all` | rebuild analyses and reports from stored translations (after extending the lexicon) |

## Running the tests

```bash
python -m pytest -v
```

There are 50 automated tests. The unit tests are `UT‑01…UT‑23` and the system and security tests are `ST‑01…ST‑21`. They use mock speech providers, so they run in seconds without the Whisper model.

## Project structure

```
MediVoice/
├── run.py                      # start the server
├── medivoice/
│   ├── __init__.py             # application factory, security headers, CLI
│   ├── config.py               # all settings (env driven)
│   ├── schema.sql              # database: tables D1–D8, constraints, triggers, view
│   ├── db.py                   # data-access layer (parameterised SQL)
│   ├── storage.py              # encrypted file storage
│   ├── auth.py                 # M1  Authentication & authorisation   (DFD P1)
│   ├── consultations.py        # M2  Patient registration & upload    (DFD P2)
│   ├── services/speech.py      # M3/M4 Transcription & translation    (DFD P3, P4)
│   ├── services/medical_nlp.py # M5  Medical entity extraction        (DFD P5)
│   ├── services/lexicon.py     #     ICD-10-CM / RxNorm knowledge base
│   ├── services/report_generator.py # M6 Report generation         (DFD P6)
│   ├── services/pdf_export.py  #     PDF rendering
│   ├── reports.py              # M7  Report management & delivery     (DFD P7)
│   ├── admin.py                # M8  Administration & audit           (DFD P8)
│   ├── pipeline.py             #     orchestrator for P3 → P6
│   ├── templates/              # Jinja2 HTML templates
│   └── static/                 # CSS, JS, Bootstrap (bundled - works offline)
├── tests/                      # pytest unit + system tests
└── docs/                       # project report sources and diagrams
```

## Troubleshooting

* **First consultation is slow.** The Whisper model loads into memory on first use, and long recordings take several minutes on a CPU. On low-end machines set `WHISPER_MODEL=small` and `WHISPER_BEAM_SIZE=1`.
* **`TypeError: open() got an unexpected keyword argument 'metadata_errors'`.** PyAV is too new for faster-whisper; run `pip install "av>=14,<16"`.
* **The microphone does not work.** Browsers only allow recording on `http://127.0.0.1` / `localhost` or over HTTPS.
* **A consultation shows "Interrupted by a server restart".** Open it and press **Retry processing**.

## Licence

Academic project, for educational use.
