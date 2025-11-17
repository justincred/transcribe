"""
WebSocket endpoint for real-time audio streaming and transcription.
Handles bidirectional communication with browser extension.
"""
import asyncio
import json
from typing import Dict, Optional
from fastapi import WebSocket, WebSocketDisconnect, status
from datetime import datetime
import uuid

from ..models.session import Session, SessionStatus, SessionConfig
from ..models.transcript import (
    TranscriptResponse,
    TranscriptSegment,
    MessageType,
    TranscriptSegmentMessage,
    ErrorMessage,
    ProcessingStatusMessage
)
from ..services.audio_processor import AudioProcessor
from ..services.whisper_service import WhisperService
from ..services.transcript_assembler import TranscriptAssembler
from ..storage.redis_client import RedisClient
from ..storage.transcript_store import TranscriptStore
from ..utils.audio_buffer import AudioBuffer
from ..config import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.session_buffers: Dict[str, AudioBuffer] = {}
        self.session_offsets: Dict[str, float] = {}  # Track time offsets for continuity

    async def connect(self, websocket: WebSocket, session_id: str):
        """Accept and register a new connection."""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        self.session_offsets[session_id] = 0.0

        # Initialize audio buffer for this session
        self.session_buffers[session_id] = AudioBuffer(
            sample_rate=settings.audio_sample_rate,
            buffer_size_seconds=settings.audio_buffer_size_sec,
            overlap_seconds=settings.audio_overlap_sec,
            chunk_duration_seconds=3.0  # Process every 3 seconds
        )

        logger.info(f"WebSocket connected: session_id={session_id}")

    def disconnect(self, session_id: str):
        """Remove connection and cleanup resources."""
        if session_id in self.active_connections:
            del self.active_connections[session_id]

        if session_id in self.session_buffers:
            del self.session_buffers[session_id]

        if session_id in self.session_offsets:
            del self.session_offsets[session_id]

        logger.info(f"WebSocket disconnected: session_id={session_id}")

    async def send_message(self, session_id: str, message: dict):
        """Send JSON message to client."""
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].send_json(message)
            except Exception as e:
                logger.error(f"Error sending message to {session_id}: {e}")

    async def send_segment(self, session_id: str, segment: TranscriptSegment):
        """Send transcript segment to client."""
        message = TranscriptSegmentMessage(
            session_id=session_id,
            segment=segment
        )
        await self.send_message(session_id, message.model_dump(mode='json'))

    async def send_error(self, session_id: str, code: str, error_message: str):
        """Send error message to client."""
        message = ErrorMessage(
            code=code,
            message=error_message
        )
        await self.send_message(session_id, message.model_dump(mode='json'))

    async def send_status(self, session_id: str, status_message: str, progress: Optional[float] = None):
        """Send processing status to client."""
        message = ProcessingStatusMessage(
            session_id=session_id,
            status=status_message,
            progress=progress
        )
        await self.send_message(session_id, message.model_dump(mode='json'))


# Global instances
connection_manager = ConnectionManager()
audio_processor = AudioProcessor()
whisper_service = WhisperService()
transcript_assembler = TranscriptAssembler()
redis_client = RedisClient()
transcript_store = TranscriptStore()


async def handle_websocket(websocket: WebSocket):
    """
    Main WebSocket handler for transcription sessions.

    Args:
        websocket: FastAPI WebSocket connection
    """
    session_id: Optional[str] = None
    session: Optional[Session] = None

    try:
        # Wait for initial start_session message
        initial_message = await websocket.receive_json()

        if initial_message.get("type") != MessageType.START_SESSION:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        # Extract session info
        session_id = initial_message.get("session_id") or str(uuid.uuid4())
        config_data = initial_message.get("config", {})
        session_config = SessionConfig(**config_data)

        # Create session
        session = Session(
            session_id=session_id,
            config=session_config,
            status=SessionStatus.INITIALIZING
        )

        # Connect WebSocket
        await connection_manager.connect(websocket, session_id)

        # Load Whisper model if needed
        if not whisper_service.is_loaded:
            await connection_manager.send_status(session_id, "Loading transcription model...")
            await whisper_service.load_model()

        # Mark session as active
        session.mark_started()
        await redis_client.save_session(session)

        # Send confirmation
        await connection_manager.send_message(session_id, {
            "type": MessageType.SESSION_STARTED,
            "session_id": session_id,
            "status": "ready"
        })

        logger.info(f"Session started: {session_id}")

        # Main message loop
        while True:
            try:
                # Receive message (can be JSON or binary)
                message = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=settings.ws_heartbeat_interval
                )

                if "text" in message:
                    # JSON message
                    await handle_json_message(session_id, session, json.loads(message["text"]))

                elif "bytes" in message:
                    # Binary audio chunk
                    await handle_audio_chunk(session_id, session, message["bytes"])

            except asyncio.TimeoutError:
                # Send heartbeat/keepalive
                await connection_manager.send_message(session_id, {
                    "type": MessageType.PONG,
                    "timestamp": datetime.utcnow().isoformat()
                })

    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {session_id}")

    except Exception as e:
        logger.error(f"Error in WebSocket handler: {e}", exc_info=True)
        if session_id:
            await connection_manager.send_error(
                session_id,
                "INTERNAL_ERROR",
                "An internal error occurred"
            )

    finally:
        # Cleanup
        if session_id:
            if session:
                session.mark_completed()
                await redis_client.save_session(session)

                # Save final transcript
                await save_session_transcript(session_id)

            connection_manager.disconnect(session_id)
            logger.info(f"Session ended: {session_id}")


async def handle_json_message(session_id: str, session: Session, message: dict):
    """
    Handle JSON control messages.

    Args:
        session_id: Session identifier
        session: Session object
        message: Parsed JSON message
    """
    message_type = message.get("type")

    if message_type == MessageType.STOP_SESSION:
        # Client requested stop
        logger.info(f"Stop requested for session {session_id}")
        session.mark_completed()
        await redis_client.save_session(session)

    elif message_type == MessageType.PING:
        # Respond to ping
        await connection_manager.send_message(session_id, {
            "type": MessageType.PONG,
            "timestamp": datetime.utcnow().isoformat()
        })

    else:
        logger.warning(f"Unknown message type: {message_type}")


async def handle_audio_chunk(session_id: str, session: Session, audio_data: bytes):
    """
    Process incoming audio chunk.

    Args:
        session_id: Session identifier
        session: Session object
        audio_data: Raw audio bytes (WebM/Opus)
    """
    try:
        # Get session buffer
        audio_buffer = connection_manager.session_buffers.get(session_id)
        if not audio_buffer:
            logger.error(f"No buffer found for session {session_id}")
            return

        # Process WebM chunk to audio array
        audio_array = await audio_processor.process_webm_chunk(audio_data)

        if audio_array is None or len(audio_array) == 0:
            logger.warning(f"Failed to process audio chunk for session {session_id}")
            return

        # Validate audio
        is_valid, error_msg = audio_processor.validate_audio(audio_array)
        if not is_valid:
            logger.warning(f"Invalid audio for session {session_id}: {error_msg}")
            return

        # Add to buffer
        await audio_buffer.add_audio(audio_array)
        session.increment_chunks()
        session.total_audio_duration += audio_processor.get_audio_duration(audio_array)

        # Check if buffer is ready for processing
        if await audio_buffer.is_ready_for_processing():
            # Process in background task to avoid blocking
            asyncio.create_task(process_audio_buffer(session_id, session))

    except Exception as e:
        logger.error(f"Error handling audio chunk: {e}", exc_info=True)
        await connection_manager.send_error(
            session_id,
            "AUDIO_PROCESSING_ERROR",
            f"Failed to process audio: {str(e)}"
        )


async def process_audio_buffer(session_id: str, session: Session):
    """
    Process accumulated audio buffer through Whisper.

    Args:
        session_id: Session identifier
        session: Session object
    """
    try:
        # Get buffer
        audio_buffer = connection_manager.session_buffers.get(session_id)
        if not audio_buffer:
            return

        # Get audio chunk for processing
        audio_chunk = await audio_buffer.get_processing_chunk()
        if audio_chunk is None:
            return

        logger.debug(
            f"Processing audio chunk for {session_id}: "
            f"duration={len(audio_chunk)/settings.audio_sample_rate:.2f}s"
        )

        # Transcribe
        segments = await whisper_service.transcribe_audio(
            audio_chunk,
            language=session.config.language,
            beam_size=session.config.beam_size,
            temperature=session.config.temperature,
            vad_filter=session.config.enable_vad
        )

        if not segments:
            logger.debug(f"No speech detected in chunk for {session_id}")
            return

        # Get current time offset
        time_offset = connection_manager.session_offsets.get(session_id, 0.0)

        # Deduplicate and add segments
        unique_segments = transcript_assembler.add_segments(
            session_id,
            segments,
            time_offset
        )

        # Update time offset for next chunk
        if segments:
            last_end = max(seg.end for seg in segments)
            connection_manager.session_offsets[session_id] = time_offset + last_end

        # Send segments to client
        for segment in unique_segments:
            await connection_manager.send_segment(session_id, segment)
            session.increment_segments()

        # Update session
        await redis_client.save_session(session)

        # Periodically save transcript
        if session.segments_generated % 10 == 0:
            await save_session_transcript(session_id)

    except Exception as e:
        logger.error(f"Error processing audio buffer: {e}", exc_info=True)
        await connection_manager.send_error(
            session_id,
            "TRANSCRIPTION_ERROR",
            f"Transcription failed: {str(e)}"
        )


async def save_session_transcript(session_id: str):
    """
    Save current transcript to storage.

    Args:
        session_id: Session identifier
    """
    try:
        # Get all segments
        segments = transcript_assembler.get_session_segments(session_id)

        if not segments:
            return

        # Create transcript response
        transcript = TranscriptResponse(
            session_id=session_id,
            segments=segments
        )
        transcript.update_full_text()

        # Save to storage
        await transcript_store.save_transcript(transcript)
        logger.debug(f"Saved transcript for session {session_id}")

    except Exception as e:
        logger.error(f"Error saving transcript: {e}", exc_info=True)
