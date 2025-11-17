/**
 * WebSocket client for communication with backend server.
 * Handles connection, message sending/receiving, and reconnection logic.
 */

export class WebSocketClient {
  private ws: WebSocket | null = null;
  private url: string;
  private reconnectAttempts: number = 0;
  private maxReconnectAttempts: number = 5;
  private reconnectDelay: number = 2000; // Start with 2 seconds
  private isManualClose: boolean = false;

  // Event handlers
  public onMessage: ((message: any) => void) | null = null;
  public onError: ((error: Error) => void) | null = null;
  public onClose: (() => void) | null = null;
  public onOpen: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
  }

  /**
   * Connect to WebSocket server.
   */
  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      try {
        console.log('[WebSocket] Connecting to:', this.url);

        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => {
          console.log('[WebSocket] Connected');
          this.reconnectAttempts = 0;
          this.reconnectDelay = 2000;

          if (this.onOpen) {
            this.onOpen();
          }

          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            // Parse JSON message
            const message = JSON.parse(event.data);
            console.log('[WebSocket] Message received:', message.type);

            if (this.onMessage) {
              this.onMessage(message);
            }
          } catch (error) {
            console.error('[WebSocket] Error parsing message:', error);
          }
        };

        this.ws.onerror = (event) => {
          console.error('[WebSocket] Error:', event);
          const error = new Error('WebSocket connection error');

          if (this.onError) {
            this.onError(error);
          }

          reject(error);
        };

        this.ws.onclose = (event) => {
          console.log('[WebSocket] Connection closed:', event.code, event.reason);

          if (!this.isManualClose && this.reconnectAttempts < this.maxReconnectAttempts) {
            // Attempt reconnection with exponential backoff
            this.reconnectAttempts++;
            console.log(
              `[WebSocket] Attempting reconnection ${this.reconnectAttempts}/${this.maxReconnectAttempts} ` +
              `in ${this.reconnectDelay}ms`
            );

            setTimeout(() => {
              this.connect().catch((err) => {
                console.error('[WebSocket] Reconnection failed:', err);
              });
            }, this.reconnectDelay);

            // Exponential backoff
            this.reconnectDelay *= 2;
          } else {
            if (this.onClose) {
              this.onClose();
            }
          }
        };

      } catch (error) {
        console.error('[WebSocket] Connection error:', error);
        reject(error);
      }
    });
  }

  /**
   * Send JSON message to server.
   */
  async send(message: any): Promise<void> {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket is not connected');
    }

    try {
      const jsonMessage = JSON.stringify(message);
      this.ws.send(jsonMessage);
      console.log('[WebSocket] Sent message:', message.type);
    } catch (error) {
      console.error('[WebSocket] Error sending message:', error);
      throw error;
    }
  }

  /**
   * Send binary data (audio chunks) to server.
   */
  async sendBinary(data: ArrayBuffer): Promise<void> {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket is not connected');
    }

    try {
      this.ws.send(data);
      // Don't log every audio chunk (too verbose)
    } catch (error) {
      console.error('[WebSocket] Error sending binary data:', error);
      throw error;
    }
  }

  /**
   * Close WebSocket connection.
   */
  close(): void {
    console.log('[WebSocket] Closing connection');
    this.isManualClose = true;

    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }

  /**
   * Check if WebSocket is connected.
   */
  isConnected(): boolean {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }

  /**
   * Get current connection state.
   */
  getState(): string {
    if (!this.ws) {
      return 'DISCONNECTED';
    }

    switch (this.ws.readyState) {
      case WebSocket.CONNECTING:
        return 'CONNECTING';
      case WebSocket.OPEN:
        return 'OPEN';
      case WebSocket.CLOSING:
        return 'CLOSING';
      case WebSocket.CLOSED:
        return 'CLOSED';
      default:
        return 'UNKNOWN';
    }
  }
}
