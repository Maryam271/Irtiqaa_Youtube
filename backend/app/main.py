from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.database import engine, Base
from app.routes import auth, video, jobs
from app.chat_endpoint import router as chat_router
import sentry_sdk
from app.config import settings

if getattr(settings, "SENTRY_DSN", None):
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        traces_sample_rate=1.0,
    )

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables in the SQLite database automatically on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(title="YouTube Learning Web App Backend", lifespan=lifespan)

# CORS Middleware for React frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production if needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(video.router)
app.include_router(jobs.router)
app.include_router(chat_router, prefix="/api")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
