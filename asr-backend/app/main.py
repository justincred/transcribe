"""
Main FastAPI application entry point.
Configures routes, middleware, and lifecycle events.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .api import transcripts
from .api.websocket import handle_websocket, redis_client, whisper_service
from .utils.logger import setup_logging, get_logger

# Setup logging
setup_logging(
    log_level=settings.log_level,
    use_json=settings.is_production
)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown tasks.
    """
    # Startup
    logger.info("Starting Live Transcribe ASR Backend")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Whisper Model: {settings.whisper_model_size}")
    logger.info(f"Device: {settings.whisper_device}")

    # Connect to Redis
    logger.info("Connecting to Redis...")
    redis_connected = await redis_client.connect()
    if redis_connected:
        logger.info("Redis connected successfully")
    else:
        logger.warning("Redis connection failed - session management may be limited")

    # Pre-load Whisper model if configured
    if not settings.debug:
        logger.info("Pre-loading Whisper model...")
        model_loaded = await whisper_service.load_model()
        if model_loaded:
            logger.info("Whisper model loaded successfully")
        else:
            logger.error("Failed to load Whisper model")

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Shutting down Live Transcribe ASR Backend")

    # Cleanup Whisper service
    await whisper_service.shutdown()

    # Disconnect Redis
    await redis_client.disconnect()

    logger.info("Application shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="Live Transcribe ASR Backend",
    description="Real-time audio transcription service using OpenAI Whisper",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins if not settings.debug else ["*"],
    allow_credentials=settings.cors_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include routers
app.include_router(transcripts.router)


# WebSocket endpoint
@app.websocket("/ws/transcribe")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time transcription.

    The client should:
    1. Connect to this endpoint
    2. Send start_session message with config
    3. Stream audio chunks as binary messages
    4. Receive transcript segments as JSON messages
    5. Send stop_session when done
    """
    await handle_websocket(websocket)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Live Transcribe ASR Backend",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "websocket": "/ws/transcribe",
            "health": "/api/health",
            "docs": "/docs" if settings.debug else "disabled"
        },
        "model": {
            "size": settings.whisper_model_size,
            "device": settings.whisper_device,
            "loaded": whisper_service.is_loaded
        }
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.debug else "An error occurred"
        }
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )
