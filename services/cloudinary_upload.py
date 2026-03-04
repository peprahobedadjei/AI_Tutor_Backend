
import cloudinary
import cloudinary.uploader
from utils.supabase_client import settings

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET
)

def upload_video(file_path: str, public_id: str) -> str:
    """
    Upload a video file to Cloudinary.
    Returns: public URL of the uploaded video
    """
    result = cloudinary.uploader.upload(
        file_path,
        resource_type="video",
        public_id=f"ai-tutor/videos/{public_id}",
        overwrite=True,
        format="mp4",
        transformation=[
            {"quality": "auto"},      # Auto-optimize quality
            {"fetch_format": "auto"}  # Best format for device
        ]
    )
    return result["secure_url"]


def upload_document(file_path: str, filename: str) -> str:
    """
    Upload a PDF to Cloudinary for storage.
    Returns: public URL
    """
    result = cloudinary.uploader.upload(
        file_path,
        resource_type="raw",
        public_id=f"ai-tutor/documents/{filename}",
        overwrite=False
    )
    return result["secure_url"]
