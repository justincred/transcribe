"""
Transcript assembly service for merging and deduplicating overlapping segments.
Handles sliding window overlap to maintain continuity in real-time transcription.
"""
from typing import List, Optional, Dict
from difflib import SequenceMatcher
from ..models.transcript import TranscriptSegment
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TranscriptAssembler:
    """
    Assembles transcript segments with overlap detection and deduplication.
    Maintains session state to merge overlapping transcriptions.
    """

    def __init__(self, similarity_threshold: float = 0.8):
        """
        Initialize transcript assembler.

        Args:
            similarity_threshold: Minimum similarity ratio to consider segments as duplicates
        """
        self.similarity_threshold = similarity_threshold
        self.segment_history: Dict[str, List[TranscriptSegment]] = {}
        logger.info(f"TranscriptAssembler initialized with threshold={similarity_threshold}")

    def add_segments(
        self,
        session_id: str,
        new_segments: List[TranscriptSegment],
        time_offset: float = 0.0
    ) -> List[TranscriptSegment]:
        """
        Add new segments to session, handling overlap with previous segments.

        Args:
            session_id: Session identifier
            new_segments: New transcript segments to add
            time_offset: Time offset to apply to new segments

        Returns:
            List of deduplicated segments (only new/unique content)
        """
        if not new_segments:
            return []

        # Initialize session history if needed
        if session_id not in self.segment_history:
            self.segment_history[session_id] = []

        previous_segments = self.segment_history[session_id]

        # If no previous segments, just add all new ones
        if not previous_segments:
            adjusted_segments = self._apply_time_offset(new_segments, time_offset)
            self.segment_history[session_id].extend(adjusted_segments)
            logger.debug(f"Added {len(adjusted_segments)} initial segments for session {session_id}")
            return adjusted_segments

        # Find overlapping segments and merge
        unique_segments = self._deduplicate_segments(
            previous_segments,
            new_segments,
            time_offset
        )

        # Add unique segments to history
        self.segment_history[session_id].extend(unique_segments)

        logger.debug(
            f"Session {session_id}: Added {len(unique_segments)} unique segments "
            f"(from {len(new_segments)} new segments)"
        )

        return unique_segments

    def _deduplicate_segments(
        self,
        previous_segments: List[TranscriptSegment],
        new_segments: List[TranscriptSegment],
        time_offset: float
    ) -> List[TranscriptSegment]:
        """
        Deduplicate overlapping segments using text similarity.

        Args:
            previous_segments: Previously added segments
            new_segments: New segments to check
            time_offset: Time offset for new segments

        Returns:
            List of unique segments from new_segments
        """
        unique_segments = []

        # Get last N segments to check for overlap (optimization)
        check_window = previous_segments[-5:] if len(previous_segments) > 5 else previous_segments

        for new_seg in new_segments:
            # Apply time offset
            adjusted_seg = TranscriptSegment(
                id=new_seg.id,
                start=new_seg.start + time_offset,
                end=new_seg.end + time_offset,
                text=new_seg.text,
                confidence=new_seg.confidence,
                is_final=new_seg.is_final,
                timestamp=new_seg.timestamp
            )

            # Check if this segment is similar to any recent segment
            is_duplicate = False
            for prev_seg in check_window:
                similarity = self._calculate_similarity(prev_seg.text, adjusted_seg.text)

                if similarity >= self.similarity_threshold:
                    logger.debug(
                        f"Duplicate detected (similarity={similarity:.2f}): "
                        f"'{prev_seg.text[:50]}' ~= '{adjusted_seg.text[:50]}'"
                    )
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique_segments.append(adjusted_seg)

        return unique_segments

    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity ratio between two text strings.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity ratio between 0.0 and 1.0
        """
        # Normalize texts
        text1_norm = text1.lower().strip()
        text2_norm = text2.lower().strip()

        # Use SequenceMatcher for similarity
        matcher = SequenceMatcher(None, text1_norm, text2_norm)
        return matcher.ratio()

    def _apply_time_offset(
        self,
        segments: List[TranscriptSegment],
        offset: float
    ) -> List[TranscriptSegment]:
        """
        Apply time offset to segments.

        Args:
            segments: Segments to adjust
            offset: Time offset in seconds

        Returns:
            List of adjusted segments
        """
        if offset == 0.0:
            return segments

        adjusted = []
        for seg in segments:
            adjusted_seg = TranscriptSegment(
                id=seg.id,
                start=seg.start + offset,
                end=seg.end + offset,
                text=seg.text,
                confidence=seg.confidence,
                is_final=seg.is_final,
                timestamp=seg.timestamp
            )
            adjusted.append(adjusted_seg)

        return adjusted

    def get_session_segments(self, session_id: str) -> List[TranscriptSegment]:
        """
        Get all segments for a session.

        Args:
            session_id: Session identifier

        Returns:
            List of all segments in chronological order
        """
        return self.segment_history.get(session_id, [])

    def get_full_transcript(self, session_id: str) -> str:
        """
        Get full transcript text for a session.

        Args:
            session_id: Session identifier

        Returns:
            Combined transcript text
        """
        segments = self.get_session_segments(session_id)
        return " ".join(seg.text for seg in segments)

    def clear_session(self, session_id: str) -> bool:
        """
        Clear all segments for a session.

        Args:
            session_id: Session identifier

        Returns:
            True if session existed and was cleared
        """
        if session_id in self.segment_history:
            del self.segment_history[session_id]
            logger.info(f"Cleared session {session_id}")
            return True
        return False

    def get_statistics(self, session_id: str) -> Dict:
        """
        Get statistics for a session.

        Args:
            session_id: Session identifier

        Returns:
            Dict with session statistics
        """
        segments = self.get_session_segments(session_id)

        if not segments:
            return {
                "segment_count": 0,
                "total_duration": 0.0,
                "word_count": 0,
                "avg_confidence": 0.0
            }

        total_duration = max(seg.end for seg in segments) if segments else 0.0
        word_count = sum(len(seg.text.split()) for seg in segments)
        confidences = [seg.confidence for seg in segments if seg.confidence is not None]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return {
            "segment_count": len(segments),
            "total_duration": total_duration,
            "word_count": word_count,
            "avg_confidence": avg_confidence
        }

    def merge_segments(
        self,
        segments: List[TranscriptSegment],
        max_gap_seconds: float = 1.0
    ) -> List[TranscriptSegment]:
        """
        Merge segments that are close together in time.

        Args:
            segments: Segments to merge
            max_gap_seconds: Maximum gap between segments to merge

        Returns:
            List of merged segments
        """
        if not segments:
            return []

        # Sort by start time
        sorted_segments = sorted(segments, key=lambda s: s.start)

        merged = []
        current_segment = sorted_segments[0]

        for next_segment in sorted_segments[1:]:
            gap = next_segment.start - current_segment.end

            if gap <= max_gap_seconds:
                # Merge segments
                current_segment = TranscriptSegment(
                    id=current_segment.id,
                    start=current_segment.start,
                    end=next_segment.end,
                    text=f"{current_segment.text} {next_segment.text}",
                    confidence=min(
                        current_segment.confidence or 1.0,
                        next_segment.confidence or 1.0
                    ),
                    is_final=current_segment.is_final and next_segment.is_final,
                    timestamp=current_segment.timestamp
                )
            else:
                # Gap too large, save current and start new
                merged.append(current_segment)
                current_segment = next_segment

        # Add final segment
        merged.append(current_segment)

        logger.debug(f"Merged {len(segments)} segments into {len(merged)}")
        return merged
