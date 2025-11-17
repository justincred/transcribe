"""
Whisper transcription service using faster-whisper for optimized performance.
Handles model loading, transcription, and result formatting.
"""
import asyncio
from typing import Optional, List, Dict, Any, AsyncIterator
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from faster_whisper import WhisperModel
from ..config import settings
from ..models.transcript import TranscriptSegment
from ..utils.logger import get_logger

logger = get_logger(__name__)


class WhisperService:
    """
    Whisper transcription service with async support.
    Uses faster-whisper for optimized inference.
    """

    def __init__(
        self,
        model_size: Optional[str] = None,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
        num_workers: int = 1
    ):
        """
        Initialize Whisper service.

        Args:
            model_size: Whisper model size (tiny/base/small/medium/large-v3)
            device: Device to use (cpu/cuda)
            compute_type: Compute type (float16/int8)
            num_workers: Number of worker threads for concurrent processing
        """
        self.model_size = model_size or settings.whisper_model_size
        self.device = device or settings.whisper_device
        self.compute_type = compute_type or settings.whisper_compute_type
        self.num_workers = num_workers

        # Model will be loaded lazily
        self.model: Optional[WhisperModel] = None
        self._model_loaded = False
        self._load_lock = asyncio.Lock()

        # Thread pool for CPU-bound transcription tasks
        self.executor = ThreadPoolExecutor(max_workers=num_workers)

        logger.info(
            f"WhisperService initialized: model={self.model_size}, "
            f"device={self.device}, compute_type={self.compute_type}"
        )

    async def load_model(self) -> bool:
        """
        Load Whisper model into memory.

        Returns:
            True if model loaded successfully
        """
        if self._model_loaded:
            return True

        async with self._load_lock:
            # Double-check after acquiring lock
            if self._model_loaded:
                return True

            try:
                logger.info(f"Loading Whisper model: {self.model_size}")

                # Load model in thread pool to avoid blocking
                loop = asyncio.get_event_loop()
                self.model = await loop.run_in_executor(
                    self.executor,
                    self._load_model_sync
                )

                self._model_loaded = True
                logger.info(f"Whisper model loaded successfully: {self.model_size}")
                return True

            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}", exc_info=True)
                return False

    def _load_model_sync(self) -> WhisperModel:
        """
        Synchronous model loading (runs in thread pool).

        Returns:
            Loaded WhisperModel instance
        """
        return WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
            cpu_threads=settings.whisper_cpu_threads,
            num_workers=self.num_workers
        )

    async def transcribe_audio(
        self,
        audio_array: np.ndarray,
        language: str = "en",
        beam_size: int = 5,
        temperature: float = 0.0,
        vad_filter: bool = True,
        initial_prompt: Optional[str] = None
    ) -> List[TranscriptSegment]:
        """
        Transcribe audio array to text segments.

        Args:
            audio_array: Audio data as float32 NumPy array (16kHz mono)
            language: Target language code (or None for auto-detection)
            beam_size: Beam search size (higher = better quality, slower)
            temperature: Sampling temperature (0 = greedy, >0 = sampling)
            vad_filter: Enable Voice Activity Detection
            initial_prompt: Optional prompt to guide transcription

        Returns:
            List of TranscriptSegment objects
        """
        # Ensure model is loaded
        if not self._model_loaded:
            await self.load_model()

        if not self._model_loaded:
            logger.error("Model not loaded, cannot transcribe")
            return []

        try:
            # Validate audio
            if audio_array is None or len(audio_array) == 0:
                logger.warning("Empty audio array provided")
                return []

            # Ensure correct dtype
            if audio_array.dtype != np.float32:
                audio_array = audio_array.astype(np.float32)

            # Run transcription in thread pool (CPU-bound operation)
            loop = asyncio.get_event_loop()
            segments = await loop.run_in_executor(
                self.executor,
                self._transcribe_sync,
                audio_array,
                language,
                beam_size,
                temperature,
                vad_filter,
                initial_prompt
            )

            logger.debug(f"Transcribed {len(segments)} segments")
            return segments

        except Exception as e:
            logger.error(f"Error during transcription: {e}", exc_info=True)
            return []

    def _transcribe_sync(
        self,
        audio_array: np.ndarray,
        language: str,
        beam_size: int,
        temperature: float,
        vad_filter: bool,
        initial_prompt: Optional[str]
    ) -> List[TranscriptSegment]:
        """
        Synchronous transcription (runs in thread pool).

        Args:
            audio_array: Audio data
            language: Target language
            beam_size: Beam search size
            temperature: Sampling temperature
            vad_filter: Enable VAD
            initial_prompt: Initial prompt

        Returns:
            List of TranscriptSegment objects
        """
        try:
            # Prepare transcription options
            transcribe_options = {
                "language": language if language != "auto" else None,
                "beam_size": beam_size,
                "temperature": temperature,
                "vad_filter": vad_filter,
                "initial_prompt": initial_prompt,
            }

            # Add VAD parameters if enabled
            if vad_filter:
                transcribe_options["vad_parameters"] = {
                    "min_silence_duration_ms": settings.vad_min_silence_ms,
                    "speech_pad_ms": 400,  # Pad speech segments
                }

            # Transcribe
            segments, info = self.model.transcribe(audio_array, **transcribe_options)

            # Convert to TranscriptSegment objects
            transcript_segments = []
            for segment in segments:
                transcript_segment = TranscriptSegment(
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                    confidence=self._calculate_confidence(segment),
                    is_final=True
                )
                transcript_segments.append(transcript_segment)

            # Log transcription info
            logger.debug(
                f"Transcription info: language={info.language}, "
                f"language_probability={info.language_probability:.2f}, "
                f"duration={info.duration:.2f}s"
            )

            return transcript_segments

        except Exception as e:
            logger.error(f"Error in sync transcription: {e}", exc_info=True)
            return []

    def _calculate_confidence(self, segment: Any) -> float:
        """
        Calculate confidence score for a segment.

        Args:
            segment: Whisper segment object

        Returns:
            Confidence score between 0 and 1
        """
        try:
            # faster-whisper provides avg_logprob
            # Convert log probability to confidence score
            if hasattr(segment, 'avg_logprob'):
                # Log probability is negative, convert to 0-1 range
                # Typical range: -1.0 to 0.0
                confidence = np.exp(segment.avg_logprob)
                return min(max(confidence, 0.0), 1.0)

            # Fallback: use no_speech_prob if available
            if hasattr(segment, 'no_speech_prob'):
                return 1.0 - segment.no_speech_prob

            # Default confidence
            return 0.85

        except Exception as e:
            logger.warning(f"Error calculating confidence: {e}")
            return 0.85

    async def transcribe_stream(
        self,
        audio_array: np.ndarray,
        language: str = "en",
        context: Optional[str] = None
    ) -> AsyncIterator[TranscriptSegment]:
        """
        Transcribe audio with streaming results (yields segments as they're generated).

        Args:
            audio_array: Audio data
            language: Target language
            context: Context from previous segments

        Yields:
            TranscriptSegment objects as they're generated
        """
        segments = await self.transcribe_audio(
            audio_array,
            language=language,
            initial_prompt=context
        )

        for segment in segments:
            yield segment

    async def detect_language(self, audio_array: np.ndarray) -> Dict[str, Any]:
        """
        Detect the language of the audio.

        Args:
            audio_array: Audio data

        Returns:
            Dict with detected language and confidence
        """
        if not self._model_loaded:
            await self.load_model()

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self.executor,
                self._detect_language_sync,
                audio_array
            )
            return result

        except Exception as e:
            logger.error(f"Error detecting language: {e}", exc_info=True)
            return {"language": "en", "confidence": 0.0}

    def _detect_language_sync(self, audio_array: np.ndarray) -> Dict[str, Any]:
        """
        Synchronous language detection.

        Args:
            audio_array: Audio data

        Returns:
            Dict with language and confidence
        """
        try:
            # Use first 30 seconds for detection
            sample_duration = min(30, len(audio_array) / 16000)
            sample_audio = audio_array[:int(sample_duration * 16000)]

            # Detect language
            segments, info = self.model.transcribe(
                sample_audio,
                language=None,  # Auto-detect
                beam_size=1,
                vad_filter=True
            )

            return {
                "language": info.language,
                "confidence": info.language_probability
            }

        except Exception as e:
            logger.error(f"Error in sync language detection: {e}", exc_info=True)
            return {"language": "en", "confidence": 0.0}

    async def shutdown(self):
        """Shutdown service and cleanup resources."""
        logger.info("Shutting down WhisperService")
        self.executor.shutdown(wait=True)
        self.model = None
        self._model_loaded = False

    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded."""
        return self._model_loaded

    def get_model_info(self) -> Dict[str, Any]:
        """
        Get model information.

        Returns:
            Dict with model details
        """
        return {
            "model_size": self.model_size,
            "device": self.device,
            "compute_type": self.compute_type,
            "is_loaded": self._model_loaded,
            "num_workers": self.num_workers
        }
