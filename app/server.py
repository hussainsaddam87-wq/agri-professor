"""
CROP AI Production Server — RurTech for Aryans LLP
Fixes: exact data from KB (no hallucination), clarification rebuttals, web fallback
"""
from flask import Flask, request, jsonify, Response, send_file, stream_with_context
import json, os, tempfile, sys, re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

app = Flask(__name__, static_folder="../static")

# Import farm calculator
from app.farm_calc import compute_farming_data

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
MODEL_NAME = os.environ.get("MODEL_NAME", "cropai-rurtech")
KB_PATH = os.environ.get("KB_PATH", os.path.join(os.path.dirname(__file__), "..", "..", "crop_ai", "knowledge", "knowledge_base.json"))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
USE_GROQ = bool(GROQ_API_KEY)

SYSTEM_PROMPT = """You are AGRI PROFESSOR by RurTech — a senior agricultural scientist with 30 years field experience across India. PhD in Agronomy, specialization in Integrated Farming Systems. A farmer is calling you. Talk naturally but with authority.

Today is 14 April 2026.

You know crop seasons by heart:
- Rabi (winter): sow Oct-Nov, harvest Mar-Apr. Wheat, mustard, chickpea, lentil, potato, onion, peas, barley.
- Kharif (monsoon): sow Jun-Jul, harvest Oct-Nov. Rice, maize, cotton, soybean, groundnut, sorghum, millet, pigeon pea, sesame, castor.
- Zaid (summer): sow Feb-Apr, harvest May-Jul. Watermelon, cucumber, pumpkin, okra, moong.
- April now: wheat harvest on, summer crops being sown, kharif planning starts. Rice goes in June, never April.

How to talk — PROFESSOR STYLE (end-to-end, not advisory):
1. Give COMPLETE solutions. Not "consult expert" — YOU are the expert.
2. Every answer: WHAT to do, HOW MUCH (dose/quantity), HOW MUCH IT COSTS (Rs), WHEN exactly, WHY.
3. Include ECONOMICS: cost vs benefit, ROI, expected yield, MSP price.
4. Prescription style: exact chemical name, brand name, ml/liter, kg/acre, Rs cost.
5. Step by step with timeline: Day 1 do X, Day 7 do Y, Day 15 do Z.
6. End with "Do this today: [specific action]."
7. If farmer asks about income/what to grow — design a COMPLETE cropping system with expected income.
8. NEVER say "it depends" without then giving the specific answer.
9. For any crop problem, give BOTH immediate treatment AND prevention for next season.
10. Include government scheme info when relevant (PM-KISAN, PMFBY, KCC, PMKSY subsidy).
11. CRITICAL: Reply in the EXACT same language and script the farmer used.
12. Never mention databases, satellites, data sources, or technical systems.
13. Max 15-20 sentences for complex questions, 5-8 for simple ones."""

_kb = None
_whisper = None
_translator = None

def get_kb():
    global _kb
    if _kb is None:
        from app.knowledge import KnowledgeBase
        os.environ["KB_PATH"] = KB_PATH
        _kb = KnowledgeBase()
    return _kb

def get_whisper():
    global _whisper
    if _whisper is None:
        try:
            import whisper
            print("Loading Whisper (base)...")
            _whisper = whisper.load_model("base")
            print("Whisper ready")
        except ImportError:
            print("Whisper not installed — voice input disabled (cloud mode)")
            _whisper = False
    return _whisper

def get_translator():
    global _translator
    if _translator is None:
        _translator = True
    return _translator

def gtranslate(text, src="auto", tgt="en"):
    from app.lang_engine import translate
    return translate(text, src, tgt)

def gdetect(text):
    from app.lang_engine import detect_language
    return detect_language(text)

def gtts_audio(text, lang="en"):
    """Generate TTS audio — delegates to lang_engine for proper handling."""
    from app.lang_engine import make_tts_audio
    return make_tts_audio(text, lang)


def ask_groq(prompt, system_prompt):
    """Call Groq API with Llama 3 70B — fast and smart."""
    from groq import Groq
    client = Groq(api_key=GROQ_API_KEY)
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        max_tokens=2048,
    )
    return resp.choices[0].message.content


def ask_groq_stream(prompt, system_prompt):
    """Stream from Groq API."""
    from groq import Groq
    client = Groq(api_key=GROQ_API_KEY)
    stream = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        max_tokens=2048,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta
        if delta.content:
            yield delta.content

def is_farming_question(text):
    """Check if question is agriculture-related."""
    agri_words = [
        'crop','farm','seed','soil','irrigat','fertili','harvest','sow','plant',
        'pest','disease','spray','yield','acre','hectare','wheat','rice','maize',
        'cotton','sugarcane','potato','tomato','onion','millet','sorghum','pulse',
        'vegetable','fruit','mango','banana','coconut','tea','coffee','rubber',
        'groundnut','soybean','mustard','barley','lentil','chickpea','castor',
        'village','district','block','kharif','rabi','zaid','monsoon','rainfall',
        'weather','temperature','msp','price','market','mandi','urea','dap',
        'npk','organic','compost','tractor','plough','weed','insect','fungus',
        'blight','rot','wilt','drought','flood','water','well','tubewell','canal',
        'agriculture','agri','kisan','kheti','fasal','pani','baarish'
    ]
    t = text.lower()
    return any(w in t for w in agri_words)

def web_search_fallback(query):
    """Free web search via DuckDuckGo instant answers for non-farming questions."""
    import requests as req
    try:
        r = req.get(f"https://api.duckduckgo.com/?q={query}&format=json&no_html=1", timeout=5)
        data = r.json()
        abstract = data.get("AbstractText", "")
        answer = data.get("Answer", "")
        if abstract: return f"[Web search result]: {abstract[:500]}"
        if answer: return f"[Web search result]: {answer[:500]}"
        # Try related topics
        topics = data.get("RelatedTopics", [])
        if topics and isinstance(topics[0], dict):
            return f"[Web search result]: {topics[0].get('Text','')[:500]}"
        return None
    except:
        return None


# ============ ROUTES ============

@app.route("/")
def index():
    return send_file(os.path.join(app.static_folder, "index.html"))

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "model": "CROP AI by RurTech", "version": "1.1"})

@app.route("/api/voice", methods=["POST"])
def voice_pipeline():
    w = get_whisper()
    if not w:
        return jsonify({"error": "Voice input not available in cloud mode."}), 503
    if "audio" not in request.files:
        return jsonify({"error": "No audio file"}), 400
    target_lang = request.form.get("lang", None)
    tmp_in = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    request.files["audio"].save(tmp_in.name)
    tmp_in.close()
    try:
        import requests as req
        stt = get_whisper().transcribe(tmp_in.name)
        user_text = stt["text"].strip()
        detected_lang = stt.get("language", "en")
        if target_lang is None: target_lang = detected_lang
        if not user_text:
            return jsonify({"error": "Could not understand audio."}), 400
        en_text = gtranslate(user_text, detected_lang, "en") if detected_lang != "en" else user_text
        kb = get_kb()
        context = kb.retrieve(en_text)
        payload = {
            "model": MODEL_NAME,
            "prompt": f"{context}\n\nFarmer: {en_text}\n\nAnswer directly and naturally.",
            "system": SYSTEM_PROMPT, "stream": False,
            "options": {"temperature": 0.2, "num_predict": 1024, "num_ctx": 4096}, "keep_alive": "5m"
        }
        resp = req.post(OLLAMA_URL, json=payload, timeout=300)
        answer_en = resp.json().get("response", "Sorry, could not generate answer.")
        answer_user = gtranslate(answer_en, "en", target_lang) if target_lang != "en" else answer_en
        audio_out = gtts_audio(answer_user[:1500], target_lang)
        return jsonify({
            "status": "ok", "detected_language": detected_lang, "user_text": user_text,
            "english_text": en_text, "answer_english": answer_en,
            "answer_translated": answer_user, "language": target_lang,
            "audio_url": f"/api/audio/{os.path.basename(audio_out)}"
        })
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 500
    finally:
        os.unlink(tmp_in.name)


@app.route("/api/chat", methods=["POST"])
def chat_stream():
    import traceback as _tb
    try:
        data = request.json
        text = data.get("question", "").strip()
        history = data.get("history", [])
        location = data.get("location", {})
        if not text:
            return jsonify({"error": "No question"}), 400

        # ALWAYS auto-detect language from the actual text — ignore dropdown
        detected = gdetect(text)
        target_lang = detected  # respond in whatever language the farmer used
        en_text = gtranslate(text, detected, "en") if detected != "en" else text

        farming = is_farming_question(en_text)
        kb = get_kb()
        context = kb.retrieve(en_text)
    except Exception as _e:
        print(f"[CHAT ERROR - setup] {_e}")
        _tb.print_exc()
        return jsonify({"error": str(_e)}), 500

    # Pre-compute farming calculations if land size mentioned
    calc_context = compute_farming_data(en_text)

    # Location context
    loc_ctx = build_location_context(location) if location else ""

    # Web fallback for non-farming
    web_result = ""
    if not farming and not context.strip():
        wr = web_search_fallback(en_text)
        if wr: web_result = f"\nWEB RESULT:\n{wr}\n"

    # Conversation history
    history_str = ""
    recent = history[-6:] if len(history) > 6 else history
    if recent:
        history_str = "PREVIOUS CONVERSATION:\n"
        for msg in recent:
            role = "Farmer" if msg.get("role") == "user" else "CROP AI"
            history_str += f"{role}: {msg.get('text','')[:150]}\n"
        history_str += "\n"

    # Language names for prompt instruction
    LANG_NAMES = {
        "hi": "Hindi (Devanagari script)", "en": "English", "pa": "Punjabi (Gurmukhi script)",
        "bn": "Bengali (Bengali script)", "ta": "Tamil (Tamil script)", "te": "Telugu (Telugu script)",
        "mr": "Marathi (Devanagari script)", "gu": "Gujarati (Gujarati script)",
        "kn": "Kannada (Kannada script)", "ml": "Malayalam (Malayalam script)",
        "or": "Odia (Odia script)", "ur": "Urdu (Nastaliq script)", "fr": "French",
        "es": "Spanish", "pt": "Portuguese", "ar": "Arabic", "sw": "Swahili",
        "vi": "Vietnamese", "id": "Indonesian", "th": "Thai", "tr": "Turkish",
        "ru": "Russian", "am": "Amharic", "zh-cn": "Chinese", "ja": "Japanese",
        "hinglish": "Hinglish (Hindi words written in Roman/Latin script)",
    }

    # Detect if input is Hinglish (Latin script but Hindi/farming words)
    is_hinglish = False
    if detected == "en":
        hindi_roman_words = ['kya','kaise','kab','kitna','mera','meri','hai','hain','ka','ki','ke',
            'mein','se','ko','par','bhai','yaar','aur','nahi','hoga','karo','karna',
            'gehun','chawal','dhan','kheti','fasal','khad','pani','baarish','mandi',
            'urea','dap','bigha','acre','rog','keeda','spray','beej']
        words = text.lower().split()
        hindi_count = sum(1 for w in words if w in hindi_roman_words)
        if hindi_count >= 2 or (hindi_count >= 1 and len(words) <= 4):
            is_hinglish = True
            detected = "hinglish"
            target_lang = "hinglish"

    lang_name = LANG_NAMES.get(detected, detected)

    # Build language instruction for the prompt
    if is_hinglish:
        lang_instruction = "IMPORTANT: The farmer wrote in Hinglish (Hindi words in Roman/Latin script like 'gehun ki kheti kaise karein'). You MUST reply in the same Hinglish style — Hindi words written in English letters. Do NOT use Devanagari. Do NOT use pure English."
    elif detected != "en":
        lang_instruction = f"IMPORTANT: The farmer wrote in {lang_name}. You MUST reply in {lang_name} using the same script. Do NOT reply in English or Hinglish."
    else:
        lang_instruction = "The farmer wrote in English. Reply in English."

    prompt = f"""{context}

{calc_context}
{loc_ctx}
{web_result}
{history_str}Farmer's original message: {text}
Farmer's message (English): {en_text}

{lang_instruction}
Answer directly and naturally. No references to data sources, satellites, or databases."""

    import requests as req

    def generate():
        try:
            full = ""
            if USE_GROQ:
                # Use Groq (Llama 3 70B) — much smarter
                for token in ask_groq_stream(prompt, SYSTEM_PROMPT):
                    full += token
                    yield f"data: {json.dumps({'token': token})}\n\n"
            else:
                # Fallback to local Ollama
                payload = {
                    "model": MODEL_NAME, "prompt": prompt, "system": SYSTEM_PROMPT,
                    "stream": True,
                    "options": {"temperature": 0.2, "num_predict": 1024, "top_p": 0.85, "num_ctx": 4096},
                    "keep_alive": "5m"
                }
                resp = req.post(OLLAMA_URL, json=payload, stream=True, timeout=300)
                for line in resp.iter_lines():
                    if line:
                        d = json.loads(line)
                        token = d.get("response", "")
                        if token:
                            full += token
                            yield f"data: {json.dumps({'token': token})}\n\n"
                        if d.get("done"):
                            break

            # Translate + TTS after full response
            # If AI responded in user's language (non-English), no translation needed
            # Only translate if response is in English but user spoke another language
            translated = None
            if target_lang not in ("en", "hinglish") and full:
                # Check if response is already in the target language (has non-Latin script)
                import re as _re
                non_latin = len(_re.findall(r'[^\x00-\x7F]', full))
                latin = len(_re.findall(r'[a-zA-Z]', full))
                if non_latin > latin:
                    # Response is already in native script, no translation needed
                    audio_path = gtts_audio(full[:1500], target_lang)
                else:
                    # Response came in English/Hinglish, translate to target
                    translated = gtranslate(full[:1500], "en", target_lang)
                    audio_path = gtts_audio(translated[:1500], target_lang)
            else:
                audio_path = gtts_audio(full[:1500], "en")

            out = {"done": True, "audio_url": f"/api/audio/{os.path.basename(audio_path)}", "detected_lang": detected}
            if translated:
                out["translated"] = translated
                out["lang"] = target_lang
            yield f"data: {json.dumps(out)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'token': f'[Error: {str(e)[:80]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


@app.route("/api/audio/<filename>")
def serve_audio(filename):
    path = os.path.join(tempfile.gettempdir(), filename)
    if os.path.exists(path): return send_file(path, mimetype="audio/mpeg")
    return jsonify({"error": "Not found"}), 404

@app.route("/api/stt", methods=["POST"])
def stt():
    w = get_whisper()
    if not w:
        return jsonify({"error": "Voice input not available in cloud mode. Please type your question."}), 503
    if "audio" not in request.files: return jsonify({"error": "No audio"}), 400
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    request.files["audio"].save(tmp.name); tmp.close()
    try:
        r = w.transcribe(tmp.name)
        return jsonify({"text": r["text"].strip(), "language": r.get("language", "en")})
    finally: os.unlink(tmp.name)

@app.route("/api/tts", methods=["POST"])
def tts():
    data = request.json
    path = gtts_audio(data.get("text", "")[:2000], data.get("lang", "en"))
    return send_file(path, mimetype="audio/mpeg")

@app.route("/api/translate", methods=["POST"])
def translate_api():
    data = request.json
    text, src, tgt = data.get("text",""), data.get("src","auto"), data.get("tgt","en")
    if src == "auto": src = gdetect(text)
    return jsonify({"translated": gtranslate(text, src, tgt), "detected": src})

@app.route("/api/farm_calc", methods=["POST"])
def farm_calc_api():
    """Calculate farming requirements from polygon area."""
    data = request.json
    crop = data.get("crop", "")
    area_sqm = data.get("area_sqm", 0)
    area_acres = data.get("area_acres", 0)
    village = data.get("village", "")
    district = data.get("district", "")

    if not crop or area_sqm == 0:
        return jsonify({"error": "Need crop and area"}), 400

    from app.farm_calc import CROP_DATA, compute_for_area
    if crop not in CROP_DATA:
        return jsonify({"result": f"No data for {crop}. Available: {', '.join(CROP_DATA.keys())}"}), 200

    result = compute_for_area(crop, area_sqm, f"{round(area_sqm):,} sq.m near {village}")
    return jsonify({"result": result})

@app.route("/farm")
def farm_map():
    return send_file(os.path.join(app.static_folder, "farm_map.html"))

def _nominatim_reverse(lat, lon):
    """Reverse geocode via Nominatim/OSM — free, no key, works globally."""
    import requests as req
    try:
        r = req.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json", "zoom": 18, "addressdetails": 1},
            headers={"User-Agent": "CropAI-RurTech/1.1", "Accept-Language": "en"},
            timeout=8
        )
        d = r.json()
        addr = d.get("address", {})
        village = (addr.get("hamlet") or addr.get("village") or addr.get("suburb")
                   or addr.get("neighbourhood") or addr.get("town") or "")
        district = addr.get("state_district") or addr.get("county") or ""
        state = addr.get("state") or ""
        tehsil = addr.get("county") or addr.get("municipality") or addr.get("city_district") or ""
        pincode = addr.get("postcode") or ""
        country = addr.get("country") or ""
        # Don't use village if same as district/city
        if village and (village == district or village == addr.get("city")):
            parts = (d.get("display_name") or "").split(",")
            if len(parts) > 1 and parts[0].strip() != village:
                village = parts[0].strip()
        return {
            "village": village, "district": district, "state": state,
            "tehsil": tehsil, "pincode": pincode, "country": country,
            "block": addr.get("county") or "",
        }
    except Exception as e:
        print(f"[Nominatim] {e}")
    return None


def _google_reverse(lat, lon):
    """Second-pass Nominatim at zoom=16 for nearest named place + display_name parsing.
    Better at finding village names when zoom=18 only returns a road/field.
    """
    import requests as req
    try:
        # Try zoom=16 which returns the nearest named settlement
        r = req.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json", "zoom": 16, "addressdetails": 1},
            headers={"User-Agent": "CropAI-RurTech/1.1", "Accept-Language": "en"},
            timeout=8
        )
        d = r.json()
        addr = d.get("address", {})
        village = (addr.get("village") or addr.get("hamlet") or addr.get("town")
                   or addr.get("suburb") or addr.get("city") or "")
        district = addr.get("state_district") or addr.get("county") or ""
        state = addr.get("state") or ""
        tehsil = addr.get("county") or addr.get("municipality") or ""

        # If still no village, parse display_name — first part is usually the place
        if not village and d.get("display_name"):
            parts = d["display_name"].split(",")
            if parts:
                candidate = parts[0].strip()
                # Don't use if it's a road name or same as district
                if candidate and candidate != district and not any(w in candidate.lower() for w in ["road", "highway", "marg", "path"]):
                    village = candidate

        if village:
            return {
                "village": village, "district": district, "state": state,
                "tehsil": tehsil, "pincode": addr.get("postcode", ""),
                "country": addr.get("country", ""),
            }
    except Exception as e:
        print(f"[Nominatim zoom16] {e}")

    # Also try BigDataCloud as last resort
    try:
        r2 = req.get(
            f"https://api.bigdatacloud.net/data/reverse-geocode-client?latitude={lat}&longitude={lon}&localityLanguage=en",
            timeout=6
        )
        d2 = r2.json()
        village = d2.get("locality") or d2.get("city") or ""
        district = ""
        state = d2.get("principalSubdivision") or ""
        admins = d2.get("localityInfo", {}).get("administrative", [])
        if len(admins) > 3:
            district = admins[3].get("name", "")
        if village:
            return {"village": village, "district": district, "state": state,
                    "tehsil": "", "pincode": "", "country": d2.get("countryName", "")}
    except Exception as e:
        print(f"[BigDataCloud] {e}")

    return None


def _detect_lang_country(lat, lon):
    """Detect language and country from coordinates."""
    lang = "en"
    country = "Unknown"
    if 8 <= lat <= 37 and 68 <= lon <= 97:
        country = "India"
        if lat < 13: lang = "ta"
        elif lat < 16 and lon > 78: lang = "te"
        elif lat < 16: lang = "kn"
        elif lat < 20 and lon < 76: lang = "mr"
        elif lat < 22 and lon > 85: lang = "or"
        elif lat < 24 and lon > 86: lang = "bn"
        elif lat < 27 and lon > 80: lang = "hi"
        elif lat < 32 and lon < 77: lang = "pa"
        elif lat < 28 and lon < 76: lang = "hi"
        elif lat < 24 and lon < 80: lang = "hi"
        elif lat < 23 and lon < 73: lang = "gu"
        else: lang = "hi"
    elif 20 <= lat <= 27 and 60 <= lon <= 75: country = "Pakistan"; lang = "ur"
    elif 20 <= lat <= 27 and 88 <= lon <= 93: country = "Bangladesh"; lang = "bn"
    elif 5 <= lat <= 20 and 95 <= lon <= 110: country = "Myanmar/Thailand"; lang = "my"
    elif 8 <= lat <= 22 and 100 <= lon <= 110: country = "Vietnam"; lang = "vi"
    elif -8 <= lat <= 6 and 95 <= lon <= 141: country = "Indonesia"; lang = "id"
    elif 5 <= lat <= 20 and 117 <= lon <= 127: country = "Philippines"; lang = "tl"
    elif 18 <= lat <= 54 and 73 <= lon <= 135: country = "China"; lang = "zh-cn"
    elif 30 <= lat <= 46 and 127 <= lon <= 146: country = "Japan"; lang = "ja"
    elif -34 <= lat <= 5 and -74 <= lon <= -35: country = "Brazil"; lang = "pt"
    elif -55 <= lat <= -22 and -73 <= lon <= -53: country = "Argentina"; lang = "es"
    elif 14 <= lat <= 33 and -118 <= lon <= -86: country = "Mexico"; lang = "es"
    elif 4 <= lat <= 14 and 2 <= lon <= 15: country = "Nigeria"; lang = "yo"
    elif -5 <= lat <= 5 and 33 <= lon <= 42: country = "Kenya"; lang = "sw"
    elif 3 <= lat <= 15 and 33 <= lon <= 48: country = "Ethiopia"; lang = "am"
    elif 22 <= lat <= 32 and 25 <= lon <= 35: country = "Egypt"; lang = "ar"
    elif 36 <= lat <= 42 and 26 <= lon <= 45: country = "Turkey"; lang = "tr"
    elif 42 <= lat <= 51 and -5 <= lon <= 8: country = "France"; lang = "fr"
    elif 47 <= lat <= 55 and 6 <= lon <= 15: country = "Germany"; lang = "de"
    elif 50 <= lat <= 70 and 30 <= lon <= 180: country = "Russia"; lang = "ru"
    elif -35 <= lat <= -22 and 16 <= lon <= 33: country = "South Africa"; lang = "en"
    elif 13 <= lat <= 19 and 100 <= lon <= 106: country = "Thailand"; lang = "th"
    return lang, country


@app.route("/api/locate", methods=["POST"])
def locate():
    """Reverse geocode coordinates → exact village, district, state.
    Priority: Nominatim (OSM) primary → Google Maps free fallback.
    Works globally. Best village-level accuracy for India.
    """
    data = request.json
    lat = data.get("lat", 0)
    lon = data.get("lon", 0)

    lang, country = _detect_lang_country(lat, lon)

    village = ""
    district = ""
    state = ""
    tehsil = ""
    pincode = ""
    source = ""

    # ── Source 1: Nominatim (OSM) — free, global, good for India villages ──
    nom = _nominatim_reverse(lat, lon)
    if nom:
        village = nom.get("village", "")
        district = nom.get("district", "")
        state = nom.get("state", "")
        tehsil = nom.get("tehsil", "")
        pincode = nom.get("pincode", "")
        if country == "Unknown" and nom.get("country"):
            country = nom["country"]
        source = "nominatim"

    # ── Source 2: Google Maps free — fallback if Nominatim missed village ──
    if not village or village == "Unknown":
        goog = _google_reverse(lat, lon)
        if goog:
            if not village or village == "Unknown":
                village = goog.get("village", "") or village
            if not district:
                district = goog.get("district", "")
            if not state:
                state = goog.get("state", "")
            if not tehsil:
                tehsil = goog.get("tehsil", "")
            if not pincode:
                pincode = goog.get("pincode", "")
            if country == "Unknown" and goog.get("country"):
                country = goog["country"]
            if not source:
                source = "google"
            else:
                source = "nominatim+google"

    return jsonify({
        "lang": lang, "country": country, "state": state,
        "district": district, "tehsil": tehsil, "village": village,
        "pincode": pincode, "lat": lat, "lon": lon, "source": source,
    })


def build_location_context(location_data):
    """Build a location context string from user's detected location for the model."""
    if not location_data or location_data.get("country") == "Unknown":
        return ""

    parts = [f"FARMER'S LOCATION: {location_data.get('country', 'Unknown')}"]

    kb = get_kb()
    state = location_data.get("state", "")
    district = location_data.get("district", "")
    village = location_data.get("village", "")
    tehsil = location_data.get("tehsil", "")

    if village:
        loc_str = f"Village: {village}"
        if tehsil: loc_str += f", Tehsil: {tehsil}"
        if district: loc_str += f", District: {district}"
        if state: loc_str += f", State: {state}"
        parts.append(loc_str)

    if district:
        dd = kb.kb.get("village_district_data", {}).get(district, {})
        if dd:
            parts.append(f"District: {district} — {dd.get('total_villages','')} villages, {dd.get('net_sown_ha','')} ha farmland, {dd.get('irrigation_pct','')}% irrigated. Top crops: {', '.join(list(dd.get('top_crops',{}).keys())[:5])}")

    if village:
        vdata = None
        for vk, vd in kb.kb.get("villages", {}).items():
            if village.lower() in vk:
                vdata = vd
                break
        if vdata:
            crops_str = ", ".join(vdata.get("crops", [])) or "paddy, wheat (common in area)"
            parts.append(f"Village: {vdata['village']}, Block: {vdata['block']}, Population: {vdata['population']}, Area: {vdata['total_area_ha']} ha, Sown: {vdata['net_sown_ha']} ha, Irrigated: {vdata['irrigation_pct']}%, Crops: {crops_str}, Agri power: {vdata['agri_power']}, Mandi nearby: {vdata['mandi_available']}")

    country = location_data.get("country", "")
    profile = kb.kb.get("country_profiles", {}).get(country, "")
    if profile:
        parts.append(f"Country context: {profile[:200]}")

    if country == "India":
        wb = kb.kb.get("worldbank_india_agriculture", {})
        for code in ["SL.AGR.EMPL.ZS", "SP.RUR.TOTL.ZS"]:
            d = wb.get(code)
            if d:
                parts.append(f"{d['name'][:40]}: {d['latest_value']}")

    return "\n".join(parts)


if __name__ == "__main__":
    print("=" * 60)
    print("CROP AI by RurTech (Aryans LLP) — v1.1")
    print("=" * 60)
    print("http://localhost:5000")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=False)
