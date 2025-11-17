/**
 * Message types and interfaces for extension communication.
 * Defines the contract between background script, content script, and popup.
 */

// WebSocket message types (must match backend)
export enum MessageType {
  // Client -> Server
  START_SESSION = "start_session",
  AUDIO_CHUNK = "audio_chunk",
  STOP_SESSION = "stop_session",
  PING = "ping",

  // Server -> Client
  SESSION_STARTED = "session_started",
  TRANSCRIPT_SEGMENT = "transcript_segment",
  PROCESSING_STATUS = "processing_status",
  ERROR = "error",
  PONG = "pong"
}

// Extension internal message types
export enum ExtensionMessageType {
  START_TRANSCRIPTION = "start_transcription",
  STOP_TRANSCRIPTION = "stop_transcription",
  TRANSCRIPTION_STATUS = "transcription_status",
  NEW_TRANSCRIPT_SEGMENT = "new_transcript_segment",
  EXPORT_TRANSCRIPT = "export_transcript",
  CLEAR_TRANSCRIPT = "clear_transcript",
  GET_STATUS = "get_status"
}

// Transcript segment (matches backend model)
export interface TranscriptSegment {
  id: string;
  start: number;
  end: number;
  text: string;
  confidence?: number;
  is_final: boolean;
  timestamp: string;
}

// WebSocket messages (matches backend protocol)
export interface StartSessionMessage {
  type: MessageType.START_SESSION;
  session_id: string;
  config: {
    language: string;
    model_size: string;
  };
}

export interface SessionStartedMessage {
  type: MessageType.SESSION_STARTED;
  session_id: string;
  status: string;
}

export interface TranscriptSegmentMessage {
  type: MessageType.TRANSCRIPT_SEGMENT;
  session_id: string;
  segment: TranscriptSegment;
}

export interface ErrorMessage {
  type: MessageType.ERROR;
  code: string;
  message: string;
  details?: any;
}

export interface ProcessingStatusMessage {
  type: MessageType.PROCESSING_STATUS;
  session_id: string;
  status: string;
  progress?: number;
}

export type WebSocketMessage =
  | SessionStartedMessage
  | TranscriptSegmentMessage
  | ErrorMessage
  | ProcessingStatusMessage;

// Extension internal messages
export interface StartTranscriptionRequest {
  type: ExtensionMessageType.START_TRANSCRIPTION;
  tabId: number;
  language?: string;
  modelSize?: string;
}

export interface StopTranscriptionRequest {
  type: ExtensionMessageType.STOP_TRANSCRIPTION;
}

export interface TranscriptionStatusMessage {
  type: ExtensionMessageType.TRANSCRIPTION_STATUS;
  status: TranscriptionStatus;
}

export interface NewTranscriptSegmentMessage {
  type: ExtensionMessageType.NEW_TRANSCRIPT_SEGMENT;
  segment: TranscriptSegment;
}

export interface ExportTranscriptRequest {
  type: ExtensionMessageType.EXPORT_TRANSCRIPT;
  format: ExportFormat;
}

export interface GetStatusRequest {
  type: ExtensionMessageType.GET_STATUS;
}

export type ExtensionMessage =
  | StartTranscriptionRequest
  | StopTranscriptionRequest
  | TranscriptionStatusMessage
  | NewTranscriptSegmentMessage
  | ExportTranscriptRequest
  | GetStatusRequest;

// Transcription status
export enum TranscriptionStatus {
  IDLE = "idle",
  STARTING = "starting",
  ACTIVE = "active",
  STOPPING = "stopping",
  ERROR = "error"
}

// Export formats
export enum ExportFormat {
  TXT = "txt",
  MARKDOWN = "md",
  SRT = "srt",
  JSON = "json"
}

// Session state
export interface SessionState {
  sessionId: string | null;
  status: TranscriptionStatus;
  tabId: number | null;
  segments: TranscriptSegment[];
  startTime: number | null;
  error: string | null;
}

// Configuration
export interface TranscriptionConfig {
  serverUrl: string;
  language: string;
  modelSize: string;
  autoConnect: boolean;
}

// Storage keys
export const STORAGE_KEYS = {
  CONFIG: "transcription_config",
  SESSION_STATE: "session_state",
  SEGMENTS: "transcript_segments"
} as const;
