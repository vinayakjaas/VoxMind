# 🎙 CHORDY — Open-Source Conversation Intelligence System

> **Tagline:** Speaker-Aware Transcription + Voice Fingerprinting + AI-Powered Conversation Analysis  
> **Platform:** M4 MacBook (Apple Silicon optimized, no NVIDIA GPU required)  
> **Policy:** 100% Open-Source Models — Zero paid APIs

---

## 📋 Table of Contents

1. [Project Overview](#-project-overview)
2. [System Architecture](#-system-architecture)
3. [Tech Stack & Models](#-tech-stack--models-100-open-source)
4. [Project Structure](#-project-structure)
5. [6-Week Roadmap](#-6-week-roadmap)
6. [Data Flow](#-data-flow)
7. [Hardware Requirements](#-hardware-requirements)
8. [Evaluation Metrics](#-evaluation-metrics)
9. [Future Enhancements](#-future-enhancements)

---

## 🎯 Project Overview

**Chordy** is a fully open-source conversation intelligence system that:

1. **Transcribes** audio/video conversations using Whisper
2. **Identifies speakers** via voice fingerprinting (ECAPA-TDNN embeddings)
3. **Recognizes returning speakers** across sessions using a vector database
4. **Analyzes conversations** using a local LLM for:
   - Intent Detection
   - Emotion/Sentiment Analysis
   - Topic Modeling
   - Pain Point Extraction
   - Conversation Summarization
   - Action Items & Follow-ups
5. **Stores & serves** everything via a production-grade FastAPI backend

### What This Project Does NOT Include
- ❌ Real-time speaker diarization (Pyannote pipeline) — removed for performance on M4 Mac
- ❌ Any paid API calls (OpenAI API, Google Cloud, AWS, etc.)

### How Speaker Identification Works (Without Diarization)
Instead of heavy diarization, we use a **lightweight approach**:
- Extract voice embeddings from audio chunks
- Use **KMeans clustering** to separate speakers within a conversation
- Use **FAISS cosine similarity** to match speakers across sessions
- This is faster, lighter, and more controllable on Apple Silicon

---

## 🏗 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        AUDIO INPUT                          │
│              (MP3 / WAV / M4A / WebM upload)                │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              🎙 TRANSCRIPTION ENGINE                        │
│                                                             │
│  faster-whisper (CTranslate2 optimized)                     │
│  Model: whisper-medium / whisper-small                      │
│  Optimized for Apple Silicon CPU                            │
│  Features: timestamps, language detection                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              🧬 VOICE FINGERPRINTING                        │
│                                                             │
│  SpeechBrain ECAPA-TDNN                                     │
│  → Extract 192-dim speaker embeddings per chunk             │
│  → KMeans clustering to separate speakers                   │
│  → Cosine similarity matching across sessions               │
│  Storage: FAISS (MVP) → pgvector (Production)               │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              📝 SEGMENTED TRANSCRIPT                        │
│                                                             │
│  Output Format:                                             │
│  [                                                          │
│    {"speaker": "Vinayak", "start": 0.0, "end": 3.2,        │
│     "text": "Let's discuss the Q4 roadmap..."},             │
│    {"speaker": "Speaker_2", "start": 3.3, "end": 7.1,      │
│     "text": "Sure, I think we should focus on..."}          │
│  ]                                                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              🧠 LOCAL LLM ANALYSIS                          │
│                                                             │
│  Ollama + LangChain                                         │
│  Models: Mistral 7B (Q4) / LLaMA 3 8B (Q4) / Phi-3 Mini   │
│                                                             │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────────┐     │
│  │   Intent     │ │   Emotion    │ │   Topic          │     │
│  │   Detection  │ │   Analysis   │ │   Classification │     │
│  └─────────────┘ └──────────────┘ └──────────────────┘     │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────────┐     │
│  │  Pain Point  │ │  Summary     │ │  Action Items    │     │
│  │  Extraction  │ │  Generation  │ │  & Follow-ups    │     │
│  └─────────────┘ └──────────────┘ └──────────────────┘     │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              🗄 STORAGE & API                               │
│                                                             │
│  PostgreSQL (structured data)                               │
│  FAISS / pgvector (voice embeddings)                        │
│  FastAPI (REST API)                                         │
│  SQLAlchemy + Alembic (ORM + migrations)                    │
└─────────────────────────────────────────────────────────────┘
```

---

## 🛠 Tech Stack & Models (100% Open Source)

### 🎙 Speech-to-Text (ASR)

| Component | Choice | Details |
|-----------|--------|---------|
| **Engine** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | CTranslate2-based, 4x faster than original Whisper |
| **Model** | `whisper-medium` | Best accuracy/speed tradeoff for M4 Mac |
| **Fallback** | `whisper-small` | If medium is too slow for your use case |
| **Why not original Whisper?** | Performance | faster-whisper uses CTranslate2 which is optimized for CPU inference |

**Performance on M4 Mac:**
| Model | 5-min Audio | Accuracy |
|-------|-------------|----------|
| `small` | ~15-20 sec | Good |
| `medium` | ~30-60 sec | Very Good |
| `large-v3` | ~2-3 min | Best (but slow) |

---

### 🧬 Voice Fingerprinting (Speaker Embedding)

| Component | Choice | Details |
|-----------|--------|---------|
| **Model** | [SpeechBrain ECAPA-TDNN](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb) | State-of-the-art open-source speaker recognition |
| **Embedding Dim** | 192-dimensional | Compact, efficient for similarity search |
| **Similarity** | Cosine Similarity | Standard for speaker verification |
| **Clustering** | Scikit-learn KMeans | Lightweight speaker separation within conversation |
| **Alternative** | [Resemblyzer](https://github.com/resemble-ai/Resemblyzer) | Lighter, GE2E-based, good fallback |

**How it works:**
1. Split audio into 5-10 second chunks
2. Extract 192-dim embedding per chunk using ECAPA-TDNN
3. Cluster embeddings using KMeans → identifies distinct speakers
4. Compare cluster centroids against stored embeddings in FAISS → identifies known speakers

---

### 🧠 Local LLM (via Ollama)

| Model | Size | RAM Needed | Best For | Speed on M4 |
|-------|------|------------|----------|--------------|
| **`mistral:7b-instruct-q4_K_M`** ⭐ | ~4.4 GB | 8 GB | General analysis, good reasoning | Fast |
| **`llama3:8b-instruct-q4_K_M`** | ~4.7 GB | 8 GB | Better instruction following | Fast |
| **`phi3:mini`** | ~2.3 GB | 4 GB | Lightweight, fast responses | Very Fast |
| **`gemma2:2b`** | ~1.6 GB | 4 GB | Ultra lightweight | Fastest |

**Recommended:** Start with `mistral:7b-instruct-q4_K_M` — best balance of quality and speed.

---

### 🔗 LLM Orchestration

| Component | Choice | Purpose |
|-----------|--------|---------|
| **Framework** | [LangChain](https://github.com/langchain-ai/langchain) | Prompt chaining, structured output |
| **Output Parsing** | Pydantic + `PydanticOutputParser` | Enforce JSON schema on LLM output |
| **Prompts** | Custom prompt templates | Task-specific (intent, emotion, summary, etc.) |

---

### 🗄 Vector Database (Voice Embeddings)

| Phase | Choice | Details |
|-------|--------|---------|
| **MVP** | [FAISS](https://github.com/facebookresearch/faiss) (CPU) | Fast, simple, in-memory vector search |
| **Production** | [pgvector](https://github.com/pgvector/pgvector) | PostgreSQL extension, persistent, scalable |

---

### 🧮 Backend & Infrastructure

| Component | Choice | Details |
|-----------|--------|---------|
| **API Framework** | [FastAPI](https://fastapi.tiangolo.com/) | Async, auto-docs, high performance |
| **Database** | [PostgreSQL](https://www.postgresql.org/) | Structured data storage |
| **ORM** | [SQLAlchemy 2.0](https://www.sqlalchemy.org/) | Async ORM |
| **Migrations** | [Alembic](https://alembic.sqlalchemy.org/) | Database schema migrations |
| **Task Queue** | [Celery](https://docs.celeryq.dev/) + Redis (optional) | Background audio processing |
| **Containerization** | [Docker](https://www.docker.com/) + Docker Compose | Reproducible deployment |
| **Testing** | Pytest | Unit + integration tests |

---

### 📦 Python Libraries Summary

```txt
# Core
fastapi==0.115.*
uvicorn[standard]==0.34.*
sqlalchemy[asyncio]==2.0.*
alembic==1.14.*
asyncpg==0.30.*
python-multipart==0.0.*
pydantic==2.10.*

# Audio Processing
faster-whisper==1.1.*
speechbrain==1.0.*
torchaudio==2.5.*
librosa==0.10.*
soundfile==0.12.*
pydub==0.25.*

# AI/ML
langchain==0.3.*
langchain-community==0.3.*
faiss-cpu==1.9.*
scikit-learn==1.6.*
numpy==2.2.*

# Database
psycopg2-binary==2.9.*

# Utilities
python-dotenv==1.0.*
httpx==0.28.*
```

---

## 📁 Project Structure

```
chordy/
│
├── README.md                    # Project documentation
├── ROADMAP.md                   # This file
├── docker-compose.yml           # Docker services
├── Dockerfile                   # App container
├── Makefile                     # Common commands
├── .env.example                 # Environment template
├── .gitignore
│
├── backend/
│   ├── main.py                  # FastAPI entry point
│   ├── config.py                # Settings & configuration
│   ├── requirements.txt         # Python dependencies
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── audio.py         # Audio upload & processing endpoints
│   │   │   ├── conversations.py # Conversation CRUD endpoints
│   │   │   ├── speakers.py      # Speaker management endpoints
│   │   │   └── analysis.py      # Analysis results endpoints
│   │   └── deps.py              # Dependency injection
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── asr_service.py       # Whisper transcription service
│   │   ├── speaker_id_service.py # Voice fingerprinting service
│   │   ├── llm_service.py       # LLM analysis service
│   │   ├── embedding_service.py # FAISS/pgvector operations
│   │   └── audio_utils.py       # Audio preprocessing utilities
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── database.py          # SQLAlchemy models
│   │   └── schemas.py           # Pydantic schemas
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── session.py           # Database session management
│   │   └── migrations/          # Alembic migrations
│   │
│   ├── prompts/
│   │   ├── intent_detection.py
│   │   ├── emotion_analysis.py
│   │   ├── topic_modeling.py
│   │   ├── pain_points.py
│   │   ├── summarization.py
│   │   └── action_items.py
│   │
│   └── tests/
│       ├── __init__.py
│       ├── test_asr.py
│       ├── test_speaker_id.py
│       ├── test_llm.py
│       └── test_api.py
│
├── embeddings/                  # Stored FAISS index files
│   └── speaker_index.faiss
│
├── uploads/                     # Uploaded audio files
│
├── data/
│   ├── sample_audio/            # Test audio files
│   └── speaker_profiles/        # Known speaker metadata
│
└── scripts/
    ├── setup.sh                 # Initial setup script
    ├── seed_db.py               # Database seeding
    └── benchmark.py             # Performance benchmarking
```

---

## 📅 6-Week Roadmap

### 🗓 Phase 1 — Week 1: Project Setup + Core Transcription Pipeline

**Goal:** Get audio in → transcript out

#### Tasks:
- [ ] Initialize Python project with virtual environment
- [ ] Set up project folder structure
- [ ] Install and configure `faster-whisper`
- [ ] Build `asr_service.py`:
  - Audio file loading (MP3, WAV, M4A, WebM)
  - Audio preprocessing (convert to 16kHz mono WAV)
  - Transcription with timestamps
  - Long audio chunking (split files > 10 min)
- [ ] Build basic FastAPI endpoint: `POST /api/upload`
- [ ] Return structured transcript JSON
- [ ] Write unit tests for ASR service
- [ ] Create `.env.example` and `config.py`

#### Deliverables:
```json
// POST /api/upload → Response
{
  "conversation_id": "uuid",
  "duration": 312.5,
  "language": "en",
  "segments": [
    {"start": 0.0, "end": 3.2, "text": "Hello, how are you today?"},
    {"start": 3.5, "end": 7.1, "text": "I'm doing well, thanks for asking."}
  ]
}
```

#### Key Decisions:
- Use `whisper-medium` model (best quality/speed for M4)
- Store uploaded audio in `uploads/` directory
- Process audio synchronously for MVP (async later)

---

### 🗓 Phase 2 — Week 2: Voice Fingerprinting + Speaker Clustering

**Goal:** Identify and separate speakers within a conversation

#### Tasks:
- [ ] Install SpeechBrain + ECAPA-TDNN
- [ ] Build `speaker_id_service.py`:
  - Split audio into 5-second chunks
  - Extract 192-dim embeddings per chunk
  - Cluster embeddings using KMeans (auto-detect num speakers)
  - Assign speaker labels to transcript segments
- [ ] Build `embedding_service.py`:
  - Initialize FAISS index
  - Add/search/delete speaker embeddings
  - Cosine similarity thresholding (default: 0.75)
- [ ] Create speaker profile system:
  - Store speaker centroid embeddings
  - Optional: associate name with embedding
- [ ] Integrate with transcription pipeline
- [ ] API endpoint: `POST /api/speakers/identify`
- [ ] Write unit tests

#### Deliverables:
```json
// Enhanced transcript with speaker labels
{
  "conversation_id": "uuid",
  "speakers_detected": 2,
  "segments": [
    {"speaker": "Vinayak", "start": 0.0, "end": 3.2, "text": "..."},
    {"speaker": "Speaker_2", "start": 3.3, "end": 7.1, "text": "..."}
  ]
}
```

#### Key Decisions:
- Use Silhouette Score to auto-detect number of speakers
- Threshold for "known speaker" matching: cosine similarity ≥ 0.75
- Cache embeddings to avoid recomputation

---

### 🗓 Phase 3 — Week 3: Local LLM Setup + Conversation Analysis

**Goal:** Extract intelligence from transcripts using local LLM

#### Tasks:
- [ ] Install Ollama: `brew install ollama`
- [ ] Pull model: `ollama pull mistral:7b-instruct-q4_K_M`
- [ ] Build `llm_service.py`:
  - Connect LangChain to Ollama
  - Implement structured JSON output using PydanticOutputParser
- [ ] Create prompt templates in `prompts/`:
  - **Intent Detection**: question, request, complaint, feedback, escalation
  - **Emotion Analysis**: sentiment per speaker per segment
  - **Topic Classification**: extract main topics discussed
  - **Pain Point Extraction**: identify frustrations, blockers, issues
  - **Conversation Summary**: concise summary of the conversation
  - **Action Items**: extract next steps and follow-ups
- [ ] Build analysis pipeline (chain all prompts)
- [ ] API endpoint: `POST /api/analyze/{conversation_id}`
- [ ] Write unit tests

#### Deliverables:
```json
// POST /api/analyze/{id} → Response
{
  "conversation_id": "uuid",
  "analysis": {
    "summary": "Discussion about Q4 product roadmap focusing on...",
    "topics": ["product roadmap", "resource allocation", "timeline"],
    "intents": [
      {"speaker": "Vinayak", "intent": "request", "text": "..."}
    ],
    "emotions": {
      "Vinayak": {"overall": "positive", "confidence": 0.85},
      "Speaker_2": {"overall": "neutral", "confidence": 0.72}
    },
    "pain_points": [
      {"speaker": "Speaker_2", "issue": "Deadline too tight", "severity": "high"}
    ],
    "action_items": [
      {"assignee": "Vinayak", "task": "Share updated timeline", "deadline": null}
    ]
  }
}
```

#### Key Decisions:
- Chain prompts sequentially (not parallel) to manage memory on M4
- Use temperature=0.1 for consistent, deterministic output
- Implement retry logic for malformed LLM responses

---

### 🗓 Phase 4 — Week 4: Database + Full API

**Goal:** Persistent storage + complete REST API

#### Tasks:
- [ ] Set up PostgreSQL (local or Docker)
- [ ] Design database schema:
  - `conversations` table
  - `segments` table
  - `speakers` table
  - `analysis_results` table
  - `speaker_embeddings` table (or pgvector)
- [ ] Configure SQLAlchemy 2.0 async models
- [ ] Set up Alembic migrations
- [ ] Build complete CRUD API:
  - `POST /api/conversations/upload` — upload + process audio
  - `GET /api/conversations` — list all conversations
  - `GET /api/conversations/{id}` — get conversation detail
  - `DELETE /api/conversations/{id}` — delete conversation
  - `GET /api/conversations/{id}/analysis` — get analysis
  - `POST /api/conversations/{id}/reanalyze` — re-run analysis
  - `GET /api/speakers` — list known speakers
  - `PUT /api/speakers/{id}` — update speaker name
  - `GET /api/speakers/{id}/conversations` — speaker's conversations
- [ ] Add pagination, filtering, search
- [ ] Write integration tests
- [ ] API documentation (auto-generated by FastAPI)

#### Database Schema:
```sql
-- conversations
CREATE TABLE conversations (
    id UUID PRIMARY KEY,
    title VARCHAR(255),
    audio_file_path TEXT,
    duration FLOAT,
    language VARCHAR(10),
    speakers_count INTEGER,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

-- segments
CREATE TABLE segments (
    id UUID PRIMARY KEY,
    conversation_id UUID REFERENCES conversations(id),
    speaker_id UUID REFERENCES speakers(id),
    start_time FLOAT,
    end_time FLOAT,
    text TEXT,
    confidence FLOAT
);

-- speakers
CREATE TABLE speakers (
    id UUID PRIMARY KEY,
    name VARCHAR(255),
    embedding_centroid BYTEA,  -- or vector(192) with pgvector
    conversations_count INTEGER,
    first_seen TIMESTAMP,
    last_seen TIMESTAMP
);

-- analysis_results
CREATE TABLE analysis_results (
    id UUID PRIMARY KEY,
    conversation_id UUID REFERENCES conversations(id),
    summary TEXT,
    topics JSONB,
    intents JSONB,
    emotions JSONB,
    pain_points JSONB,
    action_items JSONB,
    model_used VARCHAR(100),
    created_at TIMESTAMP
);
```

---

### 🗓 Phase 5 — Week 5: Advanced Features + Cross-Session Intelligence

**Goal:** Make the system truly intelligent across multiple conversations

#### Tasks:
- [ ] **Cross-Session Speaker Tracking**:
  - When a new audio is uploaded, automatically check FAISS for known speakers
  - Update speaker centroid with running average
  - Show speaker history across conversations
- [ ] **Advanced Analytics**:
  - Speaker dominance ratio (talk-time distribution)
  - Average sentiment trend per speaker over time
  - Most discussed topics across all conversations
  - Recurring pain points detection
- [ ] **Conversation Comparison**:
  - Compare two conversations for topic overlap
  - Track how pain points evolve across sessions
- [ ] **Search & Filter**:
  - Full-text search across all transcripts
  - Filter by speaker, date, topic, sentiment
- [ ] **Export**:
  - Export transcript as TXT/SRT/JSON
  - Export analysis report as PDF/Markdown

---

### 🗓 Phase 6 — Week 6: Docker + Benchmarking + Documentation

**Goal:** Production-ready deployment + evaluation

#### Tasks:
- [ ] **Dockerize everything**:
  - `Dockerfile` for the app
  - `docker-compose.yml` (app + postgres + redis)
  - Health checks
- [ ] **Evaluation & Benchmarking** (`scripts/benchmark.py`):
  - **WER** (Word Error Rate) — ASR accuracy
  - **Speaker ID Accuracy** — correct speaker matching rate
  - **LLM Output Quality** — manual evaluation rubric
  - **Latency benchmarks** — time per pipeline stage
  - Generate benchmark report
- [ ] **Documentation**:
  - Comprehensive README.md
  - API documentation
  - Setup guide (Mac-specific)
  - Architecture diagram
  - Model comparison table
  - Performance benchmarks
- [ ] **CI/CD** (optional):
  - GitHub Actions for tests
  - Linting (ruff/black)
- [ ] Final testing & polish

---

## 🔄 Data Flow

```
User uploads audio file
        │
        ▼
┌─ Audio Preprocessing ─────────────────────────────┐
│  • Convert to 16kHz mono WAV                      │
│  • Split into manageable chunks (if > 10 min)     │
│  • Normalize audio levels                         │
└───────────────────────────┬───────────────────────┘
                            │
              ┌─────────────┴─────────────┐
              │                           │
              ▼                           ▼
   ┌── ASR (Whisper) ──┐    ┌── Speaker Embedding ──┐
   │  Transcribe with   │    │  ECAPA-TDNN per chunk  │
   │  timestamps        │    │  → 192-dim vectors     │
   └────────┬───────────┘    └────────┬──────────────┘
            │                         │
            │                         ▼
            │              ┌── Speaker Clustering ──┐
            │              │  KMeans → group chunks  │
            │              │  FAISS → match known    │
            │              │  speakers               │
            │              └────────┬───────────────┘
            │                       │
            └───────────┬───────────┘
                        │
                        ▼
            ┌── Merge & Align ──────────────────────┐
            │  Combine transcript segments with       │
            │  speaker labels                         │
            └───────────────┬───────────────────────┘
                            │
                            ▼
            ┌── LLM Analysis (Ollama) ──────────────┐
            │  Intent → Emotion → Topics →           │
            │  Pain Points → Summary → Action Items   │
            └───────────────┬───────────────────────┘
                            │
                            ▼
            ┌── Store Results ──────────────────────┐
            │  PostgreSQL (structured data)           │
            │  FAISS (speaker embeddings)             │
            └───────────────┬───────────────────────┘
                            │
                            ▼
            ┌── API Response ───────────────────────┐
            │  Return full analysis JSON              │
            └───────────────────────────────────────┘
```

---

## 💻 Hardware Requirements

### Minimum (Your M4 MacBook) ✅

| Resource | Requirement |
|----------|-------------|
| **RAM** | 16 GB (M4 unified memory) |
| **Storage** | ~10 GB for models + data |
| **CPU** | Apple M4 chip ✅ |
| **GPU** | Not required — CPU + Metal acceleration |
| **OS** | macOS 14+ (Sonoma) |

### Model Memory Usage

| Model | RAM Usage |
|-------|-----------|
| faster-whisper (medium) | ~1.5 GB |
| ECAPA-TDNN | ~0.3 GB |
| Mistral 7B Q4 (Ollama) | ~4.4 GB |
| PostgreSQL | ~0.2 GB |
| FAISS index | < 0.1 GB |
| **Total** | **~6.5 GB** ✅ |

---

## 📊 Evaluation Metrics

### ASR Quality
| Metric | Description | Target |
|--------|-------------|--------|
| **WER** | Word Error Rate | < 15% |
| **Latency** | Time to transcribe 5-min audio | < 60 sec |

### Speaker Identification
| Metric | Description | Target |
|--------|-------------|--------|
| **Accuracy** | Correct speaker assignment | > 85% |
| **False Match Rate** | Incorrect cross-session match | < 10% |
| **Clustering Purity** | Within-conversation separation | > 90% |

### LLM Analysis
| Metric | Description | Target |
|--------|-------------|--------|
| **Intent Accuracy** | Correct intent classification | > 80% |
| **Summary Quality** | Human evaluation (1-5 scale) | > 3.5 |
| **Response Latency** | Time for full analysis | < 30 sec |

---

## 🚀 Future Enhancements (Post-MVP)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Real-time Streaming** | Process audio in real-time via WebSocket | Medium |
| **Web Dashboard** | React/Next.js frontend for visualization | High |
| **Multi-language** | Support Hindi, Spanish, etc. | Medium |
| **Webhook Notifications** | Alert when pain points detected | Low |
| **RAG Pipeline** | Query past conversations naturally | High |
| **Meeting Bot** | Auto-join Google Meet/Zoom | Low |
| **Fine-tuned Models** | Fine-tune Whisper/LLM on domain data | Medium |

---

## 🏁 Quick Start (After Setup)

```bash
# 1. Clone & setup
git clone <repo-url>
cd chordy
python -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# 2. Install Ollama & pull model
brew install ollama
ollama pull mistral:7b-instruct-q4_K_M

# 3. Start PostgreSQL
docker-compose up -d postgres

# 4. Run migrations
alembic upgrade head

# 5. Start the server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# 6. Upload audio
curl -X POST http://localhost:8000/api/conversations/upload \
  -F "audio=@sample.wav"
```

---

## 📝 Resume-Ready Project Title

> **Chordy — Open-Source Multi-Session Conversation Intelligence System**  
> *Speaker-aware transcription with persistent voice fingerprinting and AI-powered conversation analysis using 100% open-source models, optimized for Apple Silicon.*

---

## 📚 References & Resources

| Resource | Link |
|----------|------|
| faster-whisper | https://github.com/SYSTRAN/faster-whisper |
| SpeechBrain | https://github.com/speechbrain/speechbrain |
| ECAPA-TDNN | https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb |
| Ollama | https://ollama.ai |
| LangChain | https://github.com/langchain-ai/langchain |
| FAISS | https://github.com/facebookresearch/faiss |
| pgvector | https://github.com/pgvector/pgvector |
| FastAPI | https://fastapi.tiangolo.com |

---

*Last updated: March 3, 2026*  
*Author: Vinayak*
