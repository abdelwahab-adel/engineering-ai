# Engineering AI Copilot

مساعد هندسي ذكي مبني على Claude API + RAG System.

## المعمارية

```
Frontend (Next.js)
    ↓
FastAPI Backend
    ├── LLM Service     → Claude API (streaming)
    ├── RAG Service     → ChromaDB + Embeddings
    ├── File Parser     → PyMuPDF + Tesseract OCR
    └── File Storage    → MinIO (S3-compatible)
         ↓
PostgreSQL + Redis + ChromaDB
```

## التشغيل السريع

### 1. المتطلبات

- Docker + Docker Compose
- مفتاح Anthropic API

### 2. إعداد المتغيرات

```bash
cp .env.example .env
# ثم عدّل .env وضع مفتاح Anthropic الخاص بك:
# ANTHROPIC_API_KEY=sk-ant-...
```

### 3. تشغيل كامل المشروع

```bash
docker-compose up --build
```

الخدمات ستعمل على:
- Frontend:  http://localhost:3000
- Backend:   http://localhost:8000
- API Docs:  http://localhost:8000/docs
- MinIO:     http://localhost:9001  (user: minioadmin / pass: minioadmin)
- ChromaDB:  http://localhost:8001

### 4. التشغيل بدون Docker (تطوير)

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (في terminal آخر)
cd frontend
npm install
npm run dev
```

## API Endpoints

### Auth
| Method | Endpoint | الوصف |
|--------|----------|-------|
| POST | /api/auth/register | إنشاء حساب |
| POST | /api/auth/login | تسجيل الدخول |

### Chat
| Method | Endpoint | الوصف |
|--------|----------|-------|
| POST | /api/chat/ | إرسال رسالة (streaming) |
| GET | /api/chat/modules | قائمة الوحدات الهندسية |

### Upload
| Method | Endpoint | الوصف |
|--------|----------|-------|
| POST | /api/upload/ | رفع ملف PDF/Excel/صورة |
| DELETE | /api/upload/{project_id}/{doc_id} | حذف ملف |

### Projects
| Method | Endpoint | الوصف |
|--------|----------|-------|
| GET | /api/projects/ | قائمة المشاريع |
| POST | /api/projects/ | إنشاء مشروع |
| DELETE | /api/projects/{id} | حذف مشروع |

## مثال استخدام API

```javascript
// 1. تسجيل الدخول
const { access_token } = await fetch('/api/auth/login', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: 'eng@example.com', password: 'pass' })
}).then(r => r.json());

// 2. إرسال سؤال هندسي (streaming)
const res = await fetch('/api/chat/', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${access_token}`
  },
  body: JSON.stringify({
    messages: [{ role: 'user', content: 'احسب حمل عمود 40x40 سم بتسليح 8Ø16' }],
    module: 'civil',   // civil | electrical | boq | site | drawings
    stream: true
  })
});

// 3. رفع ملف PDF وفهرسته
const form = new FormData();
form.append('file', pdfFile);
form.append('project_id', 'uuid-here');
await fetch('/api/upload/', {
  method: 'POST',
  headers: { 'Authorization': `Bearer ${access_token}` },
  body: form
});
```

## الوحدات الهندسية المتاحة

| ID | الاسم | التخصص |
|----|-------|---------|
| civil | مدني وإنشائي | خرسانة، أساسات، كميات |
| electrical | كهرباء وميكانيكا | أحمال، كابلات، HVAC |
| boq | BOQ وكميات | جداول الكميات والتسعير |
| drawings | تحليل المخططات | OCR، استخراج البيانات |
| site | مساعد الموقع | تنفيذ، سلامة، جودة |

## الخطوات القادمة

- [ ] Phase 2: تحليل الرسومات بـ Computer Vision (YOLO)
- [ ] Phase 3: توليد BOQ تلقائي من المخططات
- [ ] Phase 4: Fine-tuning على بيانات هندسية مصرية
- [ ] Phase 5: Voice AI لمهندسي الموقع
