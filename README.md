# DOSESUNO
Voice-first prescription understanding prototype. It uses browser speech recognition and speech synthesis, FastAPI, SQLite, optional Tesseract OCR, and a pharmacist review queue.

## Run

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

Open http://127.0.0.1:8000. Try **Try safe demo**, then **Check my understanding**. The demo detects the sample extra-night-dose mismatch. Open Pharmacist review to inspect and mark the report reviewed.

## Optional OCR
Install the Tesseract system engine, then `pip install -r requirements-ocr.txt`. If OCR is missing or uncertain, the app explicitly asks for manual verification. OCR is never treated as a confirmed prescription.

## Voice and Wispr Flow

DOSESUNO supports two voice-input paths:

- **Wispr Flow (recommended on Brave and Mac):** click the “Dictate with Wispr Flow” button to focus the teach-back text box. On Mac, hold `Fn` to talk, or use `Fn + Space` for hands-free mode (shortcuts can be changed in Wispr Flow settings). Flow inserts its transcript into the focused field. Review and correct the transcript before submitting.
- **Browser speech recognition:** the secondary microphone uses the Web Speech API and depends on browser support. It may work in Chrome/Edge and may be unavailable in Brave.

Wispr Flow is a separate desktop dictation app, not an embedded DOSESUNO API integration. No DOSESUNO transcription API key or server-side speech service is used. Wispr Flow requires an internet connection and its free plan has a weekly word limit; check the current Flow plan in its app. Voice transcription may be processed by Wispr Flow under its privacy settings.

## Safety
The demo uses fictional data and a simple rule-based comparison, not a medical-grade model. It never diagnoses, prescribes, calculates dosage or edits a prescription. A matching result is not proof of safe use. Unclear instructions must be confirmed by a qualified pharmacist or prescriber. Do not deploy with real patient data without security, privacy, consent and clinical governance review.

## API
`GET /api/health`, `POST /api/compare`, `GET /api/reports`, `PATCH /api/reports/{id}/review`, `POST /api/ocr`.


## Microphone troubleshooting

- Use the latest Google Chrome or Microsoft Edge for the best chance of browser speech-to-text support. Browser support for the Web Speech API and individual Indian language locales varies.
- Open the app on `http://127.0.0.1:8000` or `http://localhost:8000` (or a trusted HTTPS deployment). Microphone access is generally blocked on ordinary insecure network URLs.
- When prompted, choose **Allow** for microphone access. If blocked, use the site controls/lock icon in the browser address bar and change Microphone to **Allow**, then reload.
- On macOS, check **System Settings → Privacy & Security → Microphone** and allow the browser.
- Speech recognition in Chrome may rely on an online recognition service; it may fail without internet. The app does not upload or store raw audio itself, but the browser's speech service may process it according to the browser provider's policies.
- If a selected language is unsupported by the browser, switch language or type the patient's explanation. Always review the transcript before submitting; do not rely on a potentially incorrect voice transcript for medication decisions.


## Brave browser note

The microphone permission API (`getUserMedia`) and speech-to-text recognition are separate browser capabilities. Brave may allow microphone access while not exposing, disabling, or blocking the Web Speech `SpeechRecognition` service. The app cannot force Brave to implement or enable that browser API. For this prototype, use Chrome for the in-app speech-to-text path. In Brave, use macOS Dictation or your keyboard's voice typing to enter text in the teach-back box, or try disabling Shields for this trusted site if Brave exposes the recognition API but blocks its service. Raw audio is not sent to the DOSESUNO FastAPI backend by this UI.