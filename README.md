# VoxMind

**Open-Source Multi-Session Conversation Intelligence System**

> Speaker-aware transcription + persistent voice fingerprinting + AI-powered conversation analysis — built with 100% open-source models.

---

## ✨ Features

- 🎙 **Accurate Transcription** — Powered by faster-whisper (Whisper medium model)
- 🧬 **Voice Fingerprinting** — SpeechBrain ECAPA-TDNN for speaker identification across sessions
- 🧠 **AI Analysis** — Local LLM (Mistral/LLaMA 3) via Ollama for deep conversation insights
- 📊 **Rich Analytics** — Intent, emotion, topics, pain points, summaries, action items
- 🔒 **100% Private** — Everything runs locally, no data leaves your machine

## 🛠 Tech Stack

| Layer | Technology |
|-------|------------|
| ASR | faster-whisper (medium) |
| Speaker ID | SpeechBrain ECAPA-TDNN + KMeans |
| Vector DB | FAISS (CPU) |
| LLM | Ollama (Mistral 7B Q4) |
| Orchestration | LangChain |
| Backend | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.0 + Alembic |

## 📖 Documentation

- [**Full Roadmap**](./ROADMAP.md) — Detailed 6-week development plan
- **API Docs** — Available at `http://localhost:8000/docs` when running

## 🚀 Quick Start

```bash
# Clone
git clone <repo-url>
cd chordy

# Setup Python environment
python -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# Install Ollama
brew install ollama
ollama pull mistral:7b-instruct-q4_K_M

# Start services
docker-compose up -d postgres
alembic upgrade head
uvicorn backend.main:app --reload
```


---

*Built by Vinayak — 2026*
# VoxMind
