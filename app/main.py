import json, re, sqlite3, uuid, os, tempfile, logging
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from starlette.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE=Path(__file__).resolve().parent
DB=Path(os.getenv("DOSESUNO_DB_PATH",str(BASE/"dosesuno.db")))
DB.parent.mkdir(parents=True,exist_ok=True)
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
 source_language:str="en-IN"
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

_TRANSLATION_CODES={"hi-IN":"hi","en-IN":"en","mr-IN":"mr","gu-IN":"gu","bn-IN":"bn","ta-IN":"ta","te-IN":"te","kn-IN":"kn","ml-IN":"ml","pa-IN":"pa","or-IN":"or","ur-IN":"ur","as-IN":"as"}

@app.get("/api/translation/languages")
def translation_languages():
 try:
  import argostranslate.translate
  langs=argostranslate.translate.get_installed_languages()
  pairs=[]
  for source in langs:
   for target in source.get_translation(langs):
    pairs.append({"source":source.code,"target":target.code})
  return {"ok":True,"installed_languages":sorted({x.code for x in langs}),"pairs":pairs,"offline":True}
 except ImportError:
  return {"ok":False,"installed_languages":[],"pairs":[],"offline":True,"message":"Install requirements-translation.txt and offline language model packages."}

@app.post("/api/translate")
def translate_text(x:TranslateRequest):
 source=x.text.strip()
 source_code=_TRANSLATION_CODES.get(x.source_language)
 target_code=_TRANSLATION_CODES.get(x.target_language)
 if not source_code or not target_code:
  raise HTTPException(400,"Unsupported source or target language.")
 if source_code==target_code:
  return {"ok":True,"translation":source,"source_language":x.source_language,"target_language":x.target_language,"message":"Source and selected languages match; original text retained."}
 try:
  import argostranslate.translate
  translated=argostranslate.translate.translate(source,source_code,target_code)
  if not translated or not translated.strip():
   raise ValueError("Translation returned empty text.")
  return {"ok":True,"translation":translated,"source_language":x.source_language,"target_language":x.target_language,"message":"Offline machine-translation draft. Medicine names, strengths, numbers, units, frequencies, negations and timings may be mistranslated. Compare with the original and confirm with a pharmacist or prescriber."}
 except ImportError:
  raise HTTPException(503,"Offline translation engine is not installed. Install requirements-translation.txt and the required language-pair model.")
 except Exception:
  logging.exception("DOSESUNO local translation failed")
  raise HTTPException(503,"The required offline language-pair model is not installed. The original text has not been changed.")
_OCR_LANGUAGES={"en-IN":"eng","hi-IN":"hin","mr-IN":"mar","gu-IN":"guj","bn-IN":"ben","ta-IN":"tam","te-IN":"tel","kn-IN":"kan","ml-IN":"mal","pa-IN":"pan","or-IN":"ori","ur-IN":"urd","as-IN":"asm"}

@app.post("/api/ocr")
async def ocr(file:UploadFile=File(...), language:str=Form("en-IN")):
 if not file.content_type or not file.content_type.startswith("image/"):
  raise HTTPException(400,"Upload a prescription image.")
 data=await file.read()
 if not data: raise HTTPException(400,"The uploaded image is empty.")
 if len(data)>8*1024*1024: raise HTTPException(413,"Image must be under 8 MB.")
 try:
  from PIL import Image, ImageOps, ImageEnhance
  import pytesseract, io
  try:
   image=Image.open(io.BytesIO(data))
   image.verify()
   image=Image.open(io.BytesIO(data)).convert("RGB")
  except Exception:
   raise HTTPException(400,"This image could not be opened. Try a clear JPG or PNG photo.")
  if image.width*image.height>24000000:
   raise HTTPException(413,"Image dimensions are too large. Please resize the photo and retry.")
  image=ImageOps.grayscale(image)
  image=ImageOps.autocontrast(image)
  image=ImageEnhance.Contrast(image).enhance(1.5)
  if image.width<1400:
   scale=1400/image.width
   image=image.resize((1400,int(image.height*scale)))
  lang=_OCR_LANGUAGES.get(language,"eng")
  installed=set(pytesseract.get_languages(config=""))
  if lang not in installed:
   return {"ok":False,"text":"","confidence":0,"needs_review":True,"message":f"OCR language data '{lang}' is not installed. Install the matching Tesseract language pack or choose English, then enter text manually if needed."}
  rows=pytesseract.image_to_data(image,lang=lang,config="--oem 1 --psm 6",output_type=pytesseract.Output.DICT)
  words=[]; confidences=[]
  for word,conf in zip(rows["text"],rows["conf"]):
   word=word.strip()
   try: score=float(conf)
   except (TypeError,ValueError): score=-1
   if word:
    words.append(word)
    if score>=0: confidences.append(score)
  extracted=" ".join(words).strip()
  confidence=round(sum(confidences)/len(confidences),1) if confidences else 0
  if len(extracted)<4:
   return {"ok":False,"text":"","confidence":confidence,"needs_review":True,"message":"The image text could not be read reliably. Handwriting may not be supported. Retake a sharp, well-lit photo or type only what you can verify; ask a pharmacist about unclear text."}
  return {"ok":True,"text":extracted,"confidence":confidence,"needs_review":True,"message":"Unverified OCR draft. The confidence score is not proof of correct handwriting recognition. Compare every medicine name, strength, number, unit, frequency and timing with the original prescription. Never guess unclear text."}
 except HTTPException:
  raise
 except ImportError:
  return {"ok":False,"text":"","confidence":0,"needs_review":True,"message":"Local OCR is not installed. Install Tesseract and requirements-ocr.txt, then retry or enter verified text manually."}
 except Exception:
  logging.exception("DOSESUNO local OCR failed")
  return {"ok":False,"text":"","confidence":0,"needs_review":True,"message":"The image could not be processed reliably. Try a clearer photo or ask a pharmacist."}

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
