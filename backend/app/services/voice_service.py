"""Voice Service: speech-to-text (Whisper) + text-to-speech (TTS)"""

import base64
import tempfile
import os
from openai import AsyncOpenAI
from app.core.config import get_settings

settings = get_settings()
client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


async def transcribe_audio(audio_data: bytes, language: str = "fr") -> str:
    """Transcribe audio bytes to text using OpenAI Whisper."""
    # Write to temp file
    suffix = ".webm"  # Browser MediaRecorder default
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(audio_data)
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as f:
            transcript = await client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                language=language,
                response_format="text",
            )
        return transcript.strip()
    finally:
        os.unlink(tmp_path)


async def text_to_speech(text: str, language: str = "fr") -> bytes:
    """Convert text to speech using OpenAI TTS. Returns MP3 bytes."""
    voice = "alloy"  # alloy, echo, fable, onyx, nova, shimmer
    if language == "fr":
        voice = "nova"  # Warm, good for French

    response = await client.audio.speech.create(
        model="tts-1",
        voice=voice,
        input=text[:1000],  # Max 1000 chars for speed
    )

    return response.content
