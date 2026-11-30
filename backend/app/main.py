from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import Base, engine
import app.models  # noqa: F401
from app.routers import auth, customers, transactions, inventory, voice, reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure schema exists on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="DukaanSathi AI — API",
    description=(
        "Voice-First Business Management Copilot for Indian Small Retailers. "
        "'One voice command. Multiple business updates. Zero unnecessary typing.'"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Disposition",
        "X-Saved-PDF-Path",
        "X-PDF-Attachment-Method",
        "X-PDF-Clipboard-Copied",
        "X-WhatsApp-Url",
        "X-TTS-Engine",
    ],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "tagline": "Bolkar hisaab, bina rukawat dukaan.",
        "nlp_version": "2026-11-29-deduction-v2",
    }


app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(transactions.router)
app.include_router(inventory.router)
app.include_router(voice.router)
app.include_router(reports.router)
