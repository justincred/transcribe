"""
REST API endpoints for transcript management.
Provides HTTP endpoints for retrieving and exporting transcripts.
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import PlainTextResponse, FileResponse
from pydantic import BaseModel

from ..models.transcript import TranscriptResponse, TranscriptExportFormat
from ..models.session import Session
from ..storage.redis_client import RedisClient
from ..storage.transcript_store import TranscriptStore
from ..services.transcript_assembler import TranscriptAssembler
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Create router
router = APIRouter(prefix="/api", tags=["transcripts"])

# Initialize services
redis_client = RedisClient()
transcript_store = TranscriptStore()
transcript_assembler = TranscriptAssembler()


class ExportRequest(BaseModel):
    """Request model for transcript export."""
    format: TranscriptExportFormat = TranscriptExportFormat.TXT


@router.get("/health")
async def health_check():
    """
    Health check endpoint.

    Returns:
        Service health status
    """
    try:
        # Check Redis connection
        if not redis_client.is_connected:
            await redis_client.connect()

        redis_status = "connected" if redis_client.is_connected else "disconnected"

        # Check if Whisper is loaded (from WebSocket module)
        from ..api.websocket import whisper_service
        whisper_status = "loaded" if whisper_service.is_loaded else "not_loaded"

        return {
            "status": "healthy",
            "redis": redis_status,
            "whisper": whisper_status,
            "model_info": whisper_service.get_model_info()
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return {
            "status": "unhealthy",
            "error": str(e)
        }


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """
    Get session information.

    Args:
        session_id: Session identifier

    Returns:
        Session details

    Raises:
        HTTPException: If session not found
    """
    try:
        session = await redis_client.get_session(session_id)

        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session {session_id} not found"
            )

        # Get statistics from transcript assembler
        stats = transcript_assembler.get_statistics(session_id)

        return {
            "session": session.model_dump(),
            "statistics": stats
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving session: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve session"
        )


@router.get("/sessions/{session_id}/transcript", response_model=TranscriptResponse)
async def get_transcript(session_id: str):
    """
    Get full transcript for a session.

    Args:
        session_id: Session identifier

    Returns:
        TranscriptResponse with all segments

    Raises:
        HTTPException: If transcript not found
    """
    try:
        # Try to load from storage first
        transcript = await transcript_store.load_transcript(session_id)

        # If not in storage, build from assembler (for active sessions)
        if not transcript:
            segments = transcript_assembler.get_session_segments(session_id)

            if not segments:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Transcript not found for session {session_id}"
                )

            transcript = TranscriptResponse(
                session_id=session_id,
                segments=segments
            )
            transcript.update_full_text()

        return transcript

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving transcript: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve transcript"
        )


@router.post("/sessions/{session_id}/export")
async def export_transcript(session_id: str, request: ExportRequest):
    """
    Export transcript in specified format.

    Args:
        session_id: Session identifier
        request: Export request with format

    Returns:
        Formatted transcript as downloadable file

    Raises:
        HTTPException: If export fails
    """
    try:
        # Export transcript
        exported_content = await transcript_store.export_transcript(
            session_id,
            request.format
        )

        if not exported_content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Could not export transcript for session {session_id}"
            )

        # Determine content type and filename
        content_types = {
            TranscriptExportFormat.TXT: "text/plain",
            TranscriptExportFormat.MARKDOWN: "text/markdown",
            TranscriptExportFormat.SRT: "application/x-subrip",
            TranscriptExportFormat.JSON: "application/json"
        }

        extensions = {
            TranscriptExportFormat.TXT: "txt",
            TranscriptExportFormat.MARKDOWN: "md",
            TranscriptExportFormat.SRT: "srt",
            TranscriptExportFormat.JSON: "json"
        }

        content_type = content_types.get(request.format, "text/plain")
        extension = extensions.get(request.format, "txt")
        filename = f"transcript_{session_id}.{extension}"

        return Response(
            content=exported_content,
            media_type=content_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting transcript: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to export transcript"
        )


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """
    Delete session and associated transcript.

    Args:
        session_id: Session identifier

    Returns:
        Deletion confirmation

    Raises:
        HTTPException: If deletion fails
    """
    try:
        # Delete from Redis
        session_deleted = await redis_client.delete_session(session_id)

        # Delete transcript
        transcript_deleted = await transcript_store.delete_transcript(session_id)

        # Clear from assembler
        assembler_cleared = transcript_assembler.clear_session(session_id)

        return {
            "deleted": True,
            "session_id": session_id,
            "details": {
                "session_deleted": session_deleted,
                "transcript_deleted": transcript_deleted,
                "assembler_cleared": assembler_cleared
            }
        }

    except Exception as e:
        logger.error(f"Error deleting session: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete session"
        )


@router.get("/sessions")
async def list_sessions():
    """
    List all active sessions.

    Returns:
        List of active session IDs and metadata
    """
    try:
        # Get active sessions from Redis
        session_ids = await redis_client.get_all_session_ids()

        sessions = []
        for sid in session_ids:
            session = await redis_client.get_session(sid)
            if session:
                stats = transcript_assembler.get_statistics(sid)
                sessions.append({
                    "session_id": sid,
                    "status": session.status,
                    "created_at": session.created_at.isoformat(),
                    "duration": session.duration_seconds,
                    "statistics": stats
                })

        return {
            "count": len(sessions),
            "sessions": sessions
        }

    except Exception as e:
        logger.error(f"Error listing sessions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list sessions"
        )


@router.get("/transcripts")
async def list_transcripts():
    """
    List all stored transcripts.

    Returns:
        List of transcript metadata
    """
    try:
        transcripts = await transcript_store.list_all_transcripts()

        return {
            "count": len(transcripts),
            "transcripts": transcripts
        }

    except Exception as e:
        logger.error(f"Error listing transcripts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list transcripts"
        )
