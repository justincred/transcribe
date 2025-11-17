/**
 * Popup UI for Live Transcribe extension.
 * Provides controls for starting/stopping transcription and configuration.
 */

import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom/client';
import {
  ExtensionMessageType,
  TranscriptionStatus,
  SessionState,
  STORAGE_KEYS
} from '../types/messages';

const Popup: React.FC = () => {
  const [status, setStatus] = useState<TranscriptionStatus>(TranscriptionStatus.IDLE);
  const [sessionState, setSessionState] = useState<SessionState | null>(null);
  const [config, setConfig] = useState({
    serverUrl: 'ws://localhost:8000/ws/transcribe',
    language: 'en',
    modelSize: 'base'
  });
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load configuration and status on mount
  useEffect(() => {
    loadConfig();
    loadStatus();

    // Listen for status updates
    const listener = (message: any) => {
      if (message.type === ExtensionMessageType.TRANSCRIPTION_STATUS) {
        setStatus(message.status.status);
        setSessionState(message.status);
      }
    };

    chrome.runtime.onMessage.addListener(listener);

    return () => {
      chrome.runtime.onMessage.removeListener(listener);
    };
  }, []);

  const loadConfig = async () => {
    chrome.storage.local.get([STORAGE_KEYS.CONFIG], (result) => {
      if (result[STORAGE_KEYS.CONFIG]) {
        setConfig(result[STORAGE_KEYS.CONFIG]);
      }
    });
  };

  const loadStatus = async () => {
    const response = await chrome.runtime.sendMessage({
      type: ExtensionMessageType.GET_STATUS
    });

    if (response && response.status) {
      setStatus(response.status.status);
      setSessionState(response.status);
    }
  };

  const saveConfig = () => {
    chrome.storage.local.set({
      [STORAGE_KEYS.CONFIG]: config
    });
  };

  const handleStart = async () => {
    try {
      setIsLoading(true);
      setError(null);

      // Save config first
      saveConfig();

      // Get current tab
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

      if (!tab || !tab.id) {
        throw new Error('No active tab found');
      }

      // Send start message to background script
      const response = await chrome.runtime.sendMessage({
        type: ExtensionMessageType.START_TRANSCRIPTION,
        tabId: tab.id,
        language: config.language,
        modelSize: config.modelSize
      });

      if (!response.success) {
        throw new Error(response.error || 'Failed to start transcription');
      }

    } catch (err) {
      console.error('Error starting transcription:', err);
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleStop = async () => {
    try {
      setIsLoading(true);
      setError(null);

      const response = await chrome.runtime.sendMessage({
        type: ExtensionMessageType.STOP_TRANSCRIPTION
      });

      if (!response.success) {
        throw new Error(response.error || 'Failed to stop transcription');
      }

    } catch (err) {
      console.error('Error stopping transcription:', err);
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  };

  const isActive = status === TranscriptionStatus.ACTIVE;
  const isStarting = status === TranscriptionStatus.STARTING;

  return (
    <div style={styles.container}>
      {/* Header */}
      <div style={styles.header}>
        <div style={styles.iconContainer}>
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none">
            <path
              d="M12 1C12 1 9 3 9 7V12C9 16 12 18 12 18C12 18 15 16 15 12V7C15 3 12 1 12 1Z"
              fill="white"
              stroke="white"
              strokeWidth="2"
            />
            <path
              d="M5 10V12C5 16.4183 8.58172 20 13 20H11C11 20 11 23 11 23"
              stroke="white"
              strokeWidth="2"
              strokeLinecap="round"
            />
            <path
              d="M19 10V12C19 16.4183 15.4183 20 11 20H13C13 20 13 23 13 23"
              stroke="white"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </div>
        <h1 style={styles.title}>Live Transcribe</h1>
        <p style={styles.subtitle}>Real-time lecture transcription</p>
      </div>

      {/* Status */}
      <div style={styles.statusContainer}>
        <div style={{...styles.statusIndicator, backgroundColor: getStatusColor(status)}} />
        <span style={styles.statusText}>{getStatusText(status)}</span>
      </div>

      {/* Session info */}
      {isActive && sessionState && (
        <div style={styles.sessionInfo}>
          <div style={styles.sessionStat}>
            <span style={styles.statLabel}>Segments</span>
            <span style={styles.statValue}>{sessionState.segments.length}</span>
          </div>
          <div style={styles.sessionStat}>
            <span style={styles.statLabel}>Duration</span>
            <span style={styles.statValue}>
              {sessionState.startTime
                ? formatDuration((Date.now() - sessionState.startTime) / 1000)
                : '00:00'}
            </span>
          </div>
        </div>
      )}

      {/* Configuration */}
      {!isActive && (
        <div style={styles.configSection}>
          <div style={styles.formGroup}>
            <label style={styles.label}>Server URL</label>
            <input
              type="text"
              value={config.serverUrl}
              onChange={(e) => setConfig({ ...config, serverUrl: e.target.value })}
              style={styles.input}
              placeholder="ws://localhost:8000/ws/transcribe"
            />
          </div>

          <div style={styles.formGroup}>
            <label style={styles.label}>Language</label>
            <select
              value={config.language}
              onChange={(e) => setConfig({ ...config, language: e.target.value })}
              style={styles.select}
            >
              <option value="en">English</option>
              <option value="es">Spanish</option>
              <option value="fr">French</option>
              <option value="de">German</option>
              <option value="zh">Chinese</option>
              <option value="auto">Auto-detect</option>
            </select>
          </div>

          <div style={styles.formGroup}>
            <label style={styles.label}>Model Size</label>
            <select
              value={config.modelSize}
              onChange={(e) => setConfig({ ...config, modelSize: e.target.value })}
              style={styles.select}
            >
              <option value="tiny">Tiny (fastest)</option>
              <option value="base">Base (balanced)</option>
              <option value="small">Small (better quality)</option>
              <option value="medium">Medium (slow)</option>
            </select>
          </div>
        </div>
      )}

      {/* Error message */}
      {error && (
        <div style={styles.error}>
          {error}
        </div>
      )}

      {/* Actions */}
      <div style={styles.actions}>
        {!isActive ? (
          <button
            onClick={handleStart}
            disabled={isLoading || isStarting}
            style={{
              ...styles.button,
              ...styles.primaryButton,
              opacity: isLoading || isStarting ? 0.5 : 1
            }}
          >
            {isLoading || isStarting ? 'Starting...' : 'Start Transcription'}
          </button>
        ) : (
          <button
            onClick={handleStop}
            disabled={isLoading}
            style={{
              ...styles.button,
              ...styles.dangerButton,
              opacity: isLoading ? 0.5 : 1
            }}
          >
            {isLoading ? 'Stopping...' : 'Stop Transcription'}
          </button>
        )}
      </div>

      {/* Footer */}
      <div style={styles.footer}>
        <p style={styles.footerText}>
          Keep this tab active during transcription
        </p>
      </div>
    </div>
  );
};

function getStatusColor(status: TranscriptionStatus): string {
  switch (status) {
    case TranscriptionStatus.ACTIVE:
      return '#4ade80';
    case TranscriptionStatus.ERROR:
      return '#ef4444';
    case TranscriptionStatus.STARTING:
    case TranscriptionStatus.STOPPING:
      return '#fbbf24';
    default:
      return '#6b7280';
  }
}

function getStatusText(status: TranscriptionStatus): string {
  switch (status) {
    case TranscriptionStatus.ACTIVE:
      return 'Recording...';
    case TranscriptionStatus.ERROR:
      return 'Error';
    case TranscriptionStatus.STARTING:
      return 'Starting...';
    case TranscriptionStatus.STOPPING:
      return 'Stopping...';
    default:
      return 'Ready';
  }
}

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

const styles: { [key: string]: React.CSSProperties } = {
  container: {
    minHeight: '400px',
    background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
    padding: '24px',
    color: 'white'
  },
  header: {
    textAlign: 'center' as const,
    marginBottom: '24px'
  },
  iconContainer: {
    marginBottom: '12px'
  },
  title: {
    margin: '0 0 8px 0',
    fontSize: '24px',
    fontWeight: 600
  },
  subtitle: {
    margin: 0,
    fontSize: '14px',
    opacity: 0.9
  },
  statusContainer: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '8px',
    marginBottom: '20px'
  },
  statusIndicator: {
    width: '10px',
    height: '10px',
    borderRadius: '50%'
  },
  statusText: {
    fontSize: '14px',
    fontWeight: 500
  },
  sessionInfo: {
    display: 'flex',
    gap: '16px',
    justifyContent: 'center',
    marginBottom: '20px'
  },
  sessionStat: {
    display: 'flex',
    flexDirection: 'column' as const,
    alignItems: 'center',
    gap: '4px'
  },
  statLabel: {
    fontSize: '12px',
    opacity: 0.8
  },
  statValue: {
    fontSize: '18px',
    fontWeight: 600
  },
  configSection: {
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
    borderRadius: '12px',
    padding: '16px',
    marginBottom: '20px'
  },
  formGroup: {
    marginBottom: '16px'
  },
  label: {
    display: 'block',
    fontSize: '13px',
    fontWeight: 500,
    marginBottom: '6px',
    opacity: 0.9
  },
  input: {
    width: '100%',
    padding: '8px 12px',
    borderRadius: '6px',
    border: 'none',
    fontSize: '14px',
    backgroundColor: 'rgba(255, 255, 255, 0.9)',
    color: '#1f2937'
  },
  select: {
    width: '100%',
    padding: '8px 12px',
    borderRadius: '6px',
    border: 'none',
    fontSize: '14px',
    backgroundColor: 'rgba(255, 255, 255, 0.9)',
    color: '#1f2937',
    cursor: 'pointer'
  },
  error: {
    backgroundColor: 'rgba(239, 68, 68, 0.2)',
    border: '1px solid rgba(239, 68, 68, 0.5)',
    borderRadius: '8px',
    padding: '12px',
    marginBottom: '20px',
    fontSize: '13px',
    textAlign: 'center' as const
  },
  actions: {
    marginBottom: '20px'
  },
  button: {
    width: '100%',
    padding: '12px 24px',
    borderRadius: '8px',
    border: 'none',
    fontSize: '15px',
    fontWeight: 600,
    cursor: 'pointer',
    transition: 'all 0.2s',
    color: 'white'
  },
  primaryButton: {
    backgroundColor: '#10b981'
  },
  dangerButton: {
    backgroundColor: '#ef4444'
  },
  footer: {
    textAlign: 'center' as const,
    opacity: 0.8
  },
  footerText: {
    margin: 0,
    fontSize: '12px'
  }
};

// Render the popup
const root = ReactDOM.createRoot(document.getElementById('root')!);
root.render(
  <React.StrictMode>
    <Popup />
  </React.StrictMode>
);
