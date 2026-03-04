import os
import tempfile
from fastapi import UploadFile

async def transcribe_audio(audio_file: UploadFile) -> dict:
    """
    Transcribe audio using Groq's Whisper API (free, fast, no local install needed).
    Supports: mp3, mp4, wav, m4a, ogg, webm, flac
    """
    import httpx
    from utils.supabase_client import settings

    suffix = os.path.splitext(audio_file.filename or "audio.m4a")[1] or ".m4a"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await audio_file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # Use Groq's Whisper API endpoint (free tier)
        with open(tmp_path, "rb") as f:
            files = {"file": (f"audio{suffix}", f, "audio/mpeg")}
            data = {
                "model": "whisper-large-v3-turbo",
                "response_format": "json",
            }
            headers = {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}

            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers=headers,
                    files=files,
                    data=data,
                )
                response.raise_for_status()
                result = response.json()

        return {
            "text": result.get("text", "").strip(),
            "language": result.get("language", "en"),
            "duration": 0
        }
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
