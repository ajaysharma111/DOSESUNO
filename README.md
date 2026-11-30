# DOSESUNO
Voice-first prescription-understanding prototype with FastAPI, SQLite, optional OCR, and pharmacist review.

## Run the app

Use Python 3.11 or 3.12 for the local Whisper dependency.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000.

## Voice input: two options

### 1. Wispr Flow
The **Dictate with Wispr Flow** button focuses the teach-back text field. Start Wispr Flow with the shortcut configured in its desktop app. Flow types into the focused field. Wispr Flow is a separate desktop application, not an embedded DOSESUNO service.

### 2. Built-in Local Whisper (Brave-compatible recording path)
The **Record with local Whisper** button uses standard browser microphone recording APIs (`getUserMedia` + `MediaRecorder`), not the Web Speech API. It records only after the user presses the button and sends the recording to the DOSESUNO backend running on your Mac. The backend transcribes locally using faster-whisper.

Install the optional dependency:

```bash
pip install -r requirements-whisper.txt
```

Then start the app:

```bash
uvicorn app.main:app --reload
```

On first transcription, faster-whisper downloads the selected model (default: `base`). The first download requires internet. Once cached, transcription runs locally and can work offline. Change the model with `DOSESUNO_WHISPER_MODEL` (for example, `small` for a larger/slower model). Audio is held in a temporary file only during transcription and deleted afterward; it is not retained in reports.

**Microphone access:** open `http://127.0.0.1:8000` or HTTPS, allow microphone access in Brave, and allow the browser/terminal in macOS System Settings → Privacy & Security → Microphone. If the backend is deployed remotely, audio is processed on that remote server, not on your Mac.

### Troubleshooting
- Brave: site controls → Site settings → Microphone → Allow, then reload.
- macOS: System Settings → Privacy & Security → Microphone.
- If local Whisper is missing, install `requirements-whisper.txt`.
- Python 3.11/3.12 is recommended if compatible wheels are unavailable for a newer Python version.
- First transcription can take time while the model downloads and loads.

## Optional OCR
Install the Tesseract system engine, then `pip install -r requirements-ocr.txt`. OCR output is only a draft and must be checked against the original prescription.

## Safety and limitations
This is a prototype, not a medical device. It does not diagnose, prescribe, calculate doses, or change prescriptions. Whisper output is an unverified transcription draft, not a confirmed prescription. Users must check every word against the source and consult a qualified pharmacist or prescriber whenever anything is unclear. The teach-back comparison is heuristic and is not clinical verification. Do not use real patient data without appropriate consent, security, privacy, and clinical governance.

## API
`GET /api/health`, `POST /api/compare`, `GET /api/reports`, `PATCH /api/reports/{id}/review`, `POST /api/ocr`, `POST /api/transcribe`.
