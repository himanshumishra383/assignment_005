# Project: AI Multimedia Q&A

## Stack
- Backend: FastAPI, Python 3.11, MongoDB (Motor async), Redis, LangChain + OpenAI GPT-4o, Whisper ASR, FAISS
- Frontend: React 18, TypeScript, Vite, Tailwind CSS, Zustand, React Router v6
- Auth: JWT (python-jose) + Google OAuth2 (authlib)
- Containers: Docker Compose (4 services)

## Conventions
- All backend async I/O uses async/await
- Pydantic v2 models throughout
- Follow existing patterns in app/services/ before adding new services
- All tests go in backend/tests/ mirroring app/ module paths
- Frontend tests go in frontend/src/__tests__/
- Imports use absolute paths from app package root
- Never commit .env; use .env.example with empty values

## Key Paths
- Config singleton: backend/app/core/config.py → `settings`
- DB deps: backend/app/core/database.py → `get_database`, `get_redis`
- Auth dep: backend/app/core/security.py → `get_current_user`
- App-level singletons: backend/app/core/dependencies.py → `get_vector_store`, `get_llm_service`
- Vector store: backend/app/services/vector_store.py
- FAISS index files: ./faiss_indices/{document_id}.index
- Upload dir: ${UPLOAD_DIR} (env var), default /tmp/uploads

## Windows Notes
- ffmpeg must be on PATH (install via `choco install ffmpeg` or `winget install ffmpeg`)
- UPLOAD_DIR on Windows: set UPLOAD_DIR=C:/tmp/uploads in .env for local dev
- Use `filetype` library (pure Python) instead of python-magic for MIME detection
- asyncio.subprocess works on Windows (ProactorEventLoop is default in Python 3.11)
- Use pathlib.Path everywhere for cross-platform file paths
- venv activation on Windows: venv\Scripts\activate
