import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router as api_router
from .websocket import router as voice_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("clinical_intelligence")

# Initialize FastAPI application with metadata
app = FastAPI(
    title="Pre-Visit AI Voice Intake Agent API",
    version="0.1.0",
    description=(
        "API service for conducting structured medical intake interviews "
        "with patients, validating answers, screening for red flags, and "
        "compiling physician-ready summaries."
    ),
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allowed for local development/MVP
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register the routers
app.include_router(api_router)
app.include_router(voice_router)


if __name__ == "__main__":
    import uvicorn

    logger.info("Starting FastAPI local development server...")
    uvicorn.run("src.api.main:app", host="0.0.0.0", port=8000, reload=True)
