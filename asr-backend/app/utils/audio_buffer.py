"""
Audio buffer management for streaming transcription.
Implements circular buffer and sliding window for audio chunk processing.
"""
from typing import Optional, List
from collections import deque
import numpy as np
from datetime import datetime
import asyncio
from ..utils.logger import get_logger

logger = get_logger(__name__)


class CircularBuffer:
    """
    Thread-safe circular buffer for audio data.
    Maintains a fixed-size buffer with automatic overflow handling.
    """

    def __init__(self, max_size_seconds: int, sample_rate: int):
        """
        Initialize circular buffer.

        Args:
            max_size_seconds: Maximum buffer size in seconds
            sample_rate: Audio sample rate (Hz)
        """
        self.max_size_samples = max_size_seconds * sample_rate
        self.sample_rate = sample_rate
        self.buffer: deque = deque(maxlen=self.max_size_samples)
        self.lock = asyncio.Lock()
        self._total_samples_added = 0

    async def append(self, audio_data: np.ndarray) -> int:
        """
        Append audio data to buffer.

        Args:
            audio_data: NumPy array of audio samples

        Returns:
            Number of samples currently in buffer
        """
        async with self.lock:
            # Flatten audio data if multi-channel
            if len(audio_data.shape) > 1:
                audio_data = audio_data.flatten()

            # Extend buffer (deque handles overflow automatically)
            self.buffer.extend(audio_data)
            self._total_samples_added += len(audio_data)

            return len(self.buffer)

    async def get_samples(self, num_samples: Optional[int] = None) -> np.ndarray:
        """
        Get samples from buffer without removing them.

        Args:
            num_samples: Number of samples to retrieve (None = all)

        Returns:
            NumPy array of audio samples
        """
        async with self.lock:
            if num_samples is None:
                return np.array(self.buffer)
            else:
                # Get last N samples
                samples_to_get = min(num_samples, len(self.buffer))
                return np.array(list(self.buffer)[-samples_to_get:])

    async def get_and_clear(self, num_samples: Optional[int] = None) -> np.ndarray:
        """
        Get samples and clear them from buffer.

        Args:
            num_samples: Number of samples to retrieve and clear

        Returns:
            NumPy array of audio samples
        """
        async with self.lock:
            if num_samples is None:
                samples = np.array(self.buffer)
                self.buffer.clear()
            else:
                samples_to_get = min(num_samples, len(self.buffer))
                samples = np.array(list(self.buffer)[-samples_to_get:])
                # Remove the retrieved samples
                for _ in range(samples_to_get):
                    self.buffer.pop()

            return samples

    async def clear(self):
        """Clear all data from buffer."""
        async with self.lock:
            self.buffer.clear()

    @property
    def size(self) -> int:
        """Get current buffer size in samples."""
        return len(self.buffer)

    @property
    def duration_seconds(self) -> float:
        """Get current buffer duration in seconds."""
        return len(self.buffer) / self.sample_rate

    @property
    def total_samples_added(self) -> int:
        """Get total number of samples added to buffer."""
        return self._total_samples_added


class AudioBuffer:
    """
    High-level audio buffer manager with sliding window support.
    Handles overlap processing for continuous transcription.
    """

    def __init__(
        self,
        sample_rate: int,
        buffer_size_seconds: int,
        overlap_seconds: int,
        chunk_duration_seconds: float
    ):
        """
        Initialize audio buffer manager.

        Args:
            sample_rate: Audio sample rate (Hz)
            buffer_size_seconds: Total buffer size in seconds
            overlap_seconds: Overlap duration for sliding window
            chunk_duration_seconds: Minimum chunk duration for processing
        """
        self.sample_rate = sample_rate
        self.buffer_size_seconds = buffer_size_seconds
        self.overlap_seconds = overlap_seconds
        self.chunk_duration_seconds = chunk_duration_seconds

        # Calculate sample counts
        self.overlap_samples = int(overlap_seconds * sample_rate)
        self.min_chunk_samples = int(chunk_duration_seconds * sample_rate)

        # Main circular buffer
        self.circular_buffer = CircularBuffer(buffer_size_seconds, sample_rate)

        # Track last processed position to handle overlap
        self.last_processed_samples: Optional[np.ndarray] = None
        self.last_processed_timestamp: Optional[datetime] = None

        # Statistics
        self.chunks_processed = 0
        self.total_duration_processed = 0.0

        logger.info(
            f"AudioBuffer initialized: sample_rate={sample_rate}, "
            f"buffer_size={buffer_size_seconds}s, overlap={overlap_seconds}s"
        )

    async def add_audio(self, audio_data: np.ndarray) -> bool:
        """
        Add audio data to buffer.

        Args:
            audio_data: NumPy array of audio samples

        Returns:
            True if buffer is ready for processing
        """
        await self.circular_buffer.append(audio_data)
        return await self.is_ready_for_processing()

    async def is_ready_for_processing(self) -> bool:
        """
        Check if buffer has enough data for processing.

        Returns:
            True if buffer contains minimum required samples
        """
        return self.circular_buffer.size >= self.min_chunk_samples

    async def get_processing_chunk(self) -> Optional[np.ndarray]:
        """
        Get audio chunk for processing with overlap handling.

        Returns:
            NumPy array of audio samples, or None if not ready
        """
        if not await self.is_ready_for_processing():
            return None

        # Get all available samples
        samples = await self.circular_buffer.get_samples()

        # If we have previous overlap, prepend it
        if self.last_processed_samples is not None and len(self.last_processed_samples) > 0:
            samples = np.concatenate([self.last_processed_samples, samples])

        # Store overlap for next processing
        if len(samples) > self.overlap_samples:
            self.last_processed_samples = samples[-self.overlap_samples:]
        else:
            self.last_processed_samples = samples.copy()

        self.last_processed_timestamp = datetime.utcnow()
        self.chunks_processed += 1
        self.total_duration_processed += len(samples) / self.sample_rate

        return samples

    async def clear_processed(self):
        """Clear buffer after successful processing."""
        # Clear main buffer but keep overlap
        await self.circular_buffer.clear()

    async def clear_all(self):
        """Clear all buffers including overlap."""
        await self.circular_buffer.clear()
        self.last_processed_samples = None
        self.last_processed_timestamp = None

    @property
    def current_duration(self) -> float:
        """Get current buffer duration in seconds."""
        return self.circular_buffer.duration_seconds

    @property
    def statistics(self) -> dict:
        """Get buffer statistics."""
        return {
            "chunks_processed": self.chunks_processed,
            "total_duration_processed": self.total_duration_processed,
            "current_buffer_duration": self.current_duration,
            "total_samples_added": self.circular_buffer.total_samples_added,
            "last_processed_timestamp": self.last_processed_timestamp.isoformat()
            if self.last_processed_timestamp else None
        }
