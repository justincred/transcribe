"""
Transcript storage for persisting and retrieving transcripts.
Uses file system for transcript persistence.
"""
import json
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from ..config import settings
from ..models.transcript import TranscriptResponse, TranscriptSegment, TranscriptExportFormat
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TranscriptStore:
    """
    Manages transcript persistence to disk.
    """

    def __init__(self, storage_path: Optional[str] = None):
        """
        Initialize transcript store.

        Args:
            storage_path: Base path for transcript storage
        """
        self.storage_path = Path(storage_path or settings.transcript_storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"TranscriptStore initialized at: {self.storage_path}")

    def _get_transcript_path(self, session_id: str) -> Path:
        """Get file path for session transcript."""
        return self.storage_path / f"{session_id}.json"

    async def save_transcript(self, transcript: TranscriptResponse) -> bool:
        """
        Save transcript to disk.

        Args:
            transcript: TranscriptResponse object to save

        Returns:
            True if saved successfully
        """
        try:
            file_path = self._get_transcript_path(transcript.session_id)

            # Update full text before saving
            transcript.update_full_text()

            # Save as JSON
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(transcript.model_dump(), f, indent=2, default=str)

            logger.debug(f"Saved transcript for session {transcript.session_id}")
            return True

        except Exception as e:
            logger.error(f"Error saving transcript: {e}", exc_info=True)
            return False

    async def load_transcript(self, session_id: str) -> Optional[TranscriptResponse]:
        """
        Load transcript from disk.

        Args:
            session_id: Session identifier

        Returns:
            TranscriptResponse object or None if not found
        """
        try:
            file_path = self._get_transcript_path(session_id)

            if not file_path.exists():
                logger.debug(f"Transcript file not found for session {session_id}")
                return None

            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            transcript = TranscriptResponse(**data)
            logger.debug(f"Loaded transcript for session {session_id}")
            return transcript

        except Exception as e:
            logger.error(f"Error loading transcript: {e}", exc_info=True)
            return None

    async def delete_transcript(self, session_id: str) -> bool:
        """
        Delete transcript from disk.

        Args:
            session_id: Session identifier

        Returns:
            True if deleted successfully
        """
        try:
            file_path = self._get_transcript_path(session_id)

            if file_path.exists():
                file_path.unlink()
                logger.debug(f"Deleted transcript for session {session_id}")
                return True

            return False

        except Exception as e:
            logger.error(f"Error deleting transcript: {e}", exc_info=True)
            return False

    async def transcript_exists(self, session_id: str) -> bool:
        """
        Check if transcript exists.

        Args:
            session_id: Session identifier

        Returns:
            True if transcript exists
        """
        file_path = self._get_transcript_path(session_id)
        return file_path.exists()

    async def export_transcript(
        self,
        session_id: str,
        format: TranscriptExportFormat = TranscriptExportFormat.TXT
    ) -> Optional[str]:
        """
        Export transcript in specified format.

        Args:
            session_id: Session identifier
            format: Export format (txt, md, srt, json)

        Returns:
            Formatted transcript string or None on error
        """
        try:
            transcript = await self.load_transcript(session_id)

            if not transcript:
                logger.error(f"Transcript not found for session {session_id}")
                return None

            if format == TranscriptExportFormat.TXT:
                return self._export_txt(transcript)
            elif format == TranscriptExportFormat.MARKDOWN:
                return self._export_markdown(transcript)
            elif format == TranscriptExportFormat.SRT:
                return self._export_srt(transcript)
            elif format == TranscriptExportFormat.JSON:
                return transcript.model_dump_json(indent=2)
            else:
                logger.error(f"Unsupported export format: {format}")
                return None

        except Exception as e:
            logger.error(f"Error exporting transcript: {e}", exc_info=True)
            return None

    def _export_txt(self, transcript: TranscriptResponse) -> str:
        """Export as plain text."""
        lines = [
            f"Transcript - Session {transcript.session_id}",
            f"Created: {transcript.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Duration: {transcript.duration:.2f} seconds",
            f"Word Count: {transcript.word_count}",
            "-" * 80,
            ""
        ]

        for segment in transcript.segments:
            timestamp = f"[{self._format_timestamp(segment.start)}]"
            lines.append(f"{timestamp} {segment.text}")

        lines.append("")
        lines.append("-" * 80)
        lines.append(f"\nFull Transcript:\n{transcript.full_text}")

        return "\n".join(lines)

    def _export_markdown(self, transcript: TranscriptResponse) -> str:
        """Export as Markdown."""
        lines = [
            f"# Transcript - Session {transcript.session_id}",
            "",
            f"**Created:** {transcript.created_at.strftime('%Y-%m-%d %H:%M:%S')}  ",
            f"**Duration:** {transcript.duration:.2f} seconds  ",
            f"**Word Count:** {transcript.word_count}  ",
            ""
            "---",
            "",
            "## Segments",
            ""
        ]

        for segment in transcript.segments:
            timestamp = self._format_timestamp(segment.start)
            confidence = f" _(confidence: {segment.confidence:.2%})_" if segment.confidence else ""
            lines.append(f"**[{timestamp}]** {segment.text}{confidence}")
            lines.append("")

        lines.extend([
            "---",
            "",
            "## Full Transcript",
            "",
            transcript.full_text
        ])

        return "\n".join(lines)

    def _export_srt(self, transcript: TranscriptResponse) -> str:
        """Export as SRT subtitle format."""
        lines = []

        for idx, segment in enumerate(transcript.segments, 1):
            start_time = self._format_srt_timestamp(segment.start)
            end_time = self._format_srt_timestamp(segment.end)

            lines.append(f"{idx}")
            lines.append(f"{start_time} --> {end_time}")
            lines.append(segment.text)
            lines.append("")

        return "\n".join(lines)

    def _format_timestamp(self, seconds: float) -> str:
        """Format timestamp as MM:SS."""
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes:02d}:{secs:02d}"

    def _format_srt_timestamp(self, seconds: float) -> str:
        """Format timestamp for SRT format (HH:MM:SS,mmm)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    async def list_all_transcripts(self) -> List[dict]:
        """
        List all stored transcripts.

        Returns:
            List of transcript metadata dicts
        """
        try:
            transcripts = []

            for file_path in self.storage_path.glob("*.json"):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)

                    transcripts.append({
                        "session_id": data.get("session_id"),
                        "created_at": data.get("created_at"),
                        "duration": data.get("duration"),
                        "word_count": data.get("word_count"),
                        "file_path": str(file_path)
                    })

                except Exception as e:
                    logger.warning(f"Error reading transcript file {file_path}: {e}")
                    continue

            return sorted(transcripts, key=lambda x: x.get("created_at", ""), reverse=True)

        except Exception as e:
            logger.error(f"Error listing transcripts: {e}", exc_info=True)
            return []
