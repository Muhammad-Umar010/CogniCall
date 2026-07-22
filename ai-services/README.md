# CogniCall AI Services

Microservice for AI voice processing — STT, TTS, LLM orchestration, and voice agent pipelines.

## Architecture

```
app/
├── core/           # Config, logging
├── providers/      # OpenAI, ElevenLabs, Deepgram adapters
├── pipelines/      # STT, TTS, LLM, voice agent orchestration
├── api/v1/         # Internal API endpoints
└── schemas/        # Pydantic schemas
```

## Providers

| Provider | Purpose |
|----------|---------|
| OpenAI | LLM conversation, function calling |
| ElevenLabs | Text-to-speech, voice cloning |
| Deepgram | Speech-to-text, real-time transcription |

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8001
```

API docs: http://localhost:8001/docs
