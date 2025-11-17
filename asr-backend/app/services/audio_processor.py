"""
Audio processing service for format conversion and preprocessing.
Handles WebM/Opus to WAV conversion and resampling for Whisper.
"""
import io
import tempfile
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
import soundfile as sf
import ffmpeg
from pydub import AudioSegment
from ..config import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AudioProcessor:
    """
    Processes audio data from various formats to Whisper-compatible format.
    Handles: WebM/Opus -> 16kHz mono WAV conversion.
    """

    def __init__(self, target_sample_rate: int = 16000):
        """
        Initialize audio processor.

        Args:
            target_sample_rate: Target sample rate for output (default: 16000 Hz for Whisper)
        """
        self.target_sample_rate = target_sample_rate
        logger.info(f"AudioProcessor initialized with target sample rate: {target_sample_rate} Hz")

    async def process_webm_chunk(self, webm_data: bytes) -> Optional[np.ndarray]:
        """
        Process WebM/Opus audio chunk to NumPy array.

        Args:
            webm_data: Raw WebM audio bytes from MediaRecorder

        Returns:
            NumPy array of float32 audio samples (mono, 16kHz), or None on error
        """
        try:
            # Convert WebM to WAV using ffmpeg
            audio_array = await self._convert_webm_to_array(webm_data)

            if audio_array is None:
                logger.error("Failed to convert WebM to audio array")
                return None

            # Ensure mono
            if len(audio_array.shape) > 1:
                audio_array = self._convert_to_mono(audio_array)

            # Resample to target rate if needed
            # Note: ffmpeg handles resampling, but we verify here
            logger.debug(f"Processed audio chunk: shape={audio_array.shape}, dtype={audio_array.dtype}")

            return audio_array

        except Exception as e:
            logger.error(f"Error processing WebM chunk: {e}", exc_info=True)
            return None

    async def _convert_webm_to_array(self, webm_data: bytes) -> Optional[np.ndarray]:
        """
        Convert WebM bytes to NumPy array using ffmpeg.

        Args:
            webm_data: Raw WebM audio bytes

        Returns:
            NumPy array of audio samples
        """
        try:
            # Create temporary input file
            with tempfile.NamedTemporaryFile(suffix='.webm', delete=False) as temp_input:
                temp_input.write(webm_data)
                temp_input_path = temp_input.name

            # Create temporary output file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_output:
                temp_output_path = temp_output.name

            try:
                # Use ffmpeg to convert WebM to WAV with target sample rate
                stream = ffmpeg.input(temp_input_path)
                stream = ffmpeg.output(
                    stream,
                    temp_output_path,
                    acodec='pcm_s16le',  # 16-bit PCM
                    ac=1,  # Mono
                    ar=str(self.target_sample_rate),  # Sample rate
                    loglevel='error'
                )
                ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)

                # Read WAV file as NumPy array
                audio_array, sample_rate = sf.read(temp_output_path, dtype='float32')

                logger.debug(
                    f"Converted WebM to array: "
                    f"samples={len(audio_array)}, sr={sample_rate}, "
                    f"duration={len(audio_array)/sample_rate:.2f}s"
                )

                return audio_array

            finally:
                # Clean up temporary files
                Path(temp_input_path).unlink(missing_ok=True)
                Path(temp_output_path).unlink(missing_ok=True)

        except ffmpeg.Error as e:
            logger.error(f"FFmpeg error: {e.stderr.decode() if e.stderr else str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error in WebM conversion: {e}", exc_info=True)
            return None

    async def process_raw_pcm(
        self,
        pcm_data: bytes,
        sample_rate: int,
        channels: int = 1,
        sample_width: int = 2
    ) -> Optional[np.ndarray]:
        """
        Process raw PCM audio data.

        Args:
            pcm_data: Raw PCM bytes
            sample_rate: Source sample rate
            channels: Number of audio channels
            sample_width: Bytes per sample (1=8bit, 2=16bit, 4=32bit)

        Returns:
            NumPy array of float32 audio samples
        """
        try:
            # Determine dtype based on sample width
            dtype_map = {
                1: np.int8,
                2: np.int16,
                4: np.int32
            }
            dtype = dtype_map.get(sample_width, np.int16)

            # Convert bytes to NumPy array
            audio_array = np.frombuffer(pcm_data, dtype=dtype)

            # Reshape for multi-channel audio
            if channels > 1:
                audio_array = audio_array.reshape(-1, channels)
                audio_array = self._convert_to_mono(audio_array)

            # Convert to float32 and normalize
            audio_array = audio_array.astype(np.float32)
            max_val = np.iinfo(dtype).max
            audio_array = audio_array / max_val

            # Resample if needed
            if sample_rate != self.target_sample_rate:
                audio_array = await self._resample_audio(audio_array, sample_rate, self.target_sample_rate)

            return audio_array

        except Exception as e:
            logger.error(f"Error processing raw PCM: {e}", exc_info=True)
            return None

    def _convert_to_mono(self, audio_array: np.ndarray) -> np.ndarray:
        """
        Convert stereo/multi-channel audio to mono.

        Args:
            audio_array: Multi-channel audio array

        Returns:
            Mono audio array
        """
        if len(audio_array.shape) == 1:
            return audio_array

        # Average all channels
        return np.mean(audio_array, axis=1)

    async def _resample_audio(
        self,
        audio_array: np.ndarray,
        source_rate: int,
        target_rate: int
    ) -> np.ndarray:
        """
        Resample audio to target sample rate.

        Args:
            audio_array: Input audio array
            source_rate: Source sample rate
            target_rate: Target sample rate

        Returns:
            Resampled audio array
        """
        try:
            import librosa

            resampled = librosa.resample(
                audio_array,
                orig_sr=source_rate,
                target_sr=target_rate,
                res_type='kaiser_fast'
            )

            logger.debug(f"Resampled audio: {source_rate}Hz -> {target_rate}Hz")
            return resampled

        except Exception as e:
            logger.error(f"Error resampling audio: {e}", exc_info=True)
            return audio_array

    async def save_audio_to_wav(
        self,
        audio_array: np.ndarray,
        output_path: str,
        sample_rate: Optional[int] = None
    ) -> bool:
        """
        Save audio array to WAV file.

        Args:
            audio_array: Audio data as NumPy array
            output_path: Output file path
            sample_rate: Sample rate (defaults to target_sample_rate)

        Returns:
            True if successful
        """
        try:
            sample_rate = sample_rate or self.target_sample_rate
            sf.write(output_path, audio_array, sample_rate)
            logger.debug(f"Saved audio to: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error saving audio to WAV: {e}", exc_info=True)
            return False

    def get_audio_duration(self, audio_array: np.ndarray, sample_rate: Optional[int] = None) -> float:
        """
        Calculate audio duration in seconds.

        Args:
            audio_array: Audio data
            sample_rate: Sample rate (defaults to target_sample_rate)

        Returns:
            Duration in seconds
        """
        sample_rate = sample_rate or self.target_sample_rate
        return len(audio_array) / sample_rate

    def validate_audio(self, audio_array: np.ndarray) -> Tuple[bool, str]:
        """
        Validate audio data quality.

        Args:
            audio_array: Audio data to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        if audio_array is None or len(audio_array) == 0:
            return False, "Audio array is empty"

        if not isinstance(audio_array, np.ndarray):
            return False, "Audio data is not a NumPy array"

        if audio_array.dtype not in [np.float32, np.float64]:
            return False, f"Invalid audio dtype: {audio_array.dtype}"

        # Check for silence (all zeros or very low amplitude)
        max_amplitude = np.max(np.abs(audio_array))
        if max_amplitude < 0.001:
            return False, "Audio appears to be silent"

        # Check for clipping
        if max_amplitude > 0.99:
            logger.warning("Audio may be clipping (amplitude > 0.99)")

        return True, "Audio is valid"
