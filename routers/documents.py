from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from services.pdf_reader import extract_text_from_pdf
from utils.supabase_client import get_supabase_admin
import uuid

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    session_id: str = Form(...)
):
    """Upload a PDF and extract its text for AI context"""
    if not file.filename.endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported")

    try:
        # Extract text from PDF
        result = await extract_text_from_pdf(file)

        # Save document record to Supabase
        supabase = get_supabase_admin()
        doc_id = str(uuid.uuid4())
        supabase.table("documents").insert({
            "id": doc_id,
            "user_id": user_id,
            "session_id": session_id,
            "filename": file.filename,
            "extracted_text": result["text"],
            "topics": result["topics"],
            "total_pages": result["total_pages"]
        }).execute()

        return {
            "document_id": doc_id,
            "filename": file.filename,
            "total_pages": result["total_pages"],
            "topics": result["topics"],
            "extracted_text": result["text"][:500] + "...",  # Preview only
            "full_text": result["text"]  # Full text for LLM context
        }
    except Exception as e:
        raise HTTPException(500, f"Document processing failed: {str(e)}")


@router.get("/user/{user_id}")
async def get_user_documents(user_id: str):
    """Get all documents uploaded by a user"""
    supabase = get_supabase_admin()
    result = supabase.table("documents")\
        .select("id, filename, topics, total_pages, created_at")\
        .eq("user_id", user_id)\
        .order("created_at", desc=True)\
        .execute()
    return {"documents": result.data}