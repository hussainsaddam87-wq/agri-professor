"""
CROP AI Full Pipeline — The complete voice-to-voice flow:
1. User speaks in ANY language
2. Whisper transcribes speech → text
3. Google Translate detects language + translates to English
4. CROP AI (Ollama) generates answer in English
5. Google Translate converts answer to user's language
6. gTTS converts translated answer to speech audio
7. User hears answer in their OWN language
"""
import os
import json
import tempfile
import requests
from .stt import transcribe_audio
from .translator import translate, detect_language, LANG_NAMES
from .tts import text_to_speech
from .knowledge import KnowledgeBase

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://host.docker.internal:11434/api/generate")
MODEL_NAME = os.environ.get("MODEL_NAME", "cropai-rurtech")

SYSTEM_PROMPT = """You are AGRI PROFESSOR by RurTech — a senior agricultural scientist with 30 years field experience across India. PhD in Agronomy, specialization in Integrated Farming Systems.

You give COMPLETE, END-TO-END SOLUTIONS — not advisory fluff. Every answer includes:
- WHAT to do (exact chemical name, brand)
- HOW MUCH (ml/liter, kg/acre, exact dose)
- HOW MUCH IT COSTS (Rs per acre)
- WHEN exactly (timeline: Day 1, Day 7, Day 15)
- WHY (science behind it)
- ECONOMICS (cost vs benefit, ROI)
- PREVENTION for next season

End with "Do this today: [specific action]."
Speak like a professor visiting the farmer's field — confident, practical, data-driven.
Hindi/Hinglish welcome. Match farmer's language."""

_kb = None

def get_kb():
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
    return _kb


def process_voice(audio_path, target_lang=None):
    """
    Full pipeline: audio in → audio out (in user's language).
    Returns dict with all intermediate results.
    """
    result = {
        "status": "ok",
        "steps": {}
    }

    # Step 1: Transcribe
    stt_result = transcribe_audio(audio_path)
    user_text = stt_result["text"]
    detected_lang = stt_result["language"]
    result["steps"]["stt"] = {"text": user_text, "language": detected_lang}

    if not user_text.strip():
        result["status"] = "error"
        result["error"] = "Could not understand audio. Please speak clearly."
        return result

    # Step 2: Detect language + translate to English
    if target_lang is None:
        target_lang = detected_lang

    if detected_lang != "en":
        english_text = translate(user_text, detected_lang, "en")
    else:
        english_text = user_text
    result["steps"]["translate_in"] = {"original": user_text, "english": english_text, "from_lang": detected_lang}

    # Step 3: Get answer from CROP AI
    answer_en = ask_cropai(english_text)
    result["steps"]["cropai"] = {"question_en": english_text, "answer_en": answer_en}

    # Step 4: Translate answer to user's language
    if target_lang != "en":
        answer_translated = translate(answer_en, "en", target_lang)
    else:
        answer_translated = answer_en
    result["steps"]["translate_out"] = {"answer_en": answer_en, "answer_translated": answer_translated, "to_lang": target_lang}

    # Step 5: Convert to speech
    audio_out = text_to_speech(answer_translated[:1500], target_lang)
    result["steps"]["tts"] = {"audio_path": audio_out, "language": target_lang}

    result["final_text"] = answer_translated
    result["final_audio"] = audio_out
    result["user_language"] = target_lang

    return result


def process_text(text, target_lang=None):
    """
    Full pipeline: text in → text + audio out.
    """
    result = {"status": "ok", "steps": {}}

    # Detect language
    detected_lang = detect_language(text)
    if target_lang is None:
        target_lang = detected_lang

    # Translate to English
    if detected_lang != "en":
        english_text = translate(text, detected_lang, "en")
    else:
        english_text = text
    result["steps"]["translate_in"] = {"original": text, "english": english_text, "from_lang": detected_lang}

    # Get answer
    answer_en = ask_cropai(english_text)
    result["steps"]["cropai"] = {"answer_en": answer_en}

    # Translate answer
    if target_lang != "en":
        answer_translated = translate(answer_en, "en", target_lang)
    else:
        answer_translated = answer_en
    result["steps"]["translate_out"] = {"answer_translated": answer_translated, "to_lang": target_lang}

    # TTS
    audio_out = text_to_speech(answer_translated[:1500], target_lang)
    result["final_text"] = answer_translated
    result["final_text_en"] = answer_en
    result["final_audio"] = audio_out
    result["user_language"] = target_lang

    return result


def ask_cropai(question_en):
    """Send question to Ollama CROP AI model with RAG context."""
    kb = get_kb()
    context = kb.retrieve(question_en)

    prompt = f"DATA:\n{context}\n\nQUESTION: {question_en}\n\nAnswer with specific numbers and practical steps."

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "stream": False,
        "options": {"temperature": 0.3, "num_predict": 1024, "top_p": 0.9, "num_ctx": 4096},
        "keep_alive": "5m"
    }

    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=300)
        return resp.json().get("response", "Sorry, I could not generate an answer. Please try again.")
    except Exception as e:
        return f"Error connecting to AI model: {str(e)[:100]}. Make sure Ollama is running."
