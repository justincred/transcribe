/**
 * React component for the floating transcript overlay.
 * Displays live transcription segments with export functionality.
 */

import React, { useState, useEffect, useRef } from 'react';
import { TranscriptSegment, TranscriptionStatus, ExportFormat } from '../../types/messages';

interface TranscriptOverlayProps {
  segments: TranscriptSegment[];
  isVisible: boolean;
  status: TranscriptionStatus;
  onExport: (format: string) => void;
  onClear: () => void;
  onToggleVisibility: () => void;
}

export const TranscriptOverlay: React.FC<TranscriptOverlayProps> = ({
  segments,
  isVisible,
  status,
  onExport,
  onClear,
  onToggleVisibility
}) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const [showExportMenu, setShowExportMenu] = useState(false);
  const transcriptEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new segments arrive
  useEffect(() => {
    if (isExpanded && transcriptEndRef.current) {
      transcriptEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [segments, isExpanded]);

  if (!isVisible) {
    return null;
  }

  // Get last 5 segments to display
  const displaySegments = segments.slice(-5);

  return (
    <div
      className="live-transcribe-overlay"
      style={{
        position: 'fixed',
        bottom: '20px',
        right: '20px',
        width: '400px',
        maxHeight: '300px',
        backgroundColor: 'rgba(0, 0, 0, 0.85)',
        color: 'white',
        borderRadius: '12px',
        boxShadow: '0 4px 20px rgba(0, 0, 0, 0.5)',
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        fontSize: '14px',
        pointerEvents: 'auto',
        zIndex: 2147483647,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        backdropFilter: 'blur(10px)'
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: '12px 16px',
          borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          cursor: 'pointer'
        }}
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {/* Status indicator */}
          <div
            style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor:
                status === TranscriptionStatus.ACTIVE
                  ? '#4ade80'
                  : status === TranscriptionStatus.ERROR
                  ? '#ef4444'
                  : '#6b7280',
              animation:
                status === TranscriptionStatus.ACTIVE
                  ? 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite'
                  : 'none'
            }}
          />
          <span style={{ fontWeight: 600, fontSize: '13px' }}>
            Live Transcription
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {/* Segment count */}
          <span style={{ fontSize: '12px', color: 'rgba(255, 255, 255, 0.6)' }}>
            {segments.length} segments
          </span>

          {/* Expand/collapse icon */}
          <span style={{ fontSize: '18px', lineHeight: 1 }}>
            {isExpanded ? '▼' : '▲'}
          </span>
        </div>
      </div>

      {/* Content */}
      {isExpanded && (
        <>
          {/* Transcript segments */}
          <div
            style={{
              padding: '12px 16px',
              maxHeight: '180px',
              overflowY: 'auto',
              flex: 1
            }}
          >
            {displaySegments.length === 0 ? (
              <div
                style={{
                  color: 'rgba(255, 255, 255, 0.5)',
                  textAlign: 'center',
                  padding: '20px',
                  fontSize: '13px'
                }}
              >
                {status === TranscriptionStatus.ACTIVE
                  ? 'Listening for speech...'
                  : 'No transcripts yet'}
              </div>
            ) : (
              displaySegments.map((segment) => (
                <div
                  key={segment.id}
                  style={{
                    marginBottom: '12px',
                    padding: '8px 12px',
                    backgroundColor: 'rgba(255, 255, 255, 0.05)',
                    borderRadius: '6px',
                    borderLeft: '3px solid #3b82f6',
                    animation: 'slideIn 0.3s ease-out'
                  }}
                >
                  <div
                    style={{
                      fontSize: '12px',
                      color: 'rgba(255, 255, 255, 0.5)',
                      marginBottom: '4px'
                    }}
                  >
                    {formatTimestamp(segment.start)}
                    {segment.confidence && (
                      <span style={{ marginLeft: '8px' }}>
                        {Math.round(segment.confidence * 100)}%
                      </span>
                    )}
                  </div>
                  <div style={{ lineHeight: 1.5 }}>{segment.text}</div>
                </div>
              ))
            )}
            <div ref={transcriptEndRef} />
          </div>

          {/* Actions */}
          <div
            style={{
              padding: '12px 16px',
              borderTop: '1px solid rgba(255, 255, 255, 0.1)',
              display: 'flex',
              gap: '8px',
              justifyContent: 'space-between'
            }}
          >
            {/* Export button with dropdown */}
            <div style={{ position: 'relative' }}>
              <button
                onClick={() => setShowExportMenu(!showExportMenu)}
                disabled={segments.length === 0}
                style={{
                  padding: '6px 12px',
                  backgroundColor: segments.length > 0 ? '#3b82f6' : '#374151',
                  color: 'white',
                  border: 'none',
                  borderRadius: '6px',
                  fontSize: '12px',
                  fontWeight: 500,
                  cursor: segments.length > 0 ? 'pointer' : 'not-allowed',
                  transition: 'all 0.2s',
                  opacity: segments.length > 0 ? 1 : 0.5
                }}
                onMouseEnter={(e) => {
                  if (segments.length > 0) {
                    e.currentTarget.style.backgroundColor = '#2563eb';
                  }
                }}
                onMouseLeave={(e) => {
                  if (segments.length > 0) {
                    e.currentTarget.style.backgroundColor = '#3b82f6';
                  }
                }}
              >
                Export ▼
              </button>

              {/* Export format dropdown */}
              {showExportMenu && segments.length > 0 && (
                <div
                  style={{
                    position: 'absolute',
                    bottom: '100%',
                    left: 0,
                    marginBottom: '8px',
                    backgroundColor: '#1f2937',
                    borderRadius: '6px',
                    boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
                    overflow: 'hidden',
                    minWidth: '120px'
                  }}
                >
                  {Object.values(ExportFormat).map((format) => (
                    <button
                      key={format}
                      onClick={() => {
                        onExport(format);
                        setShowExportMenu(false);
                      }}
                      style={{
                        width: '100%',
                        padding: '8px 16px',
                        backgroundColor: 'transparent',
                        color: 'white',
                        border: 'none',
                        textAlign: 'left',
                        fontSize: '12px',
                        cursor: 'pointer',
                        transition: 'background-color 0.2s'
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.backgroundColor = '#374151';
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.backgroundColor = 'transparent';
                      }}
                    >
                      .{format.toUpperCase()}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Clear button */}
            <button
              onClick={onClear}
              disabled={segments.length === 0}
              style={{
                padding: '6px 12px',
                backgroundColor: 'transparent',
                color: segments.length > 0 ? 'rgba(255, 255, 255, 0.8)' : 'rgba(255, 255, 255, 0.3)',
                border: '1px solid rgba(255, 255, 255, 0.2)',
                borderRadius: '6px',
                fontSize: '12px',
                fontWeight: 500,
                cursor: segments.length > 0 ? 'pointer' : 'not-allowed',
                transition: 'all 0.2s'
              }}
              onMouseEnter={(e) => {
                if (segments.length > 0) {
                  e.currentTarget.style.backgroundColor = 'rgba(255, 255, 255, 0.1)';
                }
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
              }}
            >
              Clear
            </button>

            {/* Hide button */}
            <button
              onClick={onToggleVisibility}
              style={{
                padding: '6px 12px',
                backgroundColor: 'transparent',
                color: 'rgba(255, 255, 255, 0.8)',
                border: '1px solid rgba(255, 255, 255, 0.2)',
                borderRadius: '6px',
                fontSize: '12px',
                fontWeight: 500,
                cursor: 'pointer',
                transition: 'all 0.2s'
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = 'rgba(255, 255, 255, 0.1)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
              }}
            >
              Hide
            </button>
          </div>
        </>
      )}

      {/* CSS animations */}
      <style>{`
        @keyframes pulse {
          0%, 100% {
            opacity: 1;
          }
          50% {
            opacity: 0.5;
          }
        }

        @keyframes slideIn {
          from {
            opacity: 0;
            transform: translateY(10px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }

        .live-transcribe-overlay::-webkit-scrollbar {
          width: 6px;
        }

        .live-transcribe-overlay::-webkit-scrollbar-track {
          background: rgba(255, 255, 255, 0.05);
          border-radius: 3px;
        }

        .live-transcribe-overlay::-webkit-scrollbar-thumb {
          background: rgba(255, 255, 255, 0.2);
          border-radius: 3px;
        }

        .live-transcribe-overlay::-webkit-scrollbar-thumb:hover {
          background: rgba(255, 255, 255, 0.3);
        }
      `}</style>
    </div>
  );
};

/**
 * Format timestamp as MM:SS.
 */
function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}
