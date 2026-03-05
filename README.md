# VoxMind

**Open-Source Multi-Session Conversation Intelligence System**

> Upload audio recordings → get automatic transcription, speaker detection, and deep AI-powered conversation analysis — all running locally with 100% open-source models.

---

## ✨ Features

- 🎙 **Accurate Transcription** — Powered by `faster-whisper` (Whisper medium model) with multi-language support
- 🧬 **Speaker Identification** — SpeechBrain ECAPA-TDNN embeddings + FAISS for cross-session voice fingerprinting
- 🧠 **AI-Powered Analysis** — Local LLM via Ollama for intent detection, emotion analysis, topic extraction, pain points, summaries, and action items
- 💬 **RAG Chatbot** — Ask questions about your conversations using a retrieval-augmented generation pipeline
- 📊 **Rich Analytics** — Per-conversation stats: word count, speaking time, segment count, participant breakdown
- 🌐 **Web UI** — Component-based frontend (HTML/CSS/JS) served directly from the FastAPI backend
- 🔒 **100% Private** — Everything runs locally; no data leaves your machine

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | FastAPI + Uvicorn |
| **Database** | PostgreSQL (Docker) + SQLAlchemy 2.0 (async) + Alembic |
| **ASR** | faster-whisper (Whisper medium, CPU/int8) |
| **Speaker ID** | SpeechBrain ECAPA-TDNN + KMeans clustering |
| **Vector Store** | FAISS (CPU) |
| **LLM** | Ollama — Mistral 7B Q4 (default) |
| **RAG** | LangChain + sentence-transformers |
| **Frontend** | Vanilla HTML / CSS / JS (component-based) |

---

## 🚀 Quick Start

### 1. Clone the repo

```bash
git clone https://github.com/vinayakjaas/VoxMind.git
cd VoxMind
```

### 2. Set up Python environment

```bash
python -m venv venv
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate           # Windows

pip install -r backend/requirements.txt
```

### 3. Configure environment

```bash
cp backend/.env.example backend/.env
# Edit backend/.env if you need to change ports, model, or database URL
```

### 4. Start PostgreSQL (Docker)

```bash
docker-compose up -d
```

### 5. Run database migrations

```bash
cd backend
alembic upgrade head
cd ..
```

### 6. Install & start Ollama

```bash
# Install (macOS)
brew install ollama

# Pull the default model
ollama pull mistral:7b-instruct-q4_K_M

# Keep Ollama running in a separate terminal
ollama serve
```

### 7. Start the server

```bash
# From project root
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Or use Make
make run
```

Open **http://localhost:8000** → redirects to the UI at **http://localhost:8000/ui/**

---

## � Project Structure

```
VoxMind/
├── backend/
│   ├── api/routes/          # FastAPI routers (audio, conversations, chat, speakers, analysis)
│   ├── services/            # Core services
│   │   ├── asr_service.py       — Whisper transcription
│   │   ├── speaker_id_service.py — ECAPA-TDNN speaker embeddings
│   │   ├── embedding_service.py  — FAISS vector store
│   │   ├── llm_service.py        — Ollama LLM analysis
│   │   ├── rag_service.py        — RAG chatbot pipeline
│   │   ├── pipeline.py           — End-to-end processing pipeline
│   │   └── audio_utils.py        — Audio preprocessing utilities
│   ├── models/              # SQLAlchemy ORM models
│   ├── db/                  # Database session & init
│   ├── prompts/             # LLM prompt templates
│   ├── config.py            # Pydantic settings
│   ├── main.py              # FastAPI app entry point
│   └── requirements.txt
├── frontend/
│   ├── index.html           # Main entry point
│   ├── app.js               # App initialisation
│   ├── styles.css           # Project-level overrides
│   └── components/
│       ├── html/            # Per-component HTML snippets
│       ├── css/             # Per-component CSS files
│       └── js/              # Per-component JS modules
├── docker-compose.yml       # PostgreSQL service
├── Makefile                 # Common dev commands
└── backend/.env.example     # Environment variable reference
```

---

## 🔌 API Overview

Full interactive docs at **http://localhost:8000/docs**

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/conversations/upload` | Upload an audio file |
| `GET` | `/api/conversations` | List all conversations |
| `GET` | `/api/conversations/{id}` | Get conversation + analysis |
| `POST` | `/api/chat` | RAG-based Q&A |
| `POST` | `/api/chat/index` | Re-index all conversations |
| `GET` | `/api/chat/status` | Check RAG index status |
| `GET` | `/health` | Service health check |
| `GET` | `/api/stats` | System statistics |

---

## ⚙️ Make Commands

```bash
make setup          # Create venv + install dependencies
make run            # Start dev server
make test           # Run test suite
make lint           # Lint with ruff
make docker-up      # Start PostgreSQL container
make docker-down    # Stop PostgreSQL container
make db-upgrade     # Apply Alembic migrations
```

---

## 📋 Requirements

- Python 3.11+
- Docker (for PostgreSQL)
- [Ollama](https://ollama.com) with a pulled model (e.g. `mistral:7b-instruct-q4_K_M`)
- ~4 GB disk space for model weights (Whisper medium + SpeechBrain + Mistral Q4)

---

*Built by Vinayak — 2026*
