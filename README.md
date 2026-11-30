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

### 2. Browser microphone
The **Record** button uses the original browser speech-recognition interface when supported by Brave and the browser speech service. It requests microphone access and recognizes speech in the patient's selected language. Availability and language accuracy depend on the browser/device and may require an internet connection. If unavailable, use Wispr Flow or type the response. This browser recognition is not the local Whisper backend.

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


## Prescription OCR, translation and speech

The prescription photo upload uses local Tesseract OCR when the optional OCR dependencies and Tesseract system binary are installed. OCR output is an unverified draft. The interface keeps the extracted original text separate from the translation and can read the translation aloud using the browser's speech synthesis voice for the selected language.

Optional offline translation uses Argos Translate. Install `requirements-translation.txt` and install a compatible Argos English-to-target-language model package on the same machine. Translation is not enabled merely by installing the Python package: language model packages are required. No cloud translation API is called. If a model is missing, DOSESUNO reports that translation is unavailable rather than guessing. Medicine names, strengths, numbers, units, frequencies and timings must be checked with a pharmacist or prescriber.


## Patient journey and safety gates

1. Select the language the patient wants to hear and the language printed on the prescription.
2. Upload a clear prescription image. The image is processed in memory; DOSESUNO does not retain the uploaded image.
3. Local Tesseract OCR extracts a draft. Its confidence score is an OCR-engine signal, not a measure of handwriting correctness. Handwritten prescriptions can be misread or not read at all.
4. The patient or caregiver must compare and correct every extracted word against the original and tick the verification box. If a medicine name, strength, number, unit, frequency, negation or timing is unclear, stop and ask a pharmacist/prescriber. Do not translate or act on a guess.
5. DOSESUNO can translate the checked text using an installed offline Argos language-pair model and read the translation aloud using the browser's available speech voice. Translation is a draft, not medical advice or a verified interpretation. The original text remains available for comparison.
6. The patient explains what they understood using Wispr Flow, the browser microphone when supported, or typing. The heuristic teach-back result is only a prompt for professional clarification; it is not a clinical safety check.

### Local OCR and translation setup

Install Tesseract and Python dependencies with `brew install tesseract`, `pip install -r requirements-ocr.txt`, and `pip install -r requirements-translation.txt`. Tesseract language data must be installed separately for the prescription language (for example, eng, hin, mar). Offline Argos language-pair model packages must also be installed for the exact source-to-target pair. `GET /api/translation/languages` lists installed offline pairs. The app does not silently substitute a different language or call a paid/cloud translation API.

Install a free offline Argos pair with the helper (internet is needed only to download the model once):

```bash
python scripts/install_translation_models.py en hi
python scripts/install_translation_models.py hi en
```

Only install pairs that the Argos catalogue actually provides. For other languages, replace the codes with the relevant source/target codes; the helper reports clearly if a pair is unavailable.

### Privacy boundary

The prescription image is not saved. Teach-back reports are stored in a local SQLite database and include the written instruction and patient's explanation. This hackathon prototype has no patient authentication, encryption, access controls, or retention policy; use fictional/sample data for public demos and do not upload real identifiable patient records.


## Run with Docker (one command)

Docker and Docker Compose are required. From the repository root:

```bash
docker compose up --build
```

Open http://localhost:8000. Check http://localhost:8000/api/health for the health response. Stop with `Ctrl+C`; run in the background with `docker compose up --build -d`, and stop with `docker compose down`.

The Compose setup builds the FastAPI app, installs the optional local Tesseract OCR engine with English and Hindi language data, and stores the SQLite database in a named Docker volume so reports persist across container rebuilds. It does not bundle the optional Whisper speech model or Argos translation language models; install those separately if you need those optional local features. Browser speech recognition and Wispr Flow remain separate voice-input options.

For a clean rebuild: `docker compose down` then `docker compose up --build`. To also erase stored local reports, run `docker compose down -v` (this permanently deletes the Docker database volume).

**Demo privacy:** use synthetic/sample prescriptions only. The prototype does not provide authentication, encryption, role-based access, or a patient-data retention workflow.
