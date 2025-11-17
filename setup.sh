#!/bin/bash

# Live Transcribe - Quick Setup Script
# This script sets up both the backend and extension for development

set -e  # Exit on error

echo "=========================================="
echo "  Live Transcribe - Setup Script"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check prerequisites
echo "Checking prerequisites..."

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker not found. Please install Docker first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker found${NC}"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}❌ Docker Compose not found. Please install Docker Compose first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker Compose found${NC}"

# Check Node.js
if ! command -v node &> /dev/null; then
    echo -e "${RED}❌ Node.js not found. Please install Node.js 18+ first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Node.js found ($(node --version))${NC}"

# Check npm
if ! command -v npm &> /dev/null; then
    echo -e "${RED}❌ npm not found. Please install npm first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ npm found ($(npm --version))${NC}"

echo ""
echo "=========================================="
echo "  Step 1: Backend Setup"
echo "=========================================="

# Create .env if it doesn't exist
if [ ! -f "asr-backend/.env" ]; then
    echo "Creating .env file from example..."
    cp asr-backend/.env.example asr-backend/.env
    echo -e "${GREEN}✓ Created asr-backend/.env${NC}"
else
    echo -e "${YELLOW}⚠ asr-backend/.env already exists, skipping...${NC}"
fi

# Create data directory
mkdir -p asr-backend/data/transcripts
echo -e "${GREEN}✓ Created data directories${NC}"

# Start Docker services
echo ""
echo "Starting Docker services (this may take a few minutes)..."
docker-compose up -d

echo ""
echo "Waiting for services to be healthy..."
sleep 5

# Check backend health
echo "Checking backend health..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Backend is healthy${NC}"
        break
    fi
    if [ $i -eq 30 ]; then
        echo -e "${RED}❌ Backend failed to start. Check logs with: docker-compose logs asr-backend${NC}"
        exit 1
    fi
    echo -n "."
    sleep 2
done

echo ""
echo "=========================================="
echo "  Step 2: Extension Setup"
echo "=========================================="

cd extension

# Install dependencies
echo "Installing extension dependencies..."
npm install

# Build extension
echo "Building extension..."
npm run build

echo -e "${GREEN}✓ Extension built successfully${NC}"

cd ..

echo ""
echo "=========================================="
echo "  🎉 Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Backend is running at: ${GREEN}http://localhost:8000${NC}"
echo "   - Health check: http://localhost:8000/api/health"
echo "   - API docs: http://localhost:8000/docs"
echo ""
echo "2. Load the extension in Chrome:"
echo "   a. Open ${GREEN}chrome://extensions/${NC}"
echo "   b. Enable 'Developer mode'"
echo "   c. Click 'Load unpacked'"
echo "   d. Select ${GREEN}$(pwd)/extension/dist${NC}"
echo ""
echo "3. Start transcribing:"
echo "   - Navigate to a video"
echo "   - Click extension icon"
echo "   - Click 'Start Transcription'"
echo ""
echo "Useful commands:"
echo "  • View backend logs: ${YELLOW}docker-compose logs -f asr-backend${NC}"
echo "  • Stop backend: ${YELLOW}docker-compose down${NC}"
echo "  • Rebuild extension: ${YELLOW}cd extension && npm run build${NC}"
echo ""
echo "For more information, see README.md"
echo ""
