
import fitz  # PyMuPDF
import tempfile
import os
from fastapi import UploadFile
from typing import List

async def extract_text_from_pdf(pdf_file: UploadFile) -> dict:
    """
    Extract text from a PDF file.
    Returns: { text, pages, topics }
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        content = await pdf_file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        doc = fitz.open(tmp_path)
        full_text = ""
        pages_text = []

        for page_num, page in enumerate(doc):
            text = page.get_text("text")
            full_text += text + "\n"
            pages_text.append({
                "page": page_num + 1,
                "text": text[:500]  # First 500 chars per page summary
            })

        doc.close()

        # Extract rough topics (first sentences of each page)
        topics = extract_topics(full_text)

        return {
            "text": full_text[:10000],  # Limit for LLM context
            "total_pages": len(pages_text),
            "topics": topics,
            "pages": pages_text
        }
    finally:
        os.unlink(tmp_path)


def extract_topics(text: str) -> List[str]:
    """
    Simple topic extraction — finds capitalized phrases 
    that look like headings/titles.
    """
    topics = []
    lines = text.split("\n")
    for line in lines:
        line = line.strip()
        # Likely a heading: short, mostly capitalized, not a sentence
        if (5 < len(line) < 80 and
            line[0].isupper() and
            not line.endswith(".") and
            len(line.split()) < 10):
            topics.append(line)
        if len(topics) >= 10:
            break
    return topics