#!/bin/bash
# ============================================
# Chordy - Setup Script
# One-click setup for development
# ============================================

set -e

echo "🎙  Chordy — Setup Script"
echo "========================="
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 is required. Install it first.${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Python 3 found: $(python3 --version)${NC}"

# Check ffmpeg
if ! command -v ffmpeg &> /dev/null; then
    echo -e "${YELLOW}⚠️  ffmpeg not found. Installing via Homebrew...${NC}"
    if command -v brew &> /dev/null; then
        brew install ffmpeg
    else
        echo -e "${RED}❌ Please install ffmpeg: brew install ffmpeg${NC}"
        exit 1
    fi
fi
echo -e "${GREEN}✅ ffmpeg found${NC}"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi
echo -e "${GREEN}✅ Virtual environment ready${NC}"

# Activate and install dependencies
echo "📦 Installing Python dependencies..."
source venv/bin/activate
pip install --upgrade pip -q
pip install -r backend/requirements.txt -q
echo -e "${GREEN}✅ Dependencies installed${NC}"

# Setup .env
if [ ! -f "backend/.env" ]; then
    echo "📋 Creating .env from template..."
    cp backend/.env.example backend/.env
    echo -e "${GREEN}✅ .env created${NC}"
else
    echo -e "${GREEN}✅ .env already exists${NC}"
fi

# Create directories
mkdir -p uploads embeddings data/sample_audio data/speaker_profiles models_cache

# Check Docker for PostgreSQL
if command -v docker &> /dev/null; then
    echo ""
    echo -e "${YELLOW}🐳 Docker found. Start PostgreSQL with:${NC}"
    echo "   docker-compose up -d postgres"
else
    echo ""
    echo -e "${YELLOW}⚠️  Docker not found. Install Docker to run PostgreSQL.${NC}"
    echo "   Or install PostgreSQL natively: brew install postgresql@16"
fi

# Check Ollama
if command -v ollama &> /dev/null; then
    echo -e "${GREEN}✅ Ollama found${NC}"
    echo ""
    echo -e "${YELLOW}📥 Pull the LLM model with:${NC}"
    echo "   ollama pull mistral:7b-instruct-q4_K_M"
else
    echo ""
    echo -e "${YELLOW}⚠️  Ollama not found. Install it:${NC}"
    echo "   brew install ollama"
    echo "   ollama pull mistral:7b-instruct-q4_K_M"
fi

echo ""
echo "════════════════════════════════════════════"
echo -e "${GREEN}🚀 Setup complete!${NC}"
echo ""
echo "Next steps:"
echo "  1. source venv/bin/activate"
echo "  2. docker-compose up -d postgres"
echo "  3. ollama serve  (in a separate terminal)"
echo "  4. cd backend && uvicorn main:app --reload"
echo "  5. Open http://localhost:8000/docs"
echo "════════════════════════════════════════════"
