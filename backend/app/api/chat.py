"""
Chat API — supports both streaming and standard responses.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
import json

from app.services.llm_service import llm_service
from app.core.auth import get_current_user

router = APIRouter()


class Message(BaseModel):
    role: str    # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: List[Message]
    module: str = "civil"          # civil | electrical | boq | site | drawings
    project_id: Optional[str] = None
    stream: bool = True


@router.post("/")
async def chat(
    req: ChatRequest,
    current_user=Depends(get_current_user),
):
    if not req.messages:
        raise HTTPException(status_code=400, detail="No messages provided")

    user_query = req.messages[-1].content
    messages = [m.model_dump() for m in req.messages]

    if req.stream:
        async def generate():
            try:
                async for chunk in llm_service.chat_stream(
                    messages=messages,
                    module=req.module,
                    project_id=req.project_id,
                    user_query=user_query,
                ):
                    # Server-Sent Events format
                    yield f"data: {json.dumps({'text': chunk})}\n\n"
                yield "data: [DONE]\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # Non-streaming
    response = await llm_service.chat(
        messages=messages,
        module=req.module,
        project_id=req.project_id,
        user_query=user_query,
    )
    return {"response": response}


@router.get("/modules")
async def list_modules():
    return {
        "modules": [
            {"id": "civil",       "name": "مدني وإنشائي",    "icon": "building-bridge"},
            {"id": "electrical",  "name": "كهرباء وميكانيكا", "icon": "bolt"},
            {"id": "boq",         "name": "BOQ وكميات",       "icon": "clipboard-list"},
            {"id": "drawings",    "name": "تحليل المخططات",   "icon": "file-type-pdf"},
            {"id": "site",        "name": "مساعد الموقع",     "icon": "hammer"},
        ]
    }
