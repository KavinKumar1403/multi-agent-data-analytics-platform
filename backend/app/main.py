import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import auth, files, chat, reports

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app.main")

# Ensure static directories exist
os.makedirs("static/uploads", exist_ok=True)
os.makedirs("static/reports", exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up Multi-Agent Platform Backend...")
    # Initialize the database and create tables
    init_db()
    yield
    logger.info("Shutting down Multi-Agent Platform Backend...")

app = FastAPI(
    title="Multi-Agent Data Analytics Platform API",
    description="Backend API for Natural Language Data Analytics, Ingestion, SQL Generation, and Reporting.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for local development (Next.js runs on port 3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, specify the actual domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files to serve uploaded data files and generated reports directly
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register routers
app.include_router(auth.router)
app.include_router(files.router)
app.include_router(chat.router)
app.include_router(reports.router)

@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "Multi-Agent Data Analytics Platform",
        "documentation": "/docs"
    }
