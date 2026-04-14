# 🌾 CROP AI by RurTech (Aryans LLP)

Voice + Multilingual Farming Assistant — Docker Deployment

## Architecture Flow
```
🎤 User speaks (any language)
    ↓
📝 Whisper STT (speech → text, auto-detect language)
    ↓
🌐 Google Translate (user language → English)
    ↓
🧠 CROP AI / Ollama (RAG: knowledge base + LLM answer in English)
    ↓
🌐 Google Translate (English → user language)
    ↓
🔊 gTTS (translated text → voice audio)
    ↓
🎧 User hears answer in their OWN language
```

## Supported Languages (25+)
Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Urdu, Punjabi, Kannada, Malayalam,
English, French, Spanish, Portuguese, Arabic, Swahili, Vietnamese, Indonesian,
Thai, Turkish, Russian, Amharic, Burmese, Yoruba, Filipino

## Quick Start

### 1. Make sure Ollama is running with the CROP AI model
```bash
ollama serve
ollama list  # should show cropai-rurtech
```

### 2. Build and run with Docker
```bash
cd crop_ai_docker
docker compose up --build
```

### 3. Open browser
http://localhost:5000

## API Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web UI |
| `/api/voice` | POST | Full pipeline: audio in → audio + text out |
| `/api/chat` | POST | Text chat with streaming + translation |
| `/api/stt` | POST | Speech-to-text (Whisper) |
| `/api/tts` | POST | Text-to-speech (gTTS) |
| `/api/translate` | POST | Text translation (Google Translate) |
| `/api/health` | GET | Health check |

## Knowledge Base (14 MB, 24 sections)
- FAOSTAT: crops, food security, fertilizer, population, census (200+ countries)
- World Bank: India + World indicators (1400+ each)
- Expert: crop damage thresholds for 17 crops
- India: 37 crops × 39 states, MSP prices, rainfall, temperature
- KCC: 945 real farmer Q&A pairs
- Villages: 9,677 villages across 5 UP districts
- Census 2011: state population with 2025 estimates
