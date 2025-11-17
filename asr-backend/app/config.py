"""
Application configuration using Pydantic settings.
Loads environment variables and provides typed configuration access.
"""
from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field, validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    environment: str = Field(default="development", description="Environment (development/production)")
    debug: bool = Field(default=True, description="Debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    # CORS Settings
    cors_origins: List[str] = Field(
        default=["http://localhost:3000", "chrome-extension://*"],
        description="Allowed CORS origins"
    )
    cors_credentials: bool = Field(default=True, description="Allow credentials in CORS")

    # Whisper Model Configuration
    whisper_model_size: str = Field(
        default="base",
        description="Whisper model size (tiny/base/small/medium/large-v3)"
    )
    whisper_device: str = Field(default="cpu", description="Device for Whisper (cpu/cuda)")
    whisper_compute_type: str = Field(
        default="int8",
        description="Compute type (float16/int8)"
    )
    whisper_cpu_threads: int = Field(default=4, description="CPU threads for Whisper")
    whisper_num_workers: int = Field(default=1, description="Number of worker threads")

    # Audio Processing
    audio_sample_rate: int = Field(default=16000, description="Target sample rate (Hz)")
    audio_chunk_duration_ms: int = Field(default=1000, description="Audio chunk duration (ms)")
    audio_buffer_size_sec: int = Field(default=5, description="Audio buffer size (seconds)")
    audio_overlap_sec: int = Field(default=2, description="Overlap for processing (seconds)")

    # VAD Configuration
    vad_enabled: bool = Field(default=True, description="Enable Voice Activity Detection")
    vad_min_silence_ms: int = Field(default=500, description="Minimum silence duration (ms)")

    # Redis Configuration
    redis_host: str = Field(default="localhost", description="Redis host")
    redis_port: int = Field(default=6379, description="Redis port")
    redis_db: int = Field(default=0, description="Redis database number")
    redis_password: str = Field(default="", description="Redis password")
    session_ttl_hours: int = Field(default=24, description="Session TTL in hours")

    # WebSocket Configuration
    ws_max_connections: int = Field(default=100, description="Max WebSocket connections")
    ws_heartbeat_interval: int = Field(default=30, description="Heartbeat interval (seconds)")

    # Storage
    transcript_storage_path: str = Field(
        default="./data/transcripts",
        description="Path for transcript storage"
    )
    max_session_duration_hours: int = Field(
        default=12,
        description="Maximum session duration"
    )

    @validator("whisper_model_size")
    def validate_model_size(cls, v):
        """Validate Whisper model size."""
        valid_sizes = ["tiny", "base", "small", "medium", "large-v3"]
        if v not in valid_sizes:
            raise ValueError(f"Model size must be one of {valid_sizes}")
        return v

    @validator("whisper_device")
    def validate_device(cls, v):
        """Validate device selection."""
        if v not in ["cpu", "cuda"]:
            raise ValueError("Device must be 'cpu' or 'cuda'")
        return v

    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        return v.upper()

    @property
    def redis_url(self) -> str:
        """Construct Redis URL."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment.lower() == "production"

    class Config:
        """Pydantic config."""
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
