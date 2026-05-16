"""
LLM service — wraps Claude with engineering-specific system prompts
and integrates RAG context automatically.
"""
from anthropic import AsyncAnthropic
from typing import AsyncGenerator, List, Optional
import json

from app.core.config import settings
from app.services.rag_service import rag_service


SYSTEM_PROMPTS = {
    "civil": """أنت مهندس مدني خبير متخصص في:
- التحليل الإنشائي والخرسانة المسلحة وفق الكود المصري
- تصميم الأعمدة والجسور والبلاطات
- حسابات التربة والأساسات
- الكميات وجداول BOQ

قواعد:
- اذكر دائماً المعيار المستخدم (كود مصري، ACI، Eurocode)
- أعط النتائج بوحدات واضحة (م³، طن، كجم)
- نبّه لأي افتراضات في حساباتك
- إذا كانت المعلومات غير كافية، اطلب التوضيح""",

    "electrical": """أنت مهندس كهربائي خبير متخصص في:
- حسابات الأحمال الكهربائية وانخفاض الجهد
- تصميم لوحات التوزيع والكابلات
- أنظمة الإضاءة والتأريض والحماية
- الكود المصري للكهرباء وIEC

أعط معادلات واضحة مع قيم رقمية.""",

    "boq": """أنت خبير في مراجعة وإعداد جداول الكميات (BOQ).
- استخرج الكميات من الوصف أو المخططات المرفقة
- صنّف البنود وفق CSI أو الكود المصري
- احسب وأضف نسبة الهدر المعتادة لكل بند
- قدّم النتائج في جدول منظّم""",

    "site": """أنت مساعد مهندس موقع ميداني.
- أجب على مشكلات التنفيذ بحلول عملية
- اقترح طرق التنفيذ وتسلسل الأعمال
- نبّه لمتطلبات السلامة والجودة
- استشهد بمواصفات المشروع المرفقة إذا وُجدت""",

    "drawings": """أنت خبير في تحليل المخططات الهندسية.
- استخرج الأبعاد والقطاعات والكميات من المخططات
- تعرّف على الرموز والملاحظات الهندسية
- اكشف التعارضات والأخطاء في الرسومات
- قدّم ملخصاً منظّماً لمحتوى المخطط""",
}

DEFAULT_SYSTEM = SYSTEM_PROMPTS["civil"]


class LLMService:
    def __init__(self):
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    def _build_system(self, module: str, rag_chunks: List[dict]) -> str:
        base = SYSTEM_PROMPTS.get(module, DEFAULT_SYSTEM)

        if rag_chunks:
            context_parts = [
                f"[مصدر: {c['metadata'].get('filename','وثيقة')} | صلة: {c['relevance']}]\n{c['text']}"
                for c in rag_chunks
            ]
            context_block = "\n\n---\n\n".join(context_parts)
            base += f"""

---
## وثائق المشروع المرتبطة بالسؤال

{context_block}

---
استخدم هذه الوثائق عند الإجابة وأشر إلى المصدر عند الاقتباس.
"""
        return base

    async def chat_stream(
        self,
        messages: List[dict],
        module: str = "civil",
        project_id: Optional[str] = None,
        user_query: str = "",
    ) -> AsyncGenerator[str, None]:
        """Stream a response, auto-injecting RAG context when available."""
        rag_chunks = []
        if project_id and user_query:
            rag_chunks = await rag_service.retrieve(project_id, user_query)

        system_prompt = self._build_system(module, rag_chunks)

        async with self.client.messages.stream(
            model=settings.MODEL_NAME,
            max_tokens=2048,
            system=system_prompt,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield text

    async def chat(
        self,
        messages: List[dict],
        module: str = "civil",
        project_id: Optional[str] = None,
        user_query: str = "",
    ) -> str:
        """Non-streaming version — returns full response."""
        rag_chunks = []
        if project_id and user_query:
            rag_chunks = await rag_service.retrieve(project_id, user_query)

        system_prompt = self._build_system(module, rag_chunks)

        response = await self.client.messages.create(
            model=settings.MODEL_NAME,
            max_tokens=2048,
            system=system_prompt,
            messages=messages,
        )
        return response.content[0].text


llm_service = LLMService()
