import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()  # Load .env file
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from beanie import init_beanie
from contextlib import asynccontextmanager
from pymongo import AsyncMongoClient

from app.api import api_router
from app.storage import ensure_local, init_storage
from app.models.user import User
from app.models.course import Course, Topic
from app.models.assignment import Assignment, Submission
from app.models.quiz import Quiz, QuizResult
from app.models.calendar_event import CalendarEvent
from app.models.enrollment import Enrollment
from app.models.chat_session import ChatSession
from app.rag.store import DocChunk
from app.models.study_doc import StudyDoc

# MongoDB connection URL
def _clean_mongo_url(raw: str) -> str:
    """Tolerate common copy-paste mistakes in MONGO_URL: quotes, spaces, invisible characters,
    or the whole "MONGO_URL=..." line pasted as the value."""
    url = raw or ""
    for invisible in ("\ufeff", "\u200b", "\u200c", "\u200d", "\u00a0", "\u2060"):
        url = url.replace(invisible, "")
    url = url.strip().strip("\"'\u201c\u201d\u2018\u2019").strip()
    if url.upper().startswith("MONGO_URL="):
        url = url.split("=", 1)[1].strip().strip("\"'\u201c\u201d\u2018\u2019").strip()
    return url or "mongodb://localhost:27017"


MONGO_URL = _clean_mongo_url(os.getenv("MONGO_URL", ""))
if not MONGO_URL.startswith(("mongodb://", "mongodb+srv://")):
    # Only the first characters are shown, so the password never appears in the logs.
    print(f"[Startup] MONGO_URL must start with mongodb+srv:// but starts with {MONGO_URL[:14]!r}")
PUBLIC_API_BASE_URL = os.getenv("PUBLIC_API_BASE_URL", "http://127.0.0.1:8001")
DATABASE_NAME = "asc_db"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    client = AsyncMongoClient(MONGO_URL)
    init_storage(client[DATABASE_NAME])
    await init_beanie(database=client[DATABASE_NAME], document_models=[
        User, Course, Topic, Assignment, Submission, Quiz, QuizResult, Enrollment, CalendarEvent, ChatSession, DocChunk, StudyDoc
    ])
    # Backfill course_id on existing CalendarEvents that don't have it
    try:
        legacy_events = await CalendarEvent.find(
            {"$or": [{"course_id": ""}, {"course_id": {"$exists": False}}]},
            fetch_links=True
        ).to_list()
        for ev in legacy_events:
            if ev.course and hasattr(ev.course, 'id'):
                ev.course_id = str(ev.course.id)
                await ev.save()
                print(f"Backfilled course_id for event: {ev.title}")
    except Exception as e:
        print(f"Warning: course_id backfill skipped: {e}")

    # Resume study documents that were still processing when the server last stopped.
    import asyncio
    from app.api.study import process_document

    stuck = await StudyDoc.find(StudyDoc.status == "processing").to_list()
    for doc in stuck:
        asyncio.create_task(process_document(str(doc.id)))
    yield
    # Shutdown
    await client.close()

app = FastAPI(title="CleverClassRoom API", lifespan=lifespan)

# CORS middleware
origins = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
    "http://localhost:5173", # Common Vite port
]
# Deployed frontend address(es), e.g. FRONTEND_ORIGINS=https://cleverclassroom.vercel.app
origins += [o.strip().rstrip("/") for o in os.getenv("FRONTEND_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Exception Handler to ensure CORS headers are present on errors
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    from fastapi.responses import JSONResponse
    response = JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error", "error": str(exc)},
    )
    # Manually add CORS headers if the middleware didn't catch it
    origin = request.headers.get("origin")
    if origin in origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    return response

app.include_router(api_router, prefix="/api/v1")

@app.get("/uploads/{file_path:path}")
async def serve_upload(file_path: str):
    """Serve an uploaded file, restoring it from MongoDB if the host's disk was wiped."""
    from fastapi import HTTPException

    local = await ensure_local(file_path)
    if local is None or not local.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(local)


@app.get("/")
async def root():
    return {"message": "Welcome to CleverClassRoom API"}


