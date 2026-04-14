"""Speech-to-Text using OpenAI Whisper."""
import whisper
import os

_model = None

def load_model(size=None):
    global _model
    if _model is None:
        size = size or os.environ.get("WHISPER_MODEL", "base")
        print(f"🎤 Loading Whisper ({size})...")
        _model = whisper.load_model(size)
        print("✅ Whisper ready")
    return _model

def transcribe_audio(audio_path, language=None):
    """Transcribe audio file → text. Auto-detects language."""
    model = load_model()
    opts = {}
    if language:
        opts["language"] = language
    result = model.transcribe(audio_path, **opts)
    return {
        "text": result["text"].strip(),
        "language": result.get("language", "en")
    }
