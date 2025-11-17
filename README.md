# Live Transcribe - Real-Time Lecture Transcription

A complete system for real-time transcription of lecture videos using OpenAI Whisper, featuring a Chrome extension that captures tab audio and streams it to a FastAPI backend for live speech-to-text conversion.

## 🎯 Features

- **Real-time Transcription**: Live audio capture and transcription using OpenAI Whisper
- **Chrome Extension**: Seamless browser integration with tab audio capture
- **Floating Overlay**: Non-intrusive subtitle display over any web page
- **Multiple Export Formats**: Export transcripts as TXT, Markdown, SRT, or JSON
- **Optimized Performance**: Uses faster-whisper for 4x speed improvement
- **GPU Support**: Optional CUDA acceleration for faster processing
- **Session Management**: Resume and manage multiple transcription sessions
- **Language Support**: Multi-language transcription with auto-detection

## 🏗️ Architecture

```
┌─────────────────────┐
│  Chrome Extension   │
│  ┌───────────────┐  │
│  │ Tab Capture   │  │──── Audio (WebM/Opus)
│  └───────┬───────┘  │
│          │          │
│  ┌───────▼───────┐  │
│  │  WebSocket    │  │◄──── Transcript Segments
│  │    Client     │  │
│  └───────────────┘  │
└──────────┬──────────┘
           │
           │ WebSocket
           │
┌──────────▼──────────┐
│  FastAPI Backend    │
│  ┌───────────────┐  │
│  │   Whisper     │  │
│  │   Service     │  │
│  └───────────────┘  │
│  ┌───────────────┐  │
│  │ Audio Buffer  │  │
│  └───────────────┘  │
└─────────────────────┘
```

## 📋 Prerequisites

### Backend
- Python 3.10+
- Docker & Docker Compose (recommended)
- OR: Redis (if running locally)
- Optional: NVIDIA GPU with CUDA 11.8+ for acceleration

### Extension
- Node.js 18+ & npm
- Chrome/Chromium browser (Manifest V3 compatible)

## 🚀 Quick Start

### 1. Start the Backend (Docker - Recommended)

```bash
# Clone the repository
git clone <repository-url>
cd transcribe

# Create .env file from example
cp asr-backend/.env.example asr-backend/.env

# Edit configuration if needed
nano asr-backend/.env

# Start services with Docker Compose
docker-compose up -d

# Check logs
docker-compose logs -f asr-backend

# Wait for Whisper model to download (first time only)
# Base model is ~150MB, will be cached for future runs
```

The backend will be available at `http://localhost:8000`. Check health at `http://localhost:8000/api/health`.

### 2. Build and Install Chrome Extension

```bash
# Navigate to extension directory
cd extension

# Install dependencies
npm install

# Build extension
npm run build

# The built extension will be in the 'dist' folder
```

**Load in Chrome:**

1. Open Chrome and navigate to `chrome://extensions/`
2. Enable "Developer mode" (toggle in top right)
3. Click "Load unpacked"
4. Select the `extension/dist` folder
5. Pin the extension to your toolbar for easy access

### 3. Use the Extension

1. **Navigate to a lecture video** (YouTube, Coursera, etc.)
2. **Click the extension icon** in your toolbar
3. **Configure settings** (optional):
   - Server URL: `ws://localhost:8000/ws/transcribe`
   - Language: Select target language or auto-detect
   - Model Size: `base` (recommended for real-time)
4. **Click "Start Transcription"**
5. **View live captions** in the floating overlay (bottom-right)
6. **Export transcript** when done using the export button

## 📦 Manual Setup (Without Docker)

### Backend Setup

```bash
# Navigate to backend directory
cd asr-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Redis (required)
# macOS: brew install redis && brew services start redis
# Ubuntu: sudo apt install redis-server && sudo systemctl start redis
# Windows: Download from https://redis.io/download

# Create .env file
cp .env.example .env

# Run the server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Extension Development Mode

```bash
cd extension

# Install dependencies
npm install

# Run in development mode (watches for changes)
npm run dev

# Build for production
npm run build
```

## ⚙️ Configuration

### Backend Configuration (.env)

```bash
# Whisper Model Configuration
WHISPER_MODEL_SIZE=base        # tiny, base, small, medium, large-v3
WHISPER_DEVICE=cpu             # cpu or cuda
WHISPER_COMPUTE_TYPE=int8      # int8 (CPU) or float16 (GPU)

# Audio Processing
AUDIO_SAMPLE_RATE=16000        # Do not change (Whisper requirement)
AUDIO_BUFFER_SIZE_SEC=5        # Sliding window size
AUDIO_OVERLAP_SEC=2            # Overlap to maintain context

# Performance
WHISPER_CPU_THREADS=4          # Adjust based on your CPU
WHISPER_NUM_WORKERS=1          # Parallel workers (increase for GPU)
```

### Extension Configuration

Configuration is available in the extension popup:

- **Server URL**: Backend WebSocket endpoint
- **Language**: Target language or auto-detect
- **Model Size**: Balance between speed and accuracy

## 📊 Model Comparison

| Model | Size | RAM | Speed (CPU) | Speed (GPU) | Quality |
|-------|------|-----|-------------|-------------|---------|
| tiny  | 75MB | 1GB | ~5x realtime | ~20x | Good |
| base  | 150MB| 2GB | ~3x realtime | ~10x | Better |
| small | 500MB| 4GB | ~1x realtime | ~5x  | Great |
| medium| 1.5GB| 8GB | 0.5x realtime| ~3x  | Excellent |

**Recommendation for live transcription:**
- **CPU**: Use `base` or `tiny` model
- **GPU**: Use `small` or `base` model

## 🎨 Customization

### Overlay Positioning

Edit `extension/src/content/content.tsx`:

```typescript
overlayContainer.style.cssText = `
  position: fixed;
  bottom: 80px;    // Change vertical position
  right: 20px;     // Change horizontal position
  z-index: 2147483647;
`;
```

### Transcript Display

Modify `extension/src/content/overlay/TranscriptOverlay.tsx`:
- Change number of visible segments (line 34)
- Adjust styling, colors, fonts
- Add animations or effects

## 🔧 Troubleshooting

### Extension Issues

**Problem**: "No active tab found"
- **Solution**: Make sure you're on the tab you want to transcribe before clicking "Start"

**Problem**: "Failed to capture tab audio"
- **Solution**:
  - Tab must be playing audio
  - Grant microphone/audio permissions when prompted
  - Refresh the page and try again

**Problem**: WebSocket connection fails
- **Solution**:
  - Check backend is running: `curl http://localhost:8000/api/health`
  - Verify Server URL in extension settings
  - Check browser console for errors (F12)

### Backend Issues

**Problem**: "Failed to load Whisper model"
- **Solution**:
  - Check internet connection (downloads on first run)
  - Ensure sufficient disk space (~1GB)
  - Check logs: `docker-compose logs asr-backend`

**Problem**: Slow transcription / lag
- **Solution**:
  - Use smaller model (tiny or base)
  - Reduce `WHISPER_CPU_THREADS` if CPU is maxed
  - Consider GPU acceleration
  - Close other applications

**Problem**: Redis connection error
- **Solution**:
  - Ensure Redis is running: `redis-cli ping`
  - Check `REDIS_HOST` in .env matches your setup
  - Docker: `docker-compose ps` should show redis as healthy

### Audio Quality Issues

**Problem**: Poor transcription accuracy
- **Solution**:
  - Ensure audio is clear (not too low/high volume)
  - Use larger model (small or medium)
  - Check `language` setting matches audio
  - Reduce background noise

**Problem**: Segments missing or delayed
- **Solution**:
  - Increase `AUDIO_BUFFER_SIZE_SEC`
  - Decrease `VAD_MIN_SILENCE_MS`
  - Check CPU/GPU usage isn't maxed

## 📁 Project Structure

```
transcribe/
├── asr-backend/              # FastAPI backend
│   ├── app/
│   │   ├── api/              # REST & WebSocket endpoints
│   │   ├── models/           # Pydantic models
│   │   ├── services/         # Core services (Whisper, audio)
│   │   ├── storage/          # Redis & file storage
│   │   └── utils/            # Helpers & utilities
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── extension/                # Chrome extension
│   ├── src/
│   │   ├── background/       # Service worker (audio capture)
│   │   ├── content/          # Content script (overlay)
│   │   ├── popup/            # Extension popup UI
│   │   └── types/            # TypeScript interfaces
│   ├── manifest.json
│   ├── package.json
│   └── webpack.config.js
│
├── docker-compose.yml        # Docker orchestration
└── README.md
```

## 🛠️ Development

### Running Tests

```bash
# Backend tests
cd asr-backend
pytest tests/

# Extension tests (if implemented)
cd extension
npm test
```

### Hot Reload Development

```bash
# Backend (auto-reloads on code changes)
cd asr-backend
uvicorn app.main:app --reload

# Extension (watches for changes)
cd extension
npm run dev
# Reload extension in chrome://extensions/ after changes
```

## 🚀 Deployment

### Backend Deployment

**Docker (Production)**:
```bash
# Use production compose file
docker-compose -f docker-compose.prod.yml up -d

# With GPU support
docker-compose -f docker-compose.gpu.yml up -d
```

**Cloud Deployment** (AWS/GCP/Azure):
1. Build Docker image
2. Push to container registry
3. Deploy to container service (ECS, Cloud Run, AKS)
4. Configure load balancer and SSL
5. Update extension Server URL to production endpoint

### Extension Distribution

**Chrome Web Store**:
1. Build production version: `npm run build`
2. Create .zip: `npm run package`
3. Upload to [Chrome Web Store Developer Dashboard](https://chrome.google.com/webstore/devconsole)
4. Fill in listing details, screenshots, privacy policy
5. Submit for review

## 🔒 Security Considerations

- **CORS**: Configure `CORS_ORIGINS` to restrict backend access
- **Authentication**: Add auth middleware for production deployments
- **HTTPS**: Use SSL/TLS for production WebSocket (wss://)
- **Rate Limiting**: Implement rate limiting to prevent abuse
- **Data Privacy**: Transcripts are stored temporarily; configure TTL appropriately

## 📈 Performance Optimization

### Backend
- Use GPU for 5-10x speedup
- Enable quantization (`int8` for CPU, `float16` for GPU)
- Adjust `AUDIO_OVERLAP_SEC` (less overlap = faster, less accurate)
- Use smaller models for real-time requirements

### Extension
- Keep only recent segments in memory (currently 100)
- Adjust chunk interval in `audio-capture.ts`
- Optimize WebSocket message frequency

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with clear commit messages
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is provided as-is for educational and portfolio purposes.

## 🙏 Acknowledgments

- **OpenAI Whisper**: State-of-the-art speech recognition
- **faster-whisper**: Optimized Whisper implementation
- **FastAPI**: Modern Python web framework
- **Chrome Extensions**: Powerful browser integration

## 📞 Support

For issues, questions, or suggestions:
- Open an issue on GitHub
- Check existing issues for solutions
- Refer to troubleshooting section above

---

**Built by**: Final-year CS student
**Purpose**: Portfolio project demonstrating full-stack development, AI integration, and browser extension development
