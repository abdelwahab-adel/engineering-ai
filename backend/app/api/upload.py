"""
Upload API — receives files, extracts text, indexes into RAG.
"""
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Form
from pydantic import BaseModel
from typing import Optional
import uuid

from app.services.file_parser import file_parser
from app.services.rag_service import rag_service
from app.core.auth import get_current_user

router = APIRouter()

MAX_FILE_SIZE = 50 * 1024 * 1024   # 50 MB
ALLOWED_TYPES = {
    "application/pdf",
    "image/png", "image/jpeg", "image/tiff",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
}


@router.post("/")
async def upload_file(
    file: UploadFile = File(...),
    project_id: str = Form(...),
    current_user=Depends(get_current_user),
):
    # Validate
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"نوع الملف غير مدعوم: {file.content_type}")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(400, "حجم الملف يتجاوز الحد المسموح (50 ميجابايت)")

    doc_id = str(uuid.uuid4())

    # Upload to S3
    s3_key = f"projects/{project_id}/{doc_id}/{file.filename}"
    s3_url = await file_parser.upload_file(file_bytes, s3_key, file.content_type)

    # Extract text
    try:
        parsed = await file_parser.parse(file_bytes, file.filename)
    except ValueError as e:
        raise HTTPException(400, str(e))

    text = parsed.get("text", "")
    if not text.strip():
        raise HTTPException(422, "لم يتم استخراج أي نص من الملف")

    # Index into RAG
    chunk_count = await rag_service.index_document(
        project_id=project_id,
        doc_id=doc_id,
        text=text,
        metadata={
            "doc_id": doc_id,
            "filename": file.filename,
            "project_id": project_id,
            "s3_url": s3_url,
            "page_count": parsed.get("page_count", 1),
        },
    )

    return {
        "doc_id": doc_id,
        "filename": file.filename,
        "page_count": parsed.get("page_count", 1),
        "chunk_count": chunk_count,
        "char_count": len(text),
        "s3_url": s3_url,
        "message": f"تم رفع الملف وفهرسة {chunk_count} قسم بنجاح",
    }


@router.delete("/{project_id}/{doc_id}")
async def delete_document(
    project_id: str,
    doc_id: str,
    current_user=Depends(get_current_user),
):
    await rag_service.delete_document(project_id, doc_id)
    return {"message": "تم حذف الملف من قاعدة المعرفة"}
