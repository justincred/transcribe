"""
Transcript data models for segments, responses, and WebSocket messages.
"""
from typing import Optional, List, Any, Dict
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, validator
import uuid


class TranscriptSegment(BaseModel):
    """A single transcription segment with timing and confidence."""

    id: str = Field(default_factory=lambda: f"seg_{uuid.uuid4().hex[:8]}")
    start: float = Field(..., description="Start time in seconds", ge=0)
    end: float = Field(..., description="End time in seconds", ge=0)
    text: str = Field(..., description="Transcribed text", min_length=1)
    confidence: Optional[float] = Field(None, description="Confidence score", ge=0, le=1)
    is_final: bool = Field(default=True, description="Whether segment is finalized")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @validator("end")
    def validate_end_time(cls, v, values):
        """Ensure end time is after start time."""
        if "start" in values and v < values["start"]:
            raise ValueError("End time must be >= start time")
        return v

    class Config:
        """Pydantic config."""
        json_schema_extra = {
            "example": {
                "id": "seg_abc123",
                "start": 0.0,
                "end": 2.4,
                "text": "In this lecture we'll discuss neural networks",
                "confidence": 0.89,
                "is_final": True
            }
        }


class TranscriptResponse(BaseModel):
    """Full transcript response for a session."""

    session_id: str = Field(..., description="Unique session identifier")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    segments: List[TranscriptSegment] = Field(default_factory=list)
    full_text: str = Field(default="", description="Combined transcript text")
    duration: float = Field(default=0.0, description="Total duration in seconds", ge=0)
    word_count: int = Field(default=0, description="Total word count", ge=0)
    language: Optional[str] = Field(None, description="Detected language code")

    def update_full_text(self):
        """Regenerate full text from segments."""
        self.full_text = " ".join(seg.text for seg in self.segments)
        self.word_count = len(self.full_text.split())
        if self.segments:
            self.duration = max(seg.end for seg in self.segments)
        self.updated_at = datetime.utcnow()

    class Config:
        """Pydantic config."""
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "segments": [
                    {
                        "id": "seg_001",
                        "start": 0.0,
                        "end": 2.4,
                        "text": "Hello world",
                        "confidence": 0.95,
                        "is_final": True
                    }
                ],
                "full_text": "Hello world",
                "duration": 2.4,
                "word_count": 2
            }
        }


class TranscriptExportFormat(str, Enum):
    """Supported export formats."""
    TXT = "txt"
    MARKDOWN = "md"
    SRT = "srt"
    JSON = "json"


class MessageType(str, Enum):
    """WebSocket message types."""
    # Client -> Server
    START_SESSION = "start_session"
    AUDIO_CHUNK = "audio_chunk"
    STOP_SESSION = "stop_session"
    PING = "ping"

    # Server -> Client
    SESSION_STARTED = "session_started"
    TRANSCRIPT_SEGMENT = "transcript_segment"
    PROCESSING_STATUS = "processing_status"
    ERROR = "error"
    PONG = "pong"


class WebSocketMessage(BaseModel):
    """Base WebSocket message structure."""

    type: MessageType = Field(..., description="Message type")
    session_id: Optional[str] = Field(None, description="Session identifier")
    data: Optional[Dict[str, Any]] = Field(None, description="Message payload")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sequence: Optional[int] = Field(None, description="Sequence number for ordering")

    class Config:
        """Pydantic config."""
        use_enum_values = True


class StartSessionMessage(BaseModel):
    """Message to start a new transcription session."""

    type: MessageType = Field(default=MessageType.START_SESSION)
    session_id: str = Field(..., description="Unique session ID (UUID)")
    config: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {
            "language": "en",
            "model_size": "base"
        }
    )


class AudioChunkMessage(BaseModel):
    """Message containing audio chunk data."""

    type: MessageType = Field(default=MessageType.AUDIO_CHUNK)
    session_id: str = Field(..., description="Session identifier")
    sequence: int = Field(..., description="Chunk sequence number", ge=0)
    timestamp: float = Field(..., description="Client timestamp")
    # Note: actual audio data sent as binary WebSocket frame


class TranscriptSegmentMessage(BaseModel):
    """Message containing a transcription segment."""

    type: MessageType = Field(default=MessageType.TRANSCRIPT_SEGMENT)
    session_id: str = Field(..., description="Session identifier")
    segment: TranscriptSegment = Field(..., description="Transcription segment")


class ErrorMessage(BaseModel):
    """Error message."""

    type: MessageType = Field(default=MessageType.ERROR)
    code: str = Field(..., description="Error code")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")


class ProcessingStatusMessage(BaseModel):
    """Processing status update."""

    type: MessageType = Field(default=MessageType.PROCESSING_STATUS)
    session_id: str = Field(..., description="Session identifier")
    status: str = Field(..., description="Status message")
    progress: Optional[float] = Field(None, description="Progress percentage", ge=0, le=100)
