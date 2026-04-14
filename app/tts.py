"""Text-to-Speech using gTTS (Google TTS)."""
import tempfile
from gtts import gTTS

GTTS_LANGS = {
    "hi": "hi", "en": "en", "bn": "bn", "ta": "ta", "te": "te",
    "mr": "mr", "gu": "gu", "ur": "ur", "pa": "pa", "kn": "kn",
    "ml": "ml", "ne": "ne", "fr": "fr", "es": "es", "pt": "pt",
    "de": "de", "ar": "ar", "zh-cn": "zh-CN", "ja": "ja", "ru": "ru",
    "tr": "tr", "vi": "vi", "th": "th", "id": "id", "ko": "ko",
    "sw": "sw", "tl": "tl", "my": "my", "am": "am", "yo": "yo",
}

def text_to_speech(text, lang="en", output_path=None):
    """Convert text → MP3 audio file using gTTS."""
    gtts_lang = GTTS_LANGS.get(lang, "en")
    if output_path is None:
        output_path = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False).name
    tts = gTTS(text=text, lang=gtts_lang, slow=False)
    tts.save(output_path)
    return output_path
