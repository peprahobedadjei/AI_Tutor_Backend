from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from typing import Optional, List
from services.llm import chat_with_tutor, generate_quiz_questions, check_quiz_answer
from services.whisper_stt import transcribe_audio
from utils.supabase_client import get_supabase_admin
from models.schemas import ChatRequest, ChatResponse
import uuid

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/session/new")
async def create_session(user_id: str):
    try:
        admin = get_supabase_admin()
        session_id = str(uuid.uuid4())
        admin.table("sessions").insert({"id": session_id, "user_id": user_id}).execute()
        return {"session_id": session_id}
    except Exception as e:
        raise HTTPException(500, f"Failed to create session: {str(e)}")


@router.delete("/session/{session_id}")
async def delete_session(session_id: str):
    try:
        admin = get_supabase_admin()
        admin.table("messages").delete().eq("session_id", session_id).execute()
        admin.table("videos").delete().eq("session_id", session_id).execute()
        admin.table("sessions").delete().eq("id", session_id).execute()
        return {"message": "Session deleted"}
    except Exception as e:
        raise HTTPException(500, f"Failed to delete session: {str(e)}")


@router.get("/session/{session_id}/history")
async def get_history(session_id: str):
    try:
        admin = get_supabase_admin()
        result = admin.table("messages")\
            .select("role, content, topic, created_at")\
            .eq("session_id", session_id)\
            .order("created_at")\
            .execute()
        return {"messages": result.data or []}
    except Exception as e:
        raise HTTPException(500, f"Failed to get history: {str(e)}")


@router.get("/sessions/user/{user_id}")
async def get_user_sessions(user_id: str):
    try:
        admin = get_supabase_admin()
        sessions = admin.table("sessions")\
            .select("id, created_at, title")\
            .eq("user_id", user_id)\
            .order("created_at", desc=True)\
            .execute()
        enriched = []
        for s in (sessions.data or []):
            msgs = admin.table("messages")\
                .select("topic").eq("session_id", s["id"]).eq("role", "assistant").execute()
            topics = list({m["topic"] for m in (msgs.data or []) if m.get("topic")})
            enriched.append({
                "id": s["id"],
                "created_at": s["created_at"],
                "title": topics[0] if topics else "Session",
                "topics": topics[:3],
                "message_count": len(msgs.data or []) * 2,
            })
        return enriched
    except Exception as e:
        raise HTTPException(500, f"Failed to get sessions: {str(e)}")


@router.post("/message", response_model=ChatResponse)
async def send_message(data: ChatRequest):
    try:
        english_reply, translated_reply, topic = chat_with_tutor(
            message=data.message,
            history=[m.model_dump() for m in data.history],
            document_context=data.document_context,
            language=data.language or "en-US",
        )
        admin = get_supabase_admin()
        admin.table("messages").insert([
            {"session_id": data.session_id, "role": "user", "content": data.message},
            {"session_id": data.session_id, "role": "assistant", "content": translated_reply, "topic": topic}
        ]).execute()
        return ChatResponse(reply=translated_reply, session_id=data.session_id, topic=topic)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Chat error: {str(e)}")


@router.post("/voice")
async def voice_message(
    audio: UploadFile = File(...),
    session_id: str = Form(...),
    document_context: str = Form(None),
    language: str = Form("en-US"),
):
    try:
        # Step 1: Transcribe
        transcription = await transcribe_audio(audio)
        user_text = transcription["text"]
        if not user_text:
            raise HTTPException(400, "Could not transcribe audio. Please speak clearly.")

        # Step 2: Get chat history
        admin = get_supabase_admin()
        history_result = admin.table("messages")\
            .select("role, content").eq("session_id", session_id)\
            .order("created_at").limit(20).execute()

        # Step 3: Get AI reply (translated)
        english_reply, translated_reply, topic = chat_with_tutor(
            message=user_text,
            history=history_result.data or [],
            document_context=document_context,
            language=language,
        )

        # Step 4: Save
        admin.table("messages").insert([
            {"session_id": session_id, "role": "user", "content": user_text},
            {"session_id": session_id, "role": "assistant", "content": translated_reply, "topic": topic}
        ]).execute()

        # ✅ Return BOTH transcription (what user said) AND reply (AI response)
        return {
            "transcription": user_text,   # ← what the user said
            "reply": translated_reply,     # ← AI's answer
            "session_id": session_id,
            "topic": topic,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Voice error: {e}")
        raise HTTPException(500, f"Voice chat error: {str(e)}")


# ─── Quiz Endpoints ───────────────────────────────────────────────

class QuizRequest(BaseModel):
    session_id: str
    chat_context: str
    language: str = "en-US"

class AnswerCheckRequest(BaseModel):
    question: str
    correct_answer: str
    user_answer: str
    language: str = "en-US"


@router.post("/quiz/generate")
async def generate_quiz(data: QuizRequest):
    try:
        quiz = generate_quiz_questions(
            chat_context=data.chat_context,
            language=data.language,
        )
        return quiz
    except Exception as e:
        raise HTTPException(500, f"Quiz generation failed: {str(e)}")


@router.post("/quiz/check")
async def check_answer(data: AnswerCheckRequest):
    try:
        result = check_quiz_answer(
            question=data.question,
            correct_answer=data.correct_answer,
            user_answer=data.user_answer,
            language=data.language,
        )
        return result
    except Exception as e:
        raise HTTPException(500, f"Answer check failed: {str(e)}")
