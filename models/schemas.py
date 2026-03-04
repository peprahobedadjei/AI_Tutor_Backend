
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

class SignUpRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class AuthResponse(BaseModel):
    access_token: str
    user_id: str
    full_name: str
    email: str

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    session_id: str
    message: str
    history: Optional[List[ChatMessage]] = []
    document_context: Optional[str] = None
    language: Optional[str] = "en-US"   # ← NEW

class ChatResponse(BaseModel):
    reply: str
    session_id: str
    topic: Optional[str] = None

class DocumentResponse(BaseModel):
    document_id: str
    filename: str
    extracted_text: str
    topics: List[str]

class VideoRequest(BaseModel):
    session_id: str
    explanation: str
    topic: str
    duration: int = 15

class VideoResponse(BaseModel):
    video_url: str
    topic: str
    duration: int

class TopicProgress(BaseModel):
    topic: str
    sessions_count: int
    last_studied: datetime
    mastery_level: str

class ProgressResponse(BaseModel):
    user_id: str
    total_sessions: int
    topics_covered: List[TopicProgress]
    streak_days: int
