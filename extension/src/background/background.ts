/**
 * Background service worker for Live Transcribe extension.
 * Handles:
 * - Tab audio capture using chrome.tabCapture API
 * - WebSocket connection to backend server
 * - Audio encoding and streaming
 * - Message routing between popup and content scripts
 */

import {
  MessageType,
  ExtensionMessageType,
  TranscriptionStatus,
  SessionState,
  TranscriptSegment,
  StartSessionMessage,
  STORAGE_KEYS
} from '../types/messages';
import { WebSocketClient } from './websocket-client';
import { AudioCaptureManager } from './audio-capture';

// Simple UUID v4 generator for extension environment
function uuidv4(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0;
    const v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

// Default configuration
const DEFAULT_CONFIG = {
  serverUrl: 'ws://localhost:8000/ws/transcribe',
  language: 'en',
  modelSize: 'base',
  autoConnect: false
};

// Global state
let currentSession: SessionState = {
  sessionId: null,
  status: TranscriptionStatus.IDLE,
  tabId: null,
  segments: [],
  startTime: null,
  error: null
};

let websocketClient: WebSocketClient | null = null;
let audioCaptureManager: AudioCaptureManager | null = null;

// Initialize extension
chrome.runtime.onInstalled.addListener(() => {
  console.log('[Background] Extension installed');

  // Initialize storage with default config
  chrome.storage.local.get([STORAGE_KEYS.CONFIG], (result) => {
    if (!result[STORAGE_KEYS.CONFIG]) {
      chrome.storage.local.set({
        [STORAGE_KEYS.CONFIG]: DEFAULT_CONFIG
      });
    }
  });
});

// Handle messages from popup and content scripts
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  console.log('[Background] Received message:', message.type);

  switch (message.type) {
    case ExtensionMessageType.START_TRANSCRIPTION:
      handleStartTranscription(message.tabId, message.language, message.modelSize)
        .then(() => sendResponse({ success: true }))
        .catch((error) => sendResponse({ success: false, error: error.message }));
      return true; // Async response

    case ExtensionMessageType.STOP_TRANSCRIPTION:
      handleStopTranscription()
        .then(() => sendResponse({ success: true }))
        .catch((error) => sendResponse({ success: false, error: error.message }));
      return true;

    case ExtensionMessageType.GET_STATUS:
      sendResponse({ status: currentSession });
      return false;

    case ExtensionMessageType.EXPORT_TRANSCRIPT:
      handleExportTranscript(message.format);
      sendResponse({ success: true });
      return false;

    case ExtensionMessageType.CLEAR_TRANSCRIPT:
      currentSession.segments = [];
      saveSessionState();
      sendResponse({ success: true });
      return false;

    default:
      console.warn('[Background] Unknown message type:', message.type);
      sendResponse({ success: false, error: 'Unknown message type' });
      return false;
  }
});

/**
 * Start transcription for a specific tab.
 */
async function handleStartTranscription(
  tabId: number,
  language?: string,
  modelSize?: string
): Promise<void> {
  try {
    console.log('[Background] Starting transcription for tab:', tabId);

    if (currentSession.status === TranscriptionStatus.ACTIVE) {
      throw new Error('Transcription already active');
    }

    // Update status
    updateSessionStatus(TranscriptionStatus.STARTING);
    currentSession.tabId = tabId;
    currentSession.sessionId = uuidv4();
    currentSession.startTime = Date.now();
    currentSession.segments = [];
    currentSession.error = null;

    // Get configuration
    const config = await getConfig();
    const finalLanguage = language || config.language;
    const finalModelSize = modelSize || config.modelSize;

    // Initialize WebSocket client
    websocketClient = new WebSocketClient(config.serverUrl);

    // Set up WebSocket event handlers
    websocketClient.onMessage = (message) => {
      handleWebSocketMessage(message);
    };

    websocketClient.onError = (error) => {
      console.error('[Background] WebSocket error:', error);
      updateSessionStatus(TranscriptionStatus.ERROR);
      currentSession.error = error.message;
      notifyContentScript({ type: ExtensionMessageType.TRANSCRIPTION_STATUS, status: currentSession });
    };

    websocketClient.onClose = () => {
      console.log('[Background] WebSocket closed');
      if (currentSession.status === TranscriptionStatus.ACTIVE) {
        handleStopTranscription();
      }
    };

    // Connect to WebSocket
    await websocketClient.connect();

    // Send start session message
    const startMessage: StartSessionMessage = {
      type: MessageType.START_SESSION,
      session_id: currentSession.sessionId,
      config: {
        language: finalLanguage,
        model_size: finalModelSize
      }
    };
    await websocketClient.send(startMessage);

    // Initialize audio capture
    audioCaptureManager = new AudioCaptureManager(tabId);

    audioCaptureManager.onAudioData = async (audioBlob) => {
      // Send audio chunk to backend
      if (websocketClient && websocketClient.isConnected()) {
        try {
          const arrayBuffer = await audioBlob.arrayBuffer();
          await websocketClient.sendBinary(arrayBuffer);
        } catch (error) {
          console.error('[Background] Error sending audio chunk:', error);
        }
      }
    };

    audioCaptureManager.onError = (error) => {
      console.error('[Background] Audio capture error:', error);
      updateSessionStatus(TranscriptionStatus.ERROR);
      currentSession.error = error.message;
      handleStopTranscription();
    };

    // Start capturing audio
    await audioCaptureManager.startCapture();

    // Update status to active
    updateSessionStatus(TranscriptionStatus.ACTIVE);

    console.log('[Background] Transcription started successfully');

  } catch (error) {
    console.error('[Background] Error starting transcription:', error);
    updateSessionStatus(TranscriptionStatus.ERROR);
    currentSession.error = (error as Error).message;
    throw error;
  }
}

/**
 * Stop transcription.
 */
async function handleStopTranscription(): Promise<void> {
  try {
    console.log('[Background] Stopping transcription');

    updateSessionStatus(TranscriptionStatus.STOPPING);

    // Stop audio capture
    if (audioCaptureManager) {
      audioCaptureManager.stopCapture();
      audioCaptureManager = null;
    }

    // Send stop message to backend
    if (websocketClient && websocketClient.isConnected()) {
      await websocketClient.send({
        type: MessageType.STOP_SESSION,
        session_id: currentSession.sessionId
      });
    }

    // Close WebSocket
    if (websocketClient) {
      websocketClient.close();
      websocketClient = null;
    }

    // Update status
    updateSessionStatus(TranscriptionStatus.IDLE);
    currentSession.tabId = null;

    console.log('[Background] Transcription stopped');

  } catch (error) {
    console.error('[Background] Error stopping transcription:', error);
    updateSessionStatus(TranscriptionStatus.ERROR);
    currentSession.error = (error as Error).message;
  }
}

/**
 * Handle incoming WebSocket messages.
 */
function handleWebSocketMessage(message: any): void {
  console.log('[Background] WebSocket message:', message.type);

  switch (message.type) {
    case MessageType.SESSION_STARTED:
      console.log('[Background] Session started:', message.session_id);
      break;

    case MessageType.TRANSCRIPT_SEGMENT:
      handleNewTranscriptSegment(message.segment);
      break;

    case MessageType.PROCESSING_STATUS:
      console.log('[Background] Processing status:', message.status);
      break;

    case MessageType.ERROR:
      console.error('[Background] Server error:', message.message);
      updateSessionStatus(TranscriptionStatus.ERROR);
      currentSession.error = message.message;
      notifyContentScript({ type: ExtensionMessageType.TRANSCRIPTION_STATUS, status: currentSession });
      break;

    case MessageType.PONG:
      // Heartbeat response
      break;

    default:
      console.warn('[Background] Unknown WebSocket message type:', message.type);
  }
}

/**
 * Handle new transcript segment.
 */
function handleNewTranscriptSegment(segment: TranscriptSegment): void {
  console.log('[Background] New transcript segment:', segment.text);

  // Add to segments
  currentSession.segments.push(segment);

  // Save state
  saveSessionState();

  // Notify content script to display
  if (currentSession.tabId) {
    notifyContentScript({
      type: ExtensionMessageType.NEW_TRANSCRIPT_SEGMENT,
      segment: segment
    });
  }

  // Notify popup if open
  chrome.runtime.sendMessage({
    type: ExtensionMessageType.NEW_TRANSCRIPT_SEGMENT,
    segment: segment
  }).catch(() => {
    // Popup might not be open, ignore error
  });
}

/**
 * Update session status and notify listeners.
 */
function updateSessionStatus(status: TranscriptionStatus): void {
  currentSession.status = status;
  saveSessionState();

  // Notify content script
  notifyContentScript({
    type: ExtensionMessageType.TRANSCRIPTION_STATUS,
    status: currentSession
  });

  // Notify popup
  chrome.runtime.sendMessage({
    type: ExtensionMessageType.TRANSCRIPTION_STATUS,
    status: currentSession
  }).catch(() => {
    // Popup might not be open
  });
}

/**
 * Notify content script in active tab.
 */
function notifyContentScript(message: any): void {
  if (currentSession.tabId) {
    chrome.tabs.sendMessage(currentSession.tabId, message).catch((error) => {
      console.warn('[Background] Failed to send message to content script:', error);
    });
  }
}

/**
 * Export transcript to file.
 */
async function handleExportTranscript(format: string): Promise<void> {
  try {
    if (currentSession.segments.length === 0) {
      throw new Error('No transcript to export');
    }

    let content: string;
    let filename: string;
    let mimeType: string;

    switch (format) {
      case 'txt':
        content = exportAsText();
        filename = `transcript_${currentSession.sessionId}.txt`;
        mimeType = 'text/plain';
        break;

      case 'md':
        content = exportAsMarkdown();
        filename = `transcript_${currentSession.sessionId}.md`;
        mimeType = 'text/markdown';
        break;

      case 'srt':
        content = exportAsSRT();
        filename = `transcript_${currentSession.sessionId}.srt`;
        mimeType = 'application/x-subrip';
        break;

      case 'json':
        content = JSON.stringify(currentSession.segments, null, 2);
        filename = `transcript_${currentSession.sessionId}.json`;
        mimeType = 'application/json';
        break;

      default:
        throw new Error('Unsupported export format');
    }

    // Create download
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);

    await chrome.downloads.download({
      url: url,
      filename: filename,
      saveAs: true
    });

    console.log('[Background] Export initiated:', filename);

  } catch (error) {
    console.error('[Background] Export error:', error);
    throw error;
  }
}

/**
 * Export transcript as plain text.
 */
function exportAsText(): string {
  const lines = [
    `Transcript - Session ${currentSession.sessionId}`,
    `Created: ${new Date(currentSession.startTime!).toLocaleString()}`,
    `Segments: ${currentSession.segments.length}`,
    '-'.repeat(80),
    ''
  ];

  for (const segment of currentSession.segments) {
    const timestamp = formatTimestamp(segment.start);
    lines.push(`[${timestamp}] ${segment.text}`);
  }

  return lines.join('\n');
}

/**
 * Export transcript as Markdown.
 */
function exportAsMarkdown(): string {
  const lines = [
    `# Transcript - Session ${currentSession.sessionId}`,
    '',
    `**Created:** ${new Date(currentSession.startTime!).toLocaleString()}  `,
    `**Segments:** ${currentSession.segments.length}  `,
    '',
    '---',
    ''
  ];

  for (const segment of currentSession.segments) {
    const timestamp = formatTimestamp(segment.start);
    lines.push(`**[${timestamp}]** ${segment.text}  `);
  }

  return lines.join('\n');
}

/**
 * Export transcript as SRT subtitle format.
 */
function exportAsSRT(): string {
  const lines: string[] = [];

  currentSession.segments.forEach((segment, index) => {
    const startTime = formatSRTTimestamp(segment.start);
    const endTime = formatSRTTimestamp(segment.end);

    lines.push(`${index + 1}`);
    lines.push(`${startTime} --> ${endTime}`);
    lines.push(segment.text);
    lines.push('');
  });

  return lines.join('\n');
}

/**
 * Format timestamp as MM:SS.
 */
function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

/**
 * Format timestamp for SRT format (HH:MM:SS,mmm).
 */
function formatSRTTimestamp(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  const millis = Math.floor((seconds % 1) * 1000);

  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')},${millis.toString().padStart(3, '0')}`;
}

/**
 * Save session state to storage.
 */
function saveSessionState(): void {
  chrome.storage.local.set({
    [STORAGE_KEYS.SESSION_STATE]: currentSession
  });
}

/**
 * Get configuration from storage.
 */
async function getConfig(): Promise<any> {
  return new Promise((resolve) => {
    chrome.storage.local.get([STORAGE_KEYS.CONFIG], (result) => {
      resolve(result[STORAGE_KEYS.CONFIG] || DEFAULT_CONFIG);
    });
  });
}

// Export for testing
export { currentSession, handleStartTranscription, handleStopTranscription };
