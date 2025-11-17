/**
 * Audio capture manager for recording tab audio using chrome.tabCapture API.
 * Handles MediaRecorder setup, audio encoding, and chunking.
 */

export class AudioCaptureManager {
  private tabId: number;
  private mediaStream: MediaStream | null = null;
  private mediaRecorder: MediaRecorder | null = null;
  private isCapturing: boolean = false;

  // Configuration
  private readonly chunkInterval: number = 1000; // 1 second chunks
  private readonly mimeType: string = 'audio/webm;codecs=opus';
  private readonly audioBitsPerSecond: number = 128000; // 128 kbps

  // Event handlers
  public onAudioData: ((blob: Blob) => void) | null = null;
  public onError: ((error: Error) => void) | null = null;
  public onStart: (() => void) | null = null;
  public onStop: (() => void) | null = null;

  constructor(tabId: number) {
    this.tabId = tabId;
  }

  /**
   * Start capturing audio from the specified tab.
   */
  async startCapture(): Promise<void> {
    try {
      console.log('[AudioCapture] Starting capture for tab:', this.tabId);

      // Check if browser supports required APIs
      if (!chrome.tabCapture) {
        throw new Error('tabCapture API not available');
      }

      if (!MediaRecorder.isTypeSupported(this.mimeType)) {
        throw new Error(`MIME type ${this.mimeType} not supported`);
      }

      // Capture tab audio
      this.mediaStream = await this.captureTabAudio();

      if (!this.mediaStream) {
        throw new Error('Failed to capture tab audio');
      }

      // Check if stream has audio tracks
      const audioTracks = this.mediaStream.getAudioTracks();
      if (audioTracks.length === 0) {
        throw new Error('No audio tracks in captured stream');
      }

      console.log('[AudioCapture] Audio tracks:', audioTracks.length);
      console.log('[AudioCapture] Track settings:', audioTracks[0].getSettings());

      // Create MediaRecorder
      this.mediaRecorder = new MediaRecorder(this.mediaStream, {
        mimeType: this.mimeType,
        audioBitsPerSecond: this.audioBitsPerSecond
      });

      // Handle data availability (audio chunks)
      this.mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          console.log('[AudioCapture] Audio chunk available:', event.data.size, 'bytes');

          if (this.onAudioData) {
            this.onAudioData(event.data);
          }
        }
      };

      // Handle recorder errors
      this.mediaRecorder.onerror = (event: Event) => {
        console.error('[AudioCapture] MediaRecorder error:', event);
        const error = new Error('MediaRecorder error occurred');

        if (this.onError) {
          this.onError(error);
        }
      };

      // Handle recorder stop
      this.mediaRecorder.onstop = () => {
        console.log('[AudioCapture] MediaRecorder stopped');

        if (this.onStop) {
          this.onStop();
        }
      };

      // Start recording with time slicing (generates chunks at specified interval)
      this.mediaRecorder.start(this.chunkInterval);
      this.isCapturing = true;

      if (this.onStart) {
        this.onStart();
      }

      console.log('[AudioCapture] Capture started successfully');

    } catch (error) {
      console.error('[AudioCapture] Error starting capture:', error);
      this.cleanup();
      throw error;
    }
  }

  /**
   * Stop capturing audio.
   */
  stopCapture(): void {
    console.log('[AudioCapture] Stopping capture');

    try {
      if (this.mediaRecorder && this.isCapturing) {
        this.mediaRecorder.stop();
        this.isCapturing = false;
      }

      this.cleanup();

      console.log('[AudioCapture] Capture stopped');

    } catch (error) {
      console.error('[AudioCapture] Error stopping capture:', error);
    }
  }

  /**
   * Capture audio from tab using chrome.tabCapture API.
   */
  private async captureTabAudio(): Promise<MediaStream> {
    return new Promise((resolve, reject) => {
      chrome.tabCapture.capture(
        {
          audio: true,
          video: false
        },
        (stream) => {
          if (chrome.runtime.lastError) {
            reject(new Error(chrome.runtime.lastError.message));
            return;
          }

          if (!stream) {
            reject(new Error('Failed to capture tab audio stream'));
            return;
          }

          console.log('[AudioCapture] Tab audio captured successfully');
          resolve(stream);
        }
      );
    });
  }

  /**
   * Cleanup resources.
   */
  private cleanup(): void {
    // Stop all tracks
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((track) => {
        track.stop();
      });
      this.mediaStream = null;
    }

    this.mediaRecorder = null;
    this.isCapturing = false;
  }

  /**
   * Check if currently capturing.
   */
  isActive(): boolean {
    return this.isCapturing;
  }

  /**
   * Get capture status information.
   */
  getStatus(): {
    isCapturing: boolean;
    tabId: number;
    mimeType: string;
    bitrate: number;
  } {
    return {
      isCapturing: this.isCapturing,
      tabId: this.tabId,
      mimeType: this.mimeType,
      bitrate: this.audioBitsPerSecond
    };
  }
}
