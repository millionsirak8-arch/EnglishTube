from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from youtube_transcript_api import YouTubeTranscriptApi
import httpx
from pathlib import Path

BASE = Path(__file__).parent
app = FastAPI(title="EnglishTube API")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")

@app.get("/api/transcript/{video_id}")
def transcript(video_id: str):
    if len(video_id) != 11 or not all(c.isalnum() or c in "_-" for c in video_id):
        raise HTTPException(400, "Invalid YouTube video ID")
    try:
        # Uses captions already published/available for this video; it does not download video audio.
        transcript_obj = YouTubeTranscriptApi().fetch(video_id, languages=["en"])
        rows = []
        for item in transcript_obj:
            data = item.to_raw_data() if hasattr(item, "to_raw_data") else dict(item)
            rows.append({
                "start": float(data.get("start", 0)),
                "duration": float(data.get("duration", 0)),
                "en": str(data.get("text", "")).replace("\n", " ").strip()
            })
        if not rows:
            raise HTTPException(404, "No English captions were found for this video.")
        return {"video_id": video_id, "captions": rows}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(404, "No accessible English captions found. Captions may be disabled, unavailable in English, or blocked by YouTube. Details: " + str(exc)[:240])

class TranslationRequest(BaseModel):
    text: str

@app.post("/api/translate")
async def translate(req: TranslationRequest):
    text = req.text.strip()
    if not text:
        return {"translation": ""}
    if len(text) > 450:
        raise HTTPException(413, "Text is too long; translate shorter subtitle segments.")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                "https://api.mymemory.translated.net/get",
                params={"q": text, "langpair": "en|am"}
            )
            response.raise_for_status()
            payload = response.json()
        return {"translation": payload.get("responseData", {}).get("translatedText", "")}
    except Exception:
        raise HTTPException(502, "Translation service is temporarily unavailable.")
