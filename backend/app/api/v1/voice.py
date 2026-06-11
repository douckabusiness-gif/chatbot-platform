"""Voice API routes: upload audio, transcribe, TTS"""
import base64
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import Widget
from app.services.voice_service import transcribe_audio, text_to_speech
from app.services.rag_service import search_knowledge, generate_answer
from sqlalchemy import select

router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str = Form("fr"),
    widget_key: str = Form(""),
    visitor_id: str = Form(""),
):
    """Upload voice recording → transcribe → optional RAG reply."""
    audio_data = await file.read()
    if not audio_data:
        raise HTTPException(400, "Fichier audio vide")

    # Transcribe
    text = await transcribe_audio(audio_data, language)

    if not text:
        raise HTTPException(400, "Transcription vide")

    # If widget_key provided, also generate RAG reply
    reply = None
    sources = []

    if widget_key:
        from app.core.database import async_session
        async with async_session() as db:
            result = await db.execute(
                select(Widget).where(Widget.widget_key == widget_key, Widget.is_active == True)
            )
            widget = result.scalar_one_or_none()
            if widget:
                sources = await search_knowledge(widget.org_id, text, language)
                reply = await generate_answer(text, sources, language)

    return {
        "transcript": text,
        "reply": reply,
        "sources": [{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in sources] if sources else [],
    }


@router.post("/tts")
async def speak(body: dict):
    """Convert text to speech. Returns audio/mpeg."""
    text = body.get("text", "")
    language = body.get("language", "fr")

    if not text:
        raise HTTPException(400, "Texte requis")

    audio = await text_to_speech(text, language)
    return Response(content=audio, media_type="audio/mpeg")


@router.post("/chat-voice")
async def voice_chat(
    file: UploadFile = File(...),
    widget_key: str = Form(...),
    visitor_id: str = Form(""),
    language: str = Form("fr"),
    conversation_id: str = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Full voice chat: upload → transcribe → RAG → reply + audio."""
    audio_data = await file.read()
    if not audio_data:
        raise HTTPException(400, "Fichier audio vide")

    # Transcribe
    text = await transcribe_audio(audio_data, language)
    if not text:
        raise HTTPException(400, "Transcription vide")

    # Validate widget
    result = await db.execute(
        select(Widget).where(Widget.widget_key == widget_key, Widget.is_active == True)
    )
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(404, "Widget invalide")

    # Save conversation (same as chat/send)
    from app.models.models import Conversation, Message, ConversationStatus
    from app.services import crm_service

    if conversation_id:
        conv_result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conv = conv_result.scalar_one_or_none()
    else:
        conv = None

    if not conv:
        conv = Conversation(
            widget_id=widget.id,
            visitor_id=visitor_id,
            visitor_name="Visiteur vocal",
            visitor_language=language,
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

        try:
            await crm_service.get_or_create_contact(db, widget.org_id, visitor_id=visitor_id, source="widget")
        except Exception:
            pass

    # Save voice message (with transcript)
    visitor_msg = Message(
        conversation_id=conv.id,
        sender_type="visitor",
        content=f"🎙️ {text}",
    )
    db.add(visitor_msg)
    await db.commit()

    # RAG
    sources = await search_knowledge(widget.org_id, text, language)
    reply = await generate_answer(text, sources, language)

    # Save bot message
    bot_msg = Message(
        conversation_id=conv.id,
        sender_type="bot",
        content=reply,
        sources=[{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in sources],
    )
    db.add(bot_msg)
    await db.commit()

    # Generate audio response
    audio_bytes = await text_to_speech(reply, language)
    audio_b64 = base64.b64encode(audio_bytes).decode()

    import base64

    return {
        "transcript": text,
        "reply": reply,
        "conversation_id": conv.id,
        "sources": [{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in sources],
        "audio": f"data:audio/mpeg;base64,{audio_b64}",
    }
