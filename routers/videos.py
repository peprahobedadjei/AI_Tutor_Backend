from fastapi import APIRouter, HTTPException, BackgroundTasks
from models.schemas import VideoRequest, VideoResponse
from services.video_gen import generate_explainer_video
from services.cloudinary_upload import upload_video
from utils.supabase_client import get_supabase_admin
import uuid, os

router = APIRouter(prefix="/videos", tags=["Videos"])

@router.post("/generate", response_model=VideoResponse)
async def generate_video(data: VideoRequest, background_tasks: BackgroundTasks):
    """
    Generate a short explainer video for an AI explanation.
    Duration: 5, 15, or 30 seconds.
    """
    if data.duration not in [5, 15, 30]:
        raise HTTPException(400, "Duration must be 5, 15, or 30 seconds")

    try:
        # Generate video locally
        video_path = generate_explainer_video(
            explanation=data.explanation,
            topic=data.topic,
            duration=data.duration
        )

        # Upload to Cloudinary
        video_id = str(uuid.uuid4())
        video_url = upload_video(video_path, video_id)

        # Save to Supabase
        supabase = get_supabase_admin()
        supabase.table("videos").insert({
            "id": video_id,
            "session_id": data.session_id,
            "topic": data.topic,
            "video_url": video_url,
            "duration": data.duration
        }).execute()

        # Clean up local file in background
        background_tasks.add_task(cleanup_file, video_path)

        return VideoResponse(
            video_url=video_url,
            topic=data.topic,
            duration=data.duration
        )
    except Exception as e:
        raise HTTPException(500, f"Video generation failed: {str(e)}")


@router.get("/session/{session_id}")
async def get_session_videos(session_id: str):
    """Get all videos generated in a session"""
    supabase = get_supabase_admin()
    result = supabase.table("videos")\
        .select("id, topic, video_url, duration, created_at")\
        .eq("session_id", session_id)\
        .order("created_at", desc=True)\
        .execute()
    return {"videos": result.data}


def cleanup_file(path: str):
    """Remove temp file after upload"""
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass