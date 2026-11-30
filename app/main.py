import json, re, sqlite3, uuid, os, tempfile, logging
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from starlette.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE=Path(__file__).resolve().parent
DB=BASE/"dosesuno.db"
app=FastAPI(title="DOSESUNO API",version="1.0")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")
def now(): return datetime.now(timezone.utc).isoformat()
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
@app.on_event("startup")
def init():
 with db() as c:
  c.execute("""CREATE TABLE IF NOT EXISTS reports(
  id TEXT PRIMARY KEY, language TEXT, medicine TEXT, instruction TEXT, patient_words TEXT,
  outcome TEXT, reason TEXT, questions TEXT, reviewed INTEGER DEFAULT 0, created TEXT)""")
class Compare(BaseModel):
 language:str="en-IN"
 medicine:str=Field(default="Medicine",max_length=120)
 instruction:str=Field(min_length=3,max_length=1000)
 patient_words:str=Field(min_length=1,max_length=2000)
class Review(BaseModel): reviewed:bool=True
class TranslateRequest(BaseModel):
 text:str=Field(min_length=1,max_length=5000)
 target_language:str="hi-IN"
def comparison(p,u):
 p=re.sub(r"\s+"," ",p.lower()).strip(); u=re.sub(r"\s+"," ",u.lower()).strip()
 once=["once daily","once a day","after breakfast","breakfast ke baad","nashta ke baad","only morning","sirf subah"]
 extra=["at night","in the night","raat ko","raat mein","aur raat","twice","two times","subah ek aur raat"]
 if any(x in p for x in once) and any(x in u for x in extra):
  return "needs_clarification","Your explanation appears to add a night dose that is not stated in the displayed instruction.",["Did you mean an additional dose at night?","Please confirm the intended frequency with your pharmacist or prescriber."]
 if len(u.split())<3 or any(x in u for x in ["not sure","don't know","pata nahi","shayad","maybe","samajh nahi","manassilaayilla","artham kaaledu","samajla nahi","bujhte parchi na","samajh nahi aaya","pata nahin"]):
  return "unclear","The response is too short or uncertain to compare reliably.",["Please explain in your own words, or ask a pharmacist to explain."]
 a=set(re.findall(r"[a-z0-9\u0900-\u097f]+",p)); b=set(re.findall(r"[a-z0-9\u0900-\u097f]+",u))
 meaningful={x for x in a if len(x)>2}; overlap=len(meaningful&b)/max(1,len(meaningful))
 if overlap>=.45:
  return "appears_understood","Some key wording matches the displayed instruction. This is not clinical verification.",[]
 return "unclear","The system cannot reliably establish whether the explanation matches. It will not guess.",["Please repeat the instruction or ask a pharmacist or prescriber."]
@app.get("/")
def home(): return FileResponse(BASE/"static"/"index.html")
@app.get("/api/health")
def health(): return {"ok":True,"app":"dosesuno","mode":"prototype"}
@app.post("/api/compare")
def compare(x:Compare):
 outcome,reason,questions=comparison(x.instruction,x.patient_words)
 rid="DS-"+uuid.uuid4().hex[:8].upper()
 with db() as c:
  c.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?,?,0,?)",(rid,x.language,x.medicine,x.instruction,x.patient_words,outcome,reason,json.dumps(questions),now()))
 return {"id":rid,"outcome":outcome,"reason":reason,"questions":questions}
@app.get("/api/reports")
def reports():
 with db() as c: rows=c.execute("SELECT * FROM reports ORDER BY created DESC").fetchall()
 out=[]
 for r in rows:
  d=dict(r); d["questions"]=json.loads(d["questions"]); d["reviewed"]=bool(d["reviewed"]); out.append(d)
 return out
@app.patch("/api/reports/{rid}/review")
def review(rid:str,x:Review):
 with db() as c:
  cur=c.execute("UPDATE reports SET reviewed=? WHERE id=?",(int(x.reviewed),rid))
  if not cur.rowcount: raise HTTPException(404,"Report not found")
  r=c.execute("SELECT * FROM reports WHERE id=?",(rid,)).fetchone()
 d=dict(r); d["questions"]=json.loads(d["questions"]); d["reviewed"]=bool(d["reviewed"]); return d

_TRANSLATION_CODES={"hi-IN":"hi","mr-IN":"mr","gu-IN":"gu","bn-IN":"bn","ta-IN":"ta","te-IN":"te","kn-IN":"kn","ml-IN":"ml","pa-IN":"pa","or-IN":"or","ur-IN":"ur","as-IN":"as","en-IN":"en"}

@app.post("/api/translate")
def translate_text(x:TranslateRequest):
 source=x.text.strip()
 target=_TRANSLATION_CODES.get(x.target_language)
 if not target:
  raise HTTPException(400,"Unsupported target language.")
 if target=="en":
  return {"ok":True,"translation":source,"target_language":x.target_language,"message":"Text retained in English; no translation needed."}
 try:
  import argostranslate.translate
  translated=argostranslate.translate.translate(source,"en",target)
  if not translated or not translated.strip():
   raise ValueError("Translation returned empty text.")
  return {"ok":True,"translation":translated,"target_language":x.target_language,"message":"Machine translation draft. Verify all medicine names, strengths, numbers, units, frequencies and timings with a pharmacist or prescriber."}
 except ImportError:
  raise HTTPException(503,"Offline translation is not installed. Install requirements-translation.txt and the English-to-selected-language Argos model package.")
 except Exception:
  logging.exception("DOSESUNO local translation failed")
  raise HTTPException(503,"No compatible offline English-to-selected-language translation model is installed. Do not rely on an automatic guess.")

@app.post("/api/ocr")
async def ocr(file:UploadFile=File(...)):
 if not file.content_type or not file.content_type.startswith("image/"): raise HTTPException(400,"Upload an image.")
 data=await file.read()
 if len(data)>8*1024*1024: raise HTTPException(413,"Image must be under 8 MB.")
 try:
  from PIL import Image
  import pytesseract, io
  text=pytesseract.image_to_string(Image.open(io.BytesIO(data)).convert("RGB")).strip()
  if len(text)<8: return {"ok":False,"text":"","message":"Could not read clearly. Upload a clearer image or ask a pharmacist."}
  return {"ok":True,"text":text,"message":"OCR draft only. Verify every word against the original or with a pharmacist."}
 except ImportError:
  return {"ok":False,"text":"","message":"OCR is not installed. Enter the exact written instruction manually after verification."}
 except Exception:
  return {"ok":False,"text":"","message":"Image could not be read reliably. Try a clearer photo or ask a pharmacist."}


# Local Whisper model is loaded only when the first audio transcription is requested.
_whisper_model = None
def _transcribe_local_audio(audio_path: str, language: str | None):
 global _whisper_model
 from faster_whisper import WhisperModel
 if _whisper_model is None:
  model_name=os.getenv("DOSESUNO_WHISPER_MODEL","small")
  _whisper_model=WhisperModel(model_name,device="cpu",compute_type="int8")
 segments,info=_whisper_model.transcribe(audio_path,language=language,beam_size=5,vad_filter=True,condition_on_previous_text=False)
 transcript=" ".join(segment.text.strip() for segment in segments).strip()
 return transcript, info.language

@app.post("/api/transcribe")
async def transcribe(file: UploadFile=File(...), language: str=Form("auto")):
 data=await file.read()
 if not data: raise HTTPException(400,"No audio was received.")
 if len(data)>20*1024*1024: raise HTTPException(413,"Audio must be under 20 MB.")
 suffix=".webm"
 content_type=(file.content_type or "").lower()
 if "mp4" in content_type or "m4a" in content_type: suffix=".mp4"
 elif "ogg" in content_type: suffix=".ogg"
 elif "wav" in content_type: suffix=".wav"
 elif "mpeg" in content_type or "mp3" in content_type: suffix=".mp3"
 language_map={"hi-IN":"hi","en-IN":"en","mr-IN":"mr","gu-IN":"gu","bn-IN":"bn","ta-IN":"ta","te-IN":"te","kn-IN":"kn","ml-IN":"ml","pa-IN":"pa","ur-IN":"ur"}
 whisper_language=language_map.get(language)
 temp_path=None
 try:
  with tempfile.NamedTemporaryFile(delete=False,suffix=suffix) as tmp:
   tmp.write(data); temp_path=tmp.name
  transcript,detected=await run_in_threadpool(_transcribe_local_audio,temp_path,whisper_language)
  if not transcript:
   return {"ok":False,"text":"","language":detected,"message":"No clear speech was detected. Please record again or type the explanation."}
  return {"ok":True,"text":transcript,"language":detected,"message":"Local Whisper draft. Review and correct every word before using it."}
 except ImportError:
  raise HTTPException(503,"Local Whisper is not installed. Install it with: pip install -r requirements-whisper.txt")
 except Exception as exc:
  logging.exception("DOSESUNO Whisper transcription failed")
  raise HTTPException(500,"Local transcription failed. Check the backend terminal for details.")
 finally:
  if temp_path and os.path.exists(temp_path):
   os.remove(temp_path)
