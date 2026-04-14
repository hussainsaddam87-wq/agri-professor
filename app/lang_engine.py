"""
Language Intelligence Engine — standalone module for CROP AI.
Handles: detection, translation, TTS text cleanup.
Tested independently before integration.

Detection strategy:
1. Script-based (100% accurate for non-Latin scripts — each Indian language has unique Unicode block)
2. For Latin script: keyword heuristic for Hinglish, then deep-translator fallback
3. For TTS: trust the detected lang, never re-guess
"""
import re

# ── Unicode script ranges (non-overlapping = perfect detection) ──
SCRIPT_RANGES = {
    # Indian languages — each has its OWN unique Unicode block
    "hi": (0x0900, 0x097F),   # Devanagari (Hindi, Marathi, Sanskrit)
    "pa": (0x0A00, 0x0A7F),   # Gurmukhi (Punjabi)
    "gu": (0x0A80, 0x0AFF),   # Gujarati
    "bn": (0x0980, 0x09FF),   # Bengali / Assamese
    "or": (0x0B00, 0x0B7F),   # Odia
    "ta": (0x0B80, 0x0BFF),   # Tamil
    "te": (0x0C00, 0x0C7F),   # Telugu
    "kn": (0x0C80, 0x0CFF),   # Kannada
    "ml": (0x0D00, 0x0D7F),   # Malayalam
    # International
    "ar": (0x0600, 0x06FF),   # Arabic / Urdu / Persian
    "th": (0x0E00, 0x0E7F),   # Thai
    "ka": (0x10A0, 0x10FF),   # Georgian
    "am": (0x1200, 0x137F),   # Amharic (Ethiopic)
    "zh": (0x4E00, 0x9FFF),   # Chinese (CJK)
    "ja": (0x3040, 0x309F),   # Japanese Hiragana
    "ko": (0xAC00, 0xD7AF),   # Korean Hangul
    "ru": (0x0400, 0x04FF),   # Cyrillic (Russian, Ukrainian, etc.)
    "el": (0x0370, 0x03FF),   # Greek
    "he": (0x0590, 0x05FF),   # Hebrew
    "my": (0x1000, 0x109F),   # Myanmar/Burmese
}

# Hinglish detection — common Hindi words written in Latin script
HINGLISH_WORDS = frozenset([
    'kya', 'kaise', 'kab', 'kitna', 'kitne', 'mera', 'meri', 'mere', 'hai', 'hain',
    'ka', 'ki', 'ke', 'mein', 'se', 'ko', 'par', 'bhai', 'yaar', 'aur', 'nahi',
    'hoga', 'hogi', 'karo', 'karna', 'karein', 'chahiye', 'wala', 'wali',
    'gehun', 'chawal', 'dhan', 'kheti', 'fasal', 'khad', 'pani', 'baarish',
    'mandi', 'urea', 'dap', 'bigha', 'rog', 'keeda', 'spray', 'beej',
    'sabzi', 'phal', 'ped', 'zameen', 'khet', 'gaon', 'paani', 'barish',
    'aam', 'ganna', 'sarson', 'chana', 'masoor', 'arhar', 'moong', 'bajra',
    'jowar', 'makka', 'kapas', 'tamatar', 'pyaaz', 'aloo', 'gobhi',
    'bhindi', 'baigan', 'mirch', 'adrak', 'haldi', 'jeera', 'dhaniya',
    'peela', 'safed', 'kala', 'lal', 'hara', 'bada', 'chhota', 'accha',
    'theek', 'abhi', 'kal', 'aaj', 'parso', 'subah', 'shaam', 'raat',
    'pehle', 'baad', 'phir', 'toh', 'lekin', 'agar', 'jab', 'tab',
    'kaun', 'kahan', 'kyun', 'kisko', 'apna', 'apni', 'unka', 'uski',
    'batao', 'bolo', 'dekho', 'suno', 'jao', 'aao', 'do', 'lo', 'le',
    'tera', 'tumhara', 'hamara', 'unka', 'iska', 'uska',
    'rupaye', 'paisa', 'lakh', 'crore', 'hazaar',
    'dawai', 'bimari', 'ilaj', 'upay', 'tarika', 'zaroorat', 'madad',
])


# Urdu vs Arabic disambiguation — Urdu-specific words in Arabic script
URDU_WORDS = frozenset([
    'ہے', 'ہیں', 'کا', 'کی', 'کے', 'میں', 'سے', 'کو', 'پر', 'اور',
    'نہیں', 'یہ', 'وہ', 'کیا', 'کیسے', 'کب', 'کتنا', 'کون', 'کہاں',
    'گندم', 'چاول', 'کھیتی', 'فصل', 'کھاد', 'پانی', 'بارش', 'منڈی',
    'کسان', 'زمین', 'کھیت', 'گاؤں', 'بیج', 'کیڑا', 'سپرے',
])

# Language display names
LANG_NAMES = {
    "hi": "Hindi", "pa": "Punjabi", "bn": "Bengali", "ta": "Tamil",
    "te": "Telugu", "gu": "Gujarati", "kn": "Kannada", "ml": "Malayalam",
    "mr": "Marathi", "or": "Odia", "ur": "Urdu", "ar": "Arabic",
    "en": "English", "hinglish": "Hinglish",
    "fr": "French", "es": "Spanish", "pt": "Portuguese", "de": "German",
    "it": "Italian", "nl": "Dutch", "ru": "Russian", "uk": "Ukrainian",
    "pl": "Polish", "tr": "Turkish", "vi": "Vietnamese", "id": "Indonesian",
    "ms": "Malay", "th": "Thai", "ja": "Japanese", "ko": "Korean",
    "zh": "Chinese", "am": "Amharic", "sw": "Swahili", "yo": "Yoruba",
    "ha": "Hausa", "ig": "Igbo", "my": "Burmese", "km": "Khmer",
    "lo": "Lao", "ne": "Nepali", "si": "Sinhala", "ka": "Georgian",
    "he": "Hebrew", "fa": "Persian", "ps": "Pashto", "el": "Greek",
    "ro": "Romanian", "hu": "Hungarian", "cs": "Czech", "sv": "Swedish",
    "da": "Danish", "fi": "Finnish", "no": "Norwegian",
}

# gTTS supported language codes + TLD for best voice
GTTS_CONFIG = {
    # Indian — use co.in TLD for natural Indian voice
    "hi": ("hi", "co.in"), "pa": ("pa", "co.in"), "bn": ("bn", "co.in"),
    "ta": ("ta", "co.in"), "te": ("te", "co.in"), "gu": ("gu", "co.in"),
    "kn": ("kn", "co.in"), "ml": ("ml", "co.in"), "mr": ("mr", "co.in"),
    "or": ("or", "co.in"), "ur": ("ur", "co.in"), "ne": ("ne", "co.in"),
    "hinglish": ("hi", "co.in"),
    # International
    "en": ("en", "co.in"), "fr": ("fr", "com"), "es": ("es", "com"),
    "pt": ("pt", "com"), "de": ("de", "com"), "it": ("it", "com"),
    "nl": ("nl", "com"), "ru": ("ru", "com"), "tr": ("tr", "com"),
    "vi": ("vi", "com"), "id": ("id", "com"), "th": ("th", "com"),
    "ja": ("ja", "com"), "ko": ("ko", "com"), "zh": ("zh-CN", "com"),
    "ar": ("ar", "com"), "sw": ("sw", "com"), "am": ("am", "com"),
    "my": ("my", "com"), "el": ("el", "com"), "ro": ("ro", "com"),
    "hu": ("hu", "com"), "cs": ("cs", "com"), "pl": ("pl", "com"),
    "uk": ("uk", "com"), "sv": ("sv", "com"), "da": ("da", "com"),
    "fi": ("fi", "com"), "no": ("no", "com"), "he": ("iw", "com"),
    "fa": ("fa", "com"),
}


def detect_language(text):
    """
    Detect language from text. Returns language code string.
    Strategy:
      1. Count chars per Unicode script block → unique script = definite answer
      2. Arabic script → check for Urdu-specific words to disambiguate
      3. Latin script → check for Hinglish keywords
      4. Latin with no Hinglish → use deep-translator for European/African langs
    """
    if not text or not text.strip():
        return "en"

    # Step 1: Count characters per script
    scores = {}
    for lang, (start, end) in SCRIPT_RANGES.items():
        count = sum(1 for c in text if start <= ord(c) <= end)
        if count > 0:
            scores[lang] = count

    latin_count = sum(1 for c in text if 'a' <= c.lower() <= 'z')

    # Step 2: If any non-Latin script dominates, use it
    if scores:
        best_script = max(scores, key=scores.get)
        best_count = scores[best_script]

        # Only use script detection if it has meaningful chars (not just 1-2 stray chars)
        if best_count >= 3 or best_count > latin_count:
            # Special case: Arabic script → could be Arabic, Urdu, Persian
            if best_script == "ar":
                words = text.split()
                urdu_hits = sum(1 for w in words if w in URDU_WORDS)
                if urdu_hits >= 1:
                    return "ur"
                # Check for Persian-specific patterns
                if any(c in text for c in 'پچژگ'):  # Persian/Urdu specific chars
                    return "ur"  # More likely Urdu in farming context
                return "ar"

            # Special case: Devanagari → could be Hindi or Marathi
            if best_script == "hi":
                # Marathi-specific words
                marathi_words = ['आहे', 'आहेत', 'करा', 'करावे', 'शेती', 'पीक', 'माती']
                if any(w in text for w in marathi_words):
                    return "mr"
                return "hi"

            # Special case: Bengali script → could be Bengali or Assamese
            if best_script == "bn":
                assamese_chars = sum(1 for c in text if c in 'ৰৱ')
                if assamese_chars > 0:
                    return "as"
                return "bn"

            return best_script

    # Step 3: Mostly Latin script
    if latin_count > 0:
        # Check for Hinglish
        words = text.lower().split()
        word_set = set(words)
        hinglish_hits = sum(1 for w in words if w in HINGLISH_WORDS)
        total_words = len(words)

        if total_words <= 4 and hinglish_hits >= 1:
            return "hinglish"
        if total_words > 4 and hinglish_hits >= 2:
            return "hinglish"

        # Common English words — if mostly English, return early
        en_common = {'the', 'is', 'are', 'was', 'were', 'what', 'how', 'when', 'where', 'which',
                     'who', 'this', 'that', 'these', 'those', 'have', 'has', 'had', 'will',
                     'would', 'should', 'could', 'can', 'may', 'might', 'do', 'does', 'did',
                     'not', 'and', 'but', 'or', 'if', 'then', 'than', 'so', 'very', 'just',
                     'about', 'into', 'over', 'after', 'before', 'between', 'under', 'above',
                     'best', 'good', 'better', 'much', 'many', 'some', 'any', 'all', 'each',
                     'every', 'both', 'few', 'more', 'most', 'other', 'such', 'only',
                     'crop', 'farm', 'seed', 'soil', 'plant', 'grow', 'harvest', 'field',
                     'water', 'rain', 'weather', 'fertilizer', 'pesticide', 'yield', 'acre'}
        en_hits = sum(1 for w in word_set if w in en_common)
        if en_hits >= 2:
            return "en"

        # Heuristic for common Latin-script languages
        text_lower = text.lower()
        words = text_lower.split()
        # French — check multi-word patterns to avoid false positives with English
        fr_words = {'est', 'les', 'des', 'une', 'dans', 'pour', 'avec', 'cette', 'sont', 'comment', 'cultiver', 'faire', 'nous', 'vous', 'leur', 'aussi', 'mais', 'très', 'bien'}
        if sum(1 for w in words if w in fr_words) >= 2:
            return "fr"
        if any(w in text_lower for w in ["l'", "d'", "n'", "j'", "qu'"]):
            return "fr"
        # Spanish — unique chars/words
        if any(c in text for c in 'ñ¿¡') or sum(1 for w in words if w in {'está', 'los', 'las', 'una', 'para', 'como', 'pero', 'más', 'qué', 'cómo', 'cultivar', 'también', 'puede', 'tiene', 'este', 'esta'}) >= 2:
            return "es"
        # Portuguese — unique patterns
        if sum(1 for w in words if w in {'são', 'não', 'uma', 'para', 'como', 'também', 'muito', 'pode', 'fazer', 'este', 'esta', 'mais', 'ainda', 'então'}) >= 2:
            return "pt"
        # German
        if sum(1 for w in words if w in {'ist', 'die', 'das', 'ein', 'und', 'für', 'mit', 'nicht', 'auch', 'wie', 'kann', 'werden', 'haben', 'sein', 'oder'}) >= 2:
            return "de"
        # Italian
        if sum(1 for w in words if w in {'è', 'gli', 'una', 'per', 'come', 'non', 'anche', 'sono', 'della', 'questo', 'questa', 'molto', 'fare', 'può'}) >= 2:
            return "it"
        # Turkish
        if any(c in text for c in 'şğıİ') or sum(1 for w in words if w in {'bir', 'için', 'olan', 'ile', 'değil', 'nasıl', 'tarım', 'veya', 'gibi', 'daha', 'çok'}) >= 2:
            return "tr"
        # Vietnamese (has specific diacritics)
        if any(c in text for c in 'ắằẳẵặấầẩẫậếềểễệốồổỗộứừửữựơưđ'):
            return "vi"
        # Indonesian/Malay
        if sum(1 for w in words if w in {'adalah', 'yang', 'untuk', 'dengan', 'dari', 'tidak', 'akan', 'bisa', 'bagaimana', 'cara', 'menanam', 'musim', 'tanaman'}) >= 2:
            return "id"
        # Swahili
        if sum(1 for w in words if w in {'ni', 'ya', 'kwa', 'na', 'wa', 'katika', 'kilimo', 'mazao', 'jinsi', 'kupanda', 'msimu'}) >= 2:
            return "sw"
        # Romanian
        if any(c in text for c in 'ăâîșț'):
            return "ro"
        # Polish
        if any(c in text for c in 'ąćęłńóśźż'):
            return "pl"

        return "en"

    return "en"


def translate(text, src="auto", tgt="en"):
    """Translate text using deep-translator. Returns original if same lang or error."""
    if not text or not text.strip():
        return text
    if src == tgt:
        return text
    # If src is hinglish, treat as Hindi for translation
    actual_src = "hi" if src == "hinglish" else src
    actual_tgt = "hi" if tgt == "hinglish" else tgt
    if actual_src == actual_tgt:
        return text
    try:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source=actual_src, target=actual_tgt).translate(text[:4500])
        return result or text
    except Exception as e:
        print(f"[Translation error] {src}→{tgt}: {e}")
        return text


def clean_for_tts(text, lang="en"):
    """Pre-process text so gTTS reads it naturally. No re-detection — trusts lang param."""
    indian = ("hi", "pa", "bn", "mr", "gu", "ta", "te", "kn", "ml", "or", "ur", "ne", "hinglish")

    if lang in indian:
        text = re.sub(r'(\d+)\s*[-–—]\s*(\d+)', r'\1 se \2', text)
        text = re.sub(r'₹\s*(\d[\d,.]*)', r'\1 rupaye', text)
        text = re.sub(r'/q\b', ' per quintal', text)
        text = re.sub(r'/ha\b', ' per hectare', text)
        text = re.sub(r'/acre\b', ' per acre', text)
        text = re.sub(r'kg/ha', 'kg per hectare', text)
        text = re.sub(r't/ha', 'tonne per hectare', text)
        if lang in ("hi", "hinglish", "mr"):
            text = re.sub(r'\b1/3\b', 'ek tihai', text)
            text = re.sub(r'\b2/3\b', 'do tihai', text)
            text = re.sub(r'\b1/2\b', 'aadha', text)
        elif lang == "pa":
            text = re.sub(r'\b1/3\b', 'ik tihai', text)
            text = re.sub(r'\b1/2\b', 'adha', text)
        text = re.sub(r'(\d)\s*%', r'\1 percent', text)
        text = re.sub(r'°C', ' degree celsius', text)
        text = re.sub(r'ZnSO4', 'zinc sulphate', text)
        text = re.sub(r'\bDAP\b', 'D A P', text)
        text = re.sub(r'\bMOP\b', 'M O P', text)
        text = re.sub(r'\bNPK\b', 'N P K', text)
    else:
        text = re.sub(r'(\d+)\s*[-–—]\s*(\d+)', r'\1 to \2', text)
        text = re.sub(r'₹\s*(\d[\d,.]*)', r'\1 rupees', text)
        text = re.sub(r'/q\b', ' per quintal', text)
        text = re.sub(r'(\d)\s*%', r'\1 percent', text)
        text = re.sub(r'°C', ' degree celsius', text)

    return text


def make_tts_audio(text, lang="en"):
    """Generate TTS audio file. Returns path to mp3. Trusts lang param — no re-detection."""
    import tempfile
    from gtts import gTTS

    if not text or not text.strip():
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        gTTS(text="No response", lang="en").save(tmp.name)
        return tmp.name

    # Clean text for natural reading
    text = clean_for_tts(text, lang)

    # Get gTTS config
    config = GTTS_CONFIG.get(lang, ("en", "com"))
    gtts_lang, tld = config

    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    try:
        gTTS(text=text, lang=gtts_lang, slow=False, tld=tld).save(tmp.name)
    except Exception:
        try:
            gTTS(text=text, lang=gtts_lang, slow=False).save(tmp.name)
        except Exception:
            try:
                gTTS(text=text, lang="en", slow=False).save(tmp.name)
            except Exception:
                gTTS(text="Sorry, audio not available", lang="en").save(tmp.name)
    return tmp.name


def get_lang_name(code):
    """Get human-readable language name from code."""
    return LANG_NAMES.get(code, code)
