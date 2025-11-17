"""
Session management models for tracking transcription sessions.
"""
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
import uuid


class SessionStatus(str, Enum):
    """Session status states."""
    INITIALIZING = "initializing"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"


class SessionConfig(BaseModel):
    """Configuration for a transcription session."""

    language: str = Field(default="en", description="Target language (or 'auto' for detection)")
    model_size: str = Field(default="base", description="Whisper model size")
    enable_vad: bool = Field(default=True, description="Enable Voice Activity Detection")
    beam_size: int = Field(default=5, description="Beam search size", ge=1, le=10)
    temperature: float = Field(default=0.0, description="Sampling temperature", ge=0, le=1)

    class Config:
        """Pydantic config."""
        json_schema_extra = {
            "example": {
                "language": "en",
                "model_size": "base",
                "enable_vad": True,
                "beam_size": 5,
                "temperature": 0.0
            }
        }


class Session(BaseModel):
    """Transcription session state."""

    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: SessionStatus = Field(default=SessionStatus.INITIALIZING)
    config: SessionConfig = Field(default_factory=SessionConfig)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = Field(None, description="When transcription started")
    ended_at: Optional[datetime] = Field(None, description="When session ended")
    last_activity: datetime = Field(default_factory=datetime.utcnow)

    # Statistics
    chunks_processed: int = Field(default=0, description="Number of audio chunks processed")
    segments_generated: int = Field(default=0, description="Number of transcript segments")
    total_audio_duration: float = Field(default=0.0, description="Total audio duration (seconds)")

    # Client information
    client_id: Optional[str] = Field(None, description="Client identifier")
    user_agent: Optional[str] = Field(None, description="Client user agent")

    # Error tracking
    error_count: int = Field(default=0, description="Number of errors encountered")
    last_error: Optional[str] = Field(None, description="Last error message")

    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    def mark_started(self):
        """Mark session as started."""
        self.status = SessionStatus.ACTIVE
        self.started_at = datetime.utcnow()
        self.last_activity = datetime.utcnow()

    def mark_completed(self):
        """Mark session as completed."""
        self.status = SessionStatus.COMPLETED
        self.ended_at = datetime.utcnow()
        self.last_activity = datetime.utcnow()

    def mark_error(self, error_message: str):
        """Mark session as errored."""
        self.status = SessionStatus.ERROR
        self.error_count += 1
        self.last_error = error_message
        self.last_activity = datetime.utcnow()

    def update_activity(self):
        """Update last activity timestamp."""
        self.last_activity = datetime.utcnow()

    def increment_chunks(self):
        """Increment processed chunk count."""
        self.chunks_processed += 1
        self.update_activity()

    def increment_segments(self):
        """Increment generated segment count."""
        self.segments_generated += 1
        self.update_activity()

    @property
    def duration_seconds(self) -> float:
        """Calculate session duration in seconds."""
        if not self.started_at:
            return 0.0
        end_time = self.ended_at or datetime.utcnow()
        return (end_time - self.started_at).total_seconds()

    @property
    def is_active(self) -> bool:
        """Check if session is currently active."""
        return self.status == SessionStatus.ACTIVE

    class Config:
        """Pydantic config."""
        use_enum_values = True
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "active",
                "config": {
                    "language": "en",
                    "model_size": "base"
                },
                "chunks_processed": 42,
                "segments_generated": 15
            }
        }
