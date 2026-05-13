# AI-Powered Document & Multimedia Q&A

Upload PDFs, audio, and video files and chat with an AI that answers questions, summarizes content, and cites exact timestamps in media files.

## Features

- **Document Q&A** — Ask questions about uploaded PDFs and get answers with page citations
- **Audio / Video Transcription** — Groq Whisper (`whisper-large-v3`) transcribes media files with segment-level timestamps
- **Semantic Search** — FAISS vector index with `sentence-transformers/all-MiniLM-L6-v2` embeddings (384-dim)
- **Streaming Chat** — Server-Sent Events stream tokens from Groq `llama-3.3-70b-versatile` in real time
- **Timestamp Navigation** — Click a citation chip in chat → media player seeks to that moment
- **Document Summaries** — Map-reduce summarisation with key topic extraction
- **Rate Limiting** — Sliding-window Redis rate limiter per user per route
- **Google OAuth** — Optional social login via Authlib
- **Full Test Suite** — 104 backend tests (95%+ coverage) · 49 frontend tests (97%+ coverage)

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| LLM | Groq `llama-3.3-70b-versatile` via `langchain-groq` |
| Transcription | Groq `whisper-large-v3` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (384-dim, local) |
| Vector Store | FAISS (`IndexFlatIP`) |
| Backend | FastAPI 0.111 · Python 3.11 · Pydantic v2 |
| Database | MongoDB 7 (Motor async driver) |
| Cache / Rate-limit | Redis 7 |
| Auth | JWT (python-jose) + Google OAuth2 (Authlib) |
| Frontend | React 18 · TypeScript · Vite · Tailwind CSS |
| State | Zustand |
| Routing | React Router v6 |
| Media | ReactPlayer |
| CI/CD | GitHub Actions (5-job pipeline) |
| Containers | Docker Compose (4 services) |
| Cloud (optional) | AWS ECS Fargate · ECR · Secrets Manager |

---

## Folder Structure

```
ai-multimedia-qa/
├── .env                          # Local secrets (not committed)
├── .env.example                  # Template — copy to .env
├── .gitignore
├── docker-compose.yml            # 4 services: backend, frontend, mongodb, redis
├── CLAUDE.md                     # AI assistant conventions for this repo
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt          # Production deps
│   ├── requirements-test.txt     # Test deps (pytest, fakeredis, mongomock-motor…)
│   ├── .env                      # Copy of root .env (for local uvicorn)
│   │
│   ├── app/
│   │   ├── main.py               # FastAPI app, lifespan, CORS, router registration
│   │   │
│   │   ├── api/
│   │   │   ├── auth.py           # /api/v1/auth — register, login, me, refresh, Google OAuth
│   │   │   ├── upload.py         # /api/v1 — upload, list, get, delete, status + process_document bg task
│   │   │   ├── chat.py           # /api/v1/chat/stream (SSE), /chat/message, sessions
│   │   │   ├── summarize.py      # /api/v1/summarize/{doc_id}
│   │   │   └── timestamps.py     # /api/v1/timestamps/{doc_id} — get, search, topics
│   │   │
│   │   ├── core/
│   │   │   ├── config.py         # Pydantic BaseSettings — all env vars, singleton `settings`
│   │   │   ├── database.py       # Motor + Redis singletons, get_database / get_redis deps
│   │   │   ├── security.py       # bcrypt, JWT create/verify, get_current_user dep
│   │   │   ├── cache.py          # CacheService — get/set/delete with TTL prefixes
│   │   │   ├── rate_limiter.py   # Sliding-window Redis rate limiter (sorted sets)
│   │   │   └── dependencies.py   # get_vector_store, get_llm_service from app.state
│   │   │
│   │   ├── models/
│   │   │   ├── user.py           # UserCreate, UserInDB, UserResponse
│   │   │   ├── document.py       # DocumentInDB, DocumentResponse, DocumentStatus
│   │   │   ├── chat.py           # ChatMessage, ChatSession, ChatRequest
│   │   │   └── transcript.py     # TranscriptSegment, Transcript
│   │   │
│   │   ├── services/
│   │   │   ├── pdf_service.py         # PyMuPDF text extraction + chunking
│   │   │   ├── transcription.py       # Groq Whisper transcription + ffmpeg video→audio
│   │   │   ├── vector_store.py        # FAISS add/search/delete, sentence-transformers embeds
│   │   │   └── llm_service.py         # ChatGroq streaming Q&A, map-reduce summarise, timestamp search
│   │   │
│   │   └── utils/
│   │       └── helpers.py        # md5_hash, format_timestamp
│   │
│   └── tests/
│       ├── conftest.py           # Fixtures: mock_db, mock_redis, async_client, auth_client, factories
│       ├── test_auth.py          # 8 tests — register, login, me, token, refresh, Google
│       ├── test_upload.py        # 8 tests — file types, size limits, CRUD, status
│       ├── test_transcription.py # 4 tests — segments, ffmpeg, Redis cache, errors
│       ├── test_llm_service.py   # 5 tests — streaming, cache hit/miss, timestamps
│       ├── test_vector_store.py  # 3 tests — add, search, delete
│       ├── test_chat.py          # 4 tests — SSE format, cache, session persistence, 429
│       ├── test_timestamps.py    # 3 tests — get, search, topics
│       ├── test_rate_limiter.py  # 3 tests — under limit, over limit, retry-after
│       ├── test_pdf_service.py   # 3 tests — extract, chunk overlap, metadata
│       └── test_coverage_extras.py  # 63 tests — fills remaining coverage to ≥95%
│
├── frontend/
│   ├── Dockerfile                # Multi-stage: node:18-alpine builder + nginx:alpine
│   ├── nginx.conf                # SPA fallback + /api proxy with proxy_buffering off (SSE)
│   ├── vite.config.ts            # Vitest config: jsdom, coverage thresholds, setup file
│   ├── tailwind.config.js        # Theme: primary #1a1a2e, accent #e94560, surface #16213e
│   │
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx               # React Router v6 routes + ProtectedRoute wrapper
│   │   ├── vite-env.d.ts         # /// <reference types="vite/client" />
│   │   │
│   │   ├── config/
│   │   │   └── api.ts            # BASE_URL from VITE_API_URL env var
│   │   │
│   │   ├── types/
│   │   │   └── index.ts          # User, Document, TranscriptSegment, ChatMessage interfaces
│   │   │
│   │   ├── services/
│   │   │   └── api.ts            # Axios instance + streamChat() using fetch + eventsource-parser
│   │   │
│   │   ├── store/
│   │   │   ├── authStore.ts      # login, register, logout, loadUser, loginWithGoogle
│   │   │   ├── documentStore.ts  # uploadFile (with progress), fetchDocuments, pollDocumentStatus
│   │   │   ├── chatStore.ts      # sendMessage (SSE token accumulation), clearMessages
│   │   │   └── playerStore.ts    # targetTimestamp, setTargetTimestamp
│   │   │
│   │   ├── components/
│   │   │   ├── chat/
│   │   │   │   ├── ChatInterface.tsx   # SSE streaming chat, markdown rendering, timestamp chips
│   │   │   │   └── TimestampChip.tsx   # ▶ 0:12 chip — seeks player on click
│   │   │   ├── player/
│   │   │   │   ├── MediaPlayer.tsx     # ReactPlayer with seekTo on targetTimestamp change
│   │   │   │   └── TranscriptPanel.tsx # Segment list, search filter, active highlight, auto-scroll
│   │   │   ├── upload/
│   │   │   │   └── FileUploader.tsx    # react-dropzone, progress bar, 100MB / PDF/audio/video
│   │   │   └── layout/
│   │   │       └── ProtectedRoute.tsx  # Redirects to /login if no token
│   │   │
│   │   └── pages/
│   │       ├── LoginPage.tsx
│   │       ├── RegisterPage.tsx
│   │       ├── Dashboard.tsx     # Stats cards + recent documents list
│   │       ├── UploadPage.tsx    # FileUploader + DocumentList with action buttons
│   │       └── DocumentPage.tsx  # Grid: MediaPlayer+TranscriptPanel | ChatInterface
│   │
│   └── src/__tests__/
│       ├── setup.ts              # jest-dom import + scrollIntoView stub
│       ├── authStore.test.ts     # 6 tests
│       ├── documentStore.test.ts # 7 tests
│       ├── chatStore.test.ts     # 5 tests
│       ├── ChatInterface.test.tsx  # 10 tests
│       ├── FileUploader.test.tsx   # 7 tests
│       ├── TranscriptPanel.test.tsx # 7 tests
│       ├── MediaPlayer.test.tsx    # 3 tests
│       └── ProtectedRoute.test.tsx # 4 tests
│
├── infrastructure/
│   └── aws/
│       ├── ecs-task-definition.json  # Fargate task: backend (1vCPU/2GB) + frontend (0.25vCPU/0.5GB)
│       └── deploy.sh                 # Register new task def revision → update-service → wait stable
│
└── .github/
    └── workflows/
        ├── ci.yml          # Push to main/develop: backend-test, frontend-test, lint, build+push, deploy
        └── pr-checks.yml   # Every PR: backend-test, frontend-test, lint, Codecov comment
```

---

## Quick Start (Docker Compose)

```bash
# 1. Clone and configure
git clone <repo-url> && cd ai-multimedia-qa
cp .env.example .env
# Edit .env — set GROQ_API_KEY at minimum

# 2. Run all 4 services
docker compose up --build

# Frontend:  http://localhost:3000
# API docs:  http://localhost:8000/docs
# Backend:   http://localhost:8000
```

---

## Local Development

```bash
# Terminal 1 — MongoDB + Redis only
docker compose up mongodb redis

# Terminal 2 — Backend
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# API docs: http://localhost:8000/docs

# Terminal 3 — Frontend
cd frontend
npm install
npm run dev
# App: http://localhost:5173
```

> **Windows note:** Set `UPLOAD_DIR=C:/tmp/uploads` in `.env` and `mkdir C:\tmp\uploads`. Install ffmpeg via `winget install ffmpeg`.

---

## Environment Variables

Copy `.env.example` → `.env` and fill in:

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | **Yes** | Groq API key — used for LLM + Whisper |
| `MONGODB_URI` | Yes | `mongodb://localhost:27017` |
| `MONGODB_DB_NAME` | Yes | Database name, e.g. `multimedia_qa` |
| `REDIS_URL` | Yes | `redis://localhost:6379` |
| `SECRET_KEY` | Yes | 32-char random string for JWT signing |
| `UPLOAD_DIR` | Yes | File upload path (`C:/tmp/uploads` on Windows) |
| `GOOGLE_CLIENT_ID` | No | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | No | Google OAuth client secret |
| `ALLOWED_ORIGINS` | No | JSON array, e.g. `["http://localhost:3000"]` |
| `VITE_API_URL` | No | Frontend → backend URL (default `http://localhost:8000`) |

---

## API Reference

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/auth/register` | — | Create account |
| POST | `/api/v1/auth/login` | — | OAuth2 password flow → JWT |
| GET | `/api/v1/auth/me` | JWT | Current user profile |
| POST | `/api/v1/auth/refresh` | — | Refresh access token |
| GET | `/api/v1/auth/google` | — | Start Google OAuth flow |
| POST | `/api/v1/upload` | JWT | Upload PDF / audio / video |
| GET | `/api/v1/documents` | JWT | List user's documents |
| GET | `/api/v1/documents/{id}` | JWT | Get document |
| DELETE | `/api/v1/documents/{id}` | JWT | Delete document + vectors |
| GET | `/api/v1/documents/{id}/status` | JWT | Poll processing progress |
| POST | `/api/v1/chat/stream` | JWT | **SSE** — streaming Q&A |
| POST | `/api/v1/chat/message` | JWT | Non-streaming Q&A |
| GET | `/api/v1/chat/sessions` | JWT | List chat sessions |
| GET | `/api/v1/summarize/{id}` | JWT | Summarise document |
| GET | `/api/v1/timestamps/{id}` | JWT | All transcript segments |
| POST | `/api/v1/timestamps/{id}/search` | JWT | Semantic timestamp search |
| GET | `/api/v1/timestamps/{id}/topics` | JWT | Extract topic timestamps |
| GET | `/health` | — | MongoDB + Redis health check |

Interactive docs available at `http://localhost:8000/docs`.

---

## Testing

```bash
# Backend — 104 tests, ≥95% coverage
cd backend
pip install -r requirements-test.txt
pytest -v --tb=short

# Frontend — 49 tests, ≥97% coverage
cd frontend
npm run test:coverage

# Frontend build + type check
npm run build
```

---

## Rate Limits

| Endpoint | Limit |
|----------|-------|
| `POST /upload` | 10 uploads / hour |
| `POST /chat/stream` | 60 requests / hour |
| `GET /summarize/{id}` | 20 requests / hour |

Responses over limit return `HTTP 429` with a `Retry-After` header.

---

## CI/CD Pipeline (GitHub Actions)

**On push to `main` / `develop`** (`.github/workflows/ci.yml`):
1. `backend-test` — pytest with real MongoDB + Redis services, fails below 95% coverage
2. `frontend-test` — vitest coverage, fails below 90%
3. `lint` — ruff + mypy (backend), eslint + tsc (frontend)
4. `build-and-push` — builds Docker images and pushes to AWS ECR (main branch only)
5. `deploy` — registers new ECS task definition and triggers rolling deployment

**On every PR** (`.github/workflows/pr-checks.yml`): runs tests + lint + posts Codecov coverage comment.

Required secrets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `CODECOV_TOKEN`.

---

## Docker Compose Services

| Service | Image | Port | Notes |
|---------|-------|------|-------|
| `backend` | `./backend` | 8000 | Uvicorn 2 workers, named volumes for uploads + FAISS indices |
| `frontend` | `./frontend` | 3000→80 | nginx with SSE-safe proxy (`proxy_buffering off`) |
| `mongodb` | `mongo:7` | 27017 | Persistent volume, healthcheck via mongosh ping |
| `redis` | `redis:7-alpine` | 6379 | AOF persistence, healthcheck via redis-cli ping |

---

## AWS Deployment (Optional)

Infrastructure is defined in `infrastructure/aws/`:

- **`ecs-task-definition.json`** — Fargate task with backend (1 vCPU / 2 GB) + frontend (0.25 vCPU / 0.5 GB) containers. Secrets pulled from AWS Secrets Manager (`GROQ_API_KEY`, `MONGODB_URI`, `SECRET_KEY`) and Parameter Store (`REDIS_URL`). Logs to CloudWatch `/ecs/ai-qa`.
- **`deploy.sh`** — Fetches current task definition, updates image tags to `$IMAGE_TAG`, registers a new revision, calls `aws ecs update-service --force-new-deployment`, and waits for stability.
