/**
 * Content script for Live Transcribe extension.
 * Injects the transcript overlay UI into web pages and handles
 * communication with the background script.
 */

import React from 'react';
import ReactDOM from 'react-dom/client';
import { TranscriptOverlay } from './overlay/TranscriptOverlay';
import {
  ExtensionMessageType,
  TranscriptSegment,
  TranscriptionStatus
} from '../types/messages';

// Global state
let overlayContainer: HTMLDivElement | null = null;
let overlayRoot: ReactDOM.Root | null = null;
let segments: TranscriptSegment[] = [];
let isVisible: boolean = false;
let transcriptionStatus: TranscriptionStatus = TranscriptionStatus.IDLE;

/**
 * Initialize the overlay UI.
 */
function initializeOverlay(): void {
  if (overlayContainer) {
    console.log('[Content] Overlay already initialized');
    return;
  }

  console.log('[Content] Initializing overlay');

  // Create overlay container
  overlayContainer = document.createElement('div');
  overlayContainer.id = 'live-transcribe-overlay-root';
  overlayContainer.style.cssText = `
    position: fixed;
    bottom: 80px;
    right: 20px;
    z-index: 2147483647;
    pointer-events: none;
  `;

  document.body.appendChild(overlayContainer);

  // Create React root and render overlay
  overlayRoot = ReactDOM.createRoot(overlayContainer);
  renderOverlay();

  console.log('[Content] Overlay initialized');
}

/**
 * Render the overlay with current state.
 */
function renderOverlay(): void {
  if (!overlayRoot) return;

  overlayRoot.render(
    <React.StrictMode>
      <TranscriptOverlay
        segments={segments}
        isVisible={isVisible}
        status={transcriptionStatus}
        onExport={handleExport}
        onClear={handleClear}
        onToggleVisibility={handleToggleVisibility}
      />
    </React.StrictMode>
  );
}

/**
 * Add a new transcript segment.
 */
function addSegment(segment: TranscriptSegment): void {
  console.log('[Content] New segment:', segment.text);

  // Add segment to list
  segments.push(segment);

  // Keep only last 100 segments in memory
  if (segments.length > 100) {
    segments = segments.slice(-100);
  }

  // Show overlay if hidden
  if (!isVisible && transcriptionStatus === TranscriptionStatus.ACTIVE) {
    isVisible = true;
  }

  // Re-render
  renderOverlay();
}

/**
 * Update transcription status.
 */
function updateStatus(status: TranscriptionStatus): void {
  console.log('[Content] Status update:', status);

  transcriptionStatus = status;

  // Show overlay when active
  if (status === TranscriptionStatus.ACTIVE) {
    isVisible = true;
  }

  // Hide overlay when idle
  if (status === TranscriptionStatus.IDLE) {
    isVisible = false;
  }

  renderOverlay();
}

/**
 * Handle export request.
 */
function handleExport(format: string): void {
  console.log('[Content] Export requested:', format);

  chrome.runtime.sendMessage({
    type: ExtensionMessageType.EXPORT_TRANSCRIPT,
    format: format
  });
}

/**
 * Handle clear request.
 */
function handleClear(): void {
  console.log('[Content] Clear requested');

  segments = [];
  renderOverlay();

  chrome.runtime.sendMessage({
    type: ExtensionMessageType.CLEAR_TRANSCRIPT
  });
}

/**
 * Handle visibility toggle.
 */
function handleToggleVisibility(): void {
  isVisible = !isVisible;
  renderOverlay();
}

/**
 * Clear all segments.
 */
function clearSegments(): void {
  segments = [];
  renderOverlay();
}

// Listen for messages from background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  console.log('[Content] Received message:', message.type);

  // Initialize overlay if needed
  if (!overlayContainer) {
    initializeOverlay();
  }

  switch (message.type) {
    case ExtensionMessageType.NEW_TRANSCRIPT_SEGMENT:
      addSegment(message.segment);
      sendResponse({ success: true });
      break;

    case ExtensionMessageType.TRANSCRIPTION_STATUS:
      updateStatus(message.status.status);
      sendResponse({ success: true });
      break;

    case ExtensionMessageType.CLEAR_TRANSCRIPT:
      clearSegments();
      sendResponse({ success: true });
      break;

    default:
      console.warn('[Content] Unknown message type:', message.type);
  }

  return false;
});

// Initialize on load
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeOverlay);
} else {
  initializeOverlay();
}

console.log('[Content] Content script loaded');
