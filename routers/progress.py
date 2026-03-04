from fastapi import APIRouter, HTTPException
from utils.supabase_client import get_supabase_admin
from datetime import datetime, timedelta

router = APIRouter(prefix="/progress", tags=["Progress"])

@router.get("/{user_id}")
async def get_progress(user_id: str):
    """Get full learning progress for a user"""
    supabase = get_supabase_admin()

    # Get all sessions
    sessions = supabase.table("sessions")\
        .select("id, created_at")\
        .eq("user_id", user_id)\
        .execute()

    # Get all messages with topics
    messages = supabase.table("messages")\
        .select("topic, created_at")\
        .eq("role", "assistant")\
        .not_.is_("topic", "null")\
        .execute()

    # Get videos count
    videos = supabase.table("videos")\
        .select("id")\
        .execute()

    # Calculate topic stats
    topic_map = {}
    for msg in (messages.data or []):
        topic = msg.get("topic", "").strip()
        if not topic:
            continue
        if topic not in topic_map:
            topic_map[topic] = {"count": 0, "last": msg["created_at"]}
        topic_map[topic]["count"] += 1
        if msg["created_at"] > topic_map[topic]["last"]:
            topic_map[topic]["last"] = msg["created_at"]

    # Calculate mastery level
    topics_covered = []
    for topic, data in topic_map.items():
        if data["count"] >= 5:
            mastery = "advanced"
        elif data["count"] >= 2:
            mastery = "intermediate"
        else:
            mastery = "beginner"
        topics_covered.append({
            "topic": topic,
            "sessions_count": data["count"],
            "last_studied": data["last"],
            "mastery_level": mastery
        })

    # Calculate streak
    streak = calculate_streak(sessions.data or [])

    return {
        "user_id": user_id,
        "total_sessions": len(sessions.data or []),
        "total_videos": len(videos.data or []),
        "topics_covered": sorted(topics_covered, key=lambda x: x["sessions_count"], reverse=True),
        "streak_days": streak
    }


def calculate_streak(sessions: list) -> int:
    """Calculate how many consecutive days the student has studied"""
    if not sessions:
        return 0

    dates = set()
    for s in sessions:
        try:
            d = datetime.fromisoformat(s["created_at"][:10])
            dates.add(d.date())
        except Exception:
            pass

    today = datetime.utcnow().date()
    streak = 0
    current = today
    while current in dates:
        streak += 1
        current -= timedelta(days=1)
    return streak