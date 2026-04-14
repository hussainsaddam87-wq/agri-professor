"""Translation using Google Translate (googletrans)."""
from googletrans import Translator

_translator = None

LANG_NAMES = {
    "hi": "Hindi", "en": "English", "bn": "Bengali", "ta": "Tamil",
    "te": "Telugu", "mr": "Marathi", "gu": "Gujarati", "ur": "Urdu",
    "pa": "Punjabi", "kn": "Kannada", "ml": "Malayalam", "or": "Odia",
    "as": "Assamese", "ne": "Nepali",
    "fr": "French", "es": "Spanish", "pt": "Portuguese", "de": "German",
    "ar": "Arabic", "zh-cn": "Chinese", "ja": "Japanese", "ru": "Russian",
    "tr": "Turkish", "vi": "Vietnamese", "th": "Thai", "id": "Indonesian",
    "ko": "Korean", "sw": "Swahili", "am": "Amharic", "my": "Burmese",
    "tl": "Filipino", "yo": "Yoruba", "ha": "Hausa",
}

def get_translator():
    global _translator
    if _translator is None:
        _translator = Translator()
    return _translator

def translate(text, src="auto", tgt="en"):
    if not text or not text.strip() or src == tgt:
        return text
    try:
        return get_translator().translate(text, src=src, dest=tgt).text
    except Exception as e:
        print(f"⚠️ Translation error: {e}")
        return text

def detect_language(text):
    if not text or not text.strip():
        return "en"
    try:
        return get_translator().detect(text).lang or "en"
    except:
        return _detect_by_script(text)

def _detect_by_script(text):
    scripts = [
        ('\u0900', '\u097F', 'hi'), ('\u0980', '\u09FF', 'bn'),
        ('\u0B80', '\u0BFF', 'ta'), ('\u0C00', '\u0C7F', 'te'),
        ('\u0A80', '\u0AFF', 'gu'), ('\u0A00', '\u0A7F', 'pa'),
        ('\u0C80', '\u0CFF', 'kn'), ('\u0D00', '\u0D7F', 'ml'),
        ('\u0B00', '\u0B7F', 'or'), ('\u0600', '\u06FF', 'ar'),
        ('\u4E00', '\u9FFF', 'zh-cn'), ('\u3040', '\u30FF', 'ja'),
        ('\u0400', '\u04FF', 'ru'), ('\u0E00', '\u0E7F', 'th'),
        ('\uAC00', '\uD7AF', 'ko'),
    ]
    for start, end, lang in scripts:
        if any(start <= c <= end for c in text):
            return lang
    return "en"
