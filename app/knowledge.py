"""Knowledge Base — loads JSON and does comprehensive keyword retrieval for RAG.
Pulls from ALL knowledge sections: crops, food security, fertilizer, pest data,
KCC farmer Q&A, state/district data, rainfall, temperature, World Bank, etc.
Designed for Groq/Llama 3.3 70B which can handle larger context windows.
"""
import json
import os

KB_PATH = os.environ.get("KB_PATH", "/app/data/knowledge_base.json")

SHORT_NAMES = {
    "rice": "Rice", "wheat": "Wheat", "maize": "Maize (corn)", "corn": "Maize (corn)",
    "potato": "Potatoes", "potatoes": "Potatoes", "tomato": "Tomatoes", "tomatoes": "Tomatoes",
    "onion": "Onions and shallots, dry (excluding dehydrated)", "onions": "Onions and shallots, dry (excluding dehydrated)",
    "sugarcane": "Sugar cane", "sugar cane": "Sugar cane", "cotton": "Seed cotton, unginned",
    "soybean": "Soya beans", "soya": "Soya beans", "soy": "Soya beans",
    "groundnut": "Groundnuts, excluding shelled", "peanut": "Groundnuts, excluding shelled",
    "chickpea": "Chick peas, dry", "chana": "Chick peas, dry",
    "banana": "Bananas", "mango": "Mangoes, guavas and mangosteens",
    "coconut": "Coconuts, in shell", "coffee": "Coffee, green", "tea": "Tea leaves",
    "chilli": "Chillies and peppers, green (Capsicum spp. and Pimenta spp.)",
    "chili": "Chillies and peppers, green (Capsicum spp. and Pimenta spp.)",
    "pepper": "Pepper (Piper spp.), raw", "okra": "Okra",
    "brinjal": "Eggplants (aubergines)", "eggplant": "Eggplants (aubergines)",
    "cabbage": "Cabbages", "cauliflower": "Cauliflowers and broccoli",
    "carrot": "Carrots and turnips", "cucumber": "Cucumbers and gherkins",
    "watermelon": "Watermelons", "pumpkin": "Pumpkins, squash and gourds",
    "lentil": "Lentils, dry", "masoor": "Lentils, dry",
    "mustard": "Rape or colza seed", "barley": "Barley",
    "millet": "Millet", "bajra": "Millet", "sorghum": "Sorghum", "jowar": "Sorghum",
    "pigeon pea": "Pigeon peas, dry", "arhar": "Pigeon peas, dry", "toor": "Pigeon peas, dry",
    "jute": "Jute, raw or retted", "rubber": "Natural rubber in primary forms",
    "apple": "Apples", "grape": "Grapes", "orange": "Oranges",
    "lemon": "Lemons and limes", "papaya": "Papayas", "pineapple": "Pineapples",
    "strawberry": "Strawberries", "sesame": "Sesame seed", "til": "Sesame seed",
    "sunflower": "Sunflower seed", "castor": "Castor oil seeds",
    "cashew": "Cashew nuts, in shell", "areca": "Areca nuts",
    "cardamom": "Nutmeg, mace, cardamoms, raw", "ginger": "Ginger, raw",
    "garlic": "Green garlic", "peas": "Peas, green", "moong": "Beans, dry",
    "urad": "Beans, dry", "safflower": "Safflower seed", "linseed": "Linseed",
    "tobacco": "Unmanufactured tobacco", "walnut": "Walnuts, in shell",
    "almond": "Almonds, in shell", "cherry": "Cherries", "peach": "Peaches and nectarines",
    "pear": "Pears", "fig": "Figs", "kiwi": "Kiwi fruit", "cocoa": "Cocoa beans",
    "cassava": "Cassava, fresh", "sweet potato": "Sweet potatoes", "yam": "Yams",
}


class KnowledgeBase:
    def __init__(self):
        print(f"📂 Loading knowledge base from {KB_PATH}...")
        with open(KB_PATH, encoding="utf-8") as f:
            self.kb = json.load(f)
        print(f"✅ Loaded ({len(self.kb)} sections)")

    def _match_crops(self, q):
        """Find all crops mentioned in the question."""
        crops = []
        for short, full in SHORT_NAMES.items():
            if short in q and full not in crops:
                crops.append(full)
        # Also check india_crops keys directly
        for crop_name in self.kb.get("india_crops", {}):
            simple = crop_name.lower().split(",")[0].split("(")[0].strip()
            if simple in q and crop_name not in crops:
                crops.append(crop_name)
        return crops

    def _match_countries(self, q):
        """Find all countries mentioned in the question."""
        countries = []
        for c in self.kb.get("country_profiles", {}):
            if c.lower() in q:
                countries.append(c)
        return countries

    def _match_states(self, q):
        """Find Indian states mentioned in the question."""
        states = []
        state_aliases = {
            "up": "Uttar Pradesh", "mp": "Madhya Pradesh", "ap": "Andhra Pradesh",
            "hp": "Himachal Pradesh", "wb": "West Bengal", "tn": "Tamil Nadu",
            "jk": "Jammu And Kashmir", "uk": "Uttarakhand",
            "punjab": "Punjab", "haryana": "Haryana", "rajasthan": "Rajasthan",
            "gujarat": "Gujarat", "maharashtra": "Maharashtra", "karnataka": "Karnataka",
            "kerala": "Kerala", "bihar": "Bihar", "jharkhand": "Jharkhand",
            "odisha": "Odisha", "orissa": "Odisha", "assam": "Assam",
            "chhattisgarh": "Chhattisgarh", "goa": "Goa", "telangana": "Telangana",
        }
        for alias, full in state_aliases.items():
            if alias in q and full not in states:
                states.append(full)
        for s in self.kb.get("india_states_data", {}):
            if s.lower() in q and s not in states:
                states.append(s)
        return states

    def retrieve(self, question):
        """Comprehensive retrieval across ALL knowledge sections."""
        q = question.lower()
        parts = []

        crops = self._match_crops(q)
        countries = self._match_countries(q)
        states = self._match_states(q)

        # ── 1. India crop stats (area, yield) ──
        for crop in crops:
            stats = self.kb.get("india_crops", {}).get(crop, {})
            if stats:
                info = ", ".join(f"{k}: {v}" for k, v in stats.items())
                parts.append(f"INDIA CROP — {crop}: {info}")

        # ── 2. Crop damage thresholds ──
        for crop in crops:
            damage = self.kb.get("crop_damage", {}).get(crop, {})
            for dtype, info in damage.items():
                parts.append(f"CROP DAMAGE — {crop} — {dtype}: {info}")

        # ── 3. MSP Prices ──
        msp_kw = ["msp", "price", "support price", "rate", "mandi", "market price", "cost", "sell"]
        show_msp = any(kw in q for kw in msp_kw)
        for msp_crop, msp_data in self.kb.get("msp_prices", {}).items():
            if crops:
                for crop in crops:
                    simple = crop.lower().split(",")[0].split("(")[0].strip()
                    if simple in msp_crop.lower() or msp_crop.lower() in crop.lower():
                        parts.append(
                            f"MSP — {msp_crop}: ₹{msp_data.get('msp_2025_26','?')}/q (2025-26), "
                            f"was ₹{msp_data.get('msp_2024_25','?')} (2024-25), change {msp_data.get('change_pct','?')}%"
                        )
            elif show_msp:
                parts.append(f"MSP — {msp_crop}: ₹{msp_data.get('msp_2025_26','?')}/q (2025-26)")

        # ── 4. State-wise crop data ──
        for crop in crops:
            state_data = self.kb.get("india_crop_state_data", {}).get(crop, {})
            if state_data:
                if states:
                    for st in states:
                        sd = state_data.get(st, {})
                        if sd:
                            parts.append(
                                f"STATE DATA — {crop} in {st}: yield {sd.get('yield_t_ha','')} t/ha, "
                                f"area {sd.get('area_lakh_ha','')} lakh ha, "
                                f"production {sd.get('production_lakh_tonnes','')} lakh tonnes, season {sd.get('season','')}"
                            )
                else:
                    top = sorted(state_data.items(),
                                 key=lambda x: float(x[1].get("production_lakh_tonnes", 0) or 0),
                                 reverse=True)[:5]
                    for st, sd in top:
                        parts.append(
                            f"STATE DATA — {crop} in {st}: yield {sd.get('yield_t_ha','')} t/ha, "
                            f"area {sd.get('area_lakh_ha','')} lakh ha, "
                            f"production {sd.get('production_lakh_tonnes','')} lakh tonnes"
                        )

        # ── 5. India states data (season-wise area/production/yield) ──
        for st in states:
            sd = self.kb.get("india_states_data", {}).get(st, {})
            if sd:
                if crops:
                    for crop in crops:
                        # Match crop name in states data keys
                        for crop_key, seasons in sd.items():
                            if crop.lower().split(",")[0] in crop_key.lower() or crop_key.lower() in crop.lower():
                                for season, vals in seasons.items():
                                    area = vals.get("area_2024_25", "")
                                    prod = vals.get("production_2024_25", "")
                                    yld = vals.get("yield_kg_per_ha_2024_25", "")
                                    if area or prod:
                                        parts.append(
                                            f"STATE DETAIL — {crop_key} ({season}) in {st}: "
                                            f"area {area} lakh ha, production {prod} lakh tonnes, yield {yld} kg/ha (2024-25)"
                                        )
                else:
                    # Show top crops for the state
                    shown = 0
                    for crop_key, seasons in sd.items():
                        if shown >= 5:
                            break
                        for season, vals in seasons.items():
                            prod = vals.get("production_2024_25", "")
                            if prod and str(prod) != "nan" and float(str(prod).replace("nan","0") or 0) > 0:
                                parts.append(f"STATE CROP — {st}: {crop_key} ({season}), production {prod} lakh tonnes (2024-25)")
                                shown += 1
                                break

        # ── 6. Crop trends (multi-year) ──
        trend_kw = ["trend", "growth", "increase", "decrease", "year", "production", "area"]
        if any(kw in q for kw in trend_kw):
            for t in self.kb.get("india_crop_trends", []):
                crop_name = t.get("Crop", "")
                if crops:
                    for crop in crops:
                        if crop.lower().split(",")[0] in crop_name.lower() or crop_name.lower() in crop.lower():
                            parts.append(
                                f"TREND — {crop_name} ({t.get('Season','')}): "
                                f"Area 2021-22: {t.get('Area-2021-22','')}, 2024-25: {t.get('Area-2024-25','')} lakh ha. "
                                f"Production 2021-22: {t.get('Production-2021-22','')}, 2024-25: {t.get('Production-2024-25','')} lakh tonnes"
                            )
                            break

        # ── 7. Pest database ──
        pest_kw = ["pest", "insect", "disease", "fungus", "blight", "rot", "wilt", "bug",
                    "aphid", "borer", "mite", "caterpillar", "spray", "keeda", "rog"]
        if any(kw in q for kw in pest_kw):
            for pest in self.kb.get("pest_database", []):
                pname = str(pest.get("name", "")).lower()
                if any(w in pname for w in q.split() if len(w) > 3):
                    parts.append(
                        f"PEST — {pest.get('name','')}: affects {pest.get('affectedCrops','')}. "
                        f"Symptoms: {str(pest.get('symptoms',''))[:200]}. "
                        f"Control: {str(pest.get('control',''))[:200]}"
                    )

        # ── 8. KCC knowledge (real farmer Q&A from Kisan Call Centre) ──
        for crop in crops:
            for key, kcc in self.kb.get("kcc_knowledge", {}).items():
                kcc_crop = kcc.get("crop", "").lower()
                if kcc_crop in crop.lower() or crop.lower().split(",")[0] in kcc_crop:
                    qtype = kcc.get("query_type", "").lower()
                    if any(w in q for w in qtype.split() if len(w) > 3):
                        parts.append(
                            f"KCC — {kcc['crop']} ({kcc['query_type']}): "
                            f"Q: {kcc.get('sample_question','')[:120]} "
                            f"A: {kcc.get('answer','')[:250]}"
                        )
                        break

        # ── 9. Village data ──
        for vkey, vd in self.kb.get("villages", {}).items():
            vn = vd.get("village", "").lower()
            if vn and len(vn) > 3 and vn in q:
                crops_str = ", ".join(vd.get("crops", [])) or "Not recorded"
                parts.append(
                    f"VILLAGE — {vd['village']}, Block: {vd['block']}, District: {vd['district']}. "
                    f"Pop: {vd['population']}, Area: {vd['total_area_ha']}ha, Sown: {vd['net_sown_ha']}ha, "
                    f"Irrigated: {vd['irrigation_pct']}%, Tubewell: {vd.get('tubewell_ha','')}ha, "
                    f"Canal: {vd.get('canal_ha','')}ha. Crops: {crops_str}. "
                    f"Mandi: {vd.get('mandi_available','')}, Bank: {vd.get('bank_available','')}"
                )

        # ── 10. District data ──
        for dn, dd in self.kb.get("village_district_data", {}).items():
            if dn.lower() in q:
                parts.append(
                    f"DISTRICT — {dn}: {dd['total_villages']} villages, {dd['net_sown_ha']}ha sown, "
                    f"{dd['irrigation_pct']}% irrigated. Top crops: {', '.join(list(dd.get('top_crops',{}).keys())[:5])}"
                )
                for bname, binfo in dd.get("blocks", {}).items():
                    if bname.lower() in q:
                        parts.append(
                            f"BLOCK — {bname} ({dn}): {binfo['villages']} villages, "
                            f"{binfo['net_sown_ha']}ha sown, {binfo['irrigation_pct']}% irrigated"
                        )

        # ── 11. Country profiles ──
        for c in countries:
            p = self.kb.get("country_profiles", {}).get(c, "")
            if p:
                parts.append(f"COUNTRY — {c}: {p}")

        # ── 12. Food security ──
        food_kw = ["food security", "hunger", "nutrition", "undernourish", "malnutrition",
                    "stunting", "wasting", "anemia", "obesity", "calorie", "protein"]
        if any(kw in q for kw in food_kw) or countries:
            for c in (countries or ["India"]):
                fs = self.kb.get("food_security", {}).get(c, {})
                if fs:
                    for item_name, elements in list(fs.items())[:5]:
                        for el, val in elements.items():
                            if isinstance(val, dict):
                                parts.append(
                                    f"FOOD SECURITY — {c} — {item_name}: "
                                    f"{val.get('value','')} {val.get('unit','')} ({val.get('year','')})"
                                )

        # ── 13. Fertilizer data ──
        fert_kw = ["fertilizer", "fertiliser", "urea", "dap", "npk", "nitrogen", "phosphorus",
                    "potash", "nutrient", "khad"]
        if any(kw in q for kw in fert_kw):
            for c in (countries or ["India"]):
                fd = self.kb.get("fertilizer", {}).get(c, {})
                if fd:
                    for nutrient, data in list(fd.items())[:3]:
                        for element, val in data.items():
                            if isinstance(val, dict):
                                parts.append(
                                    f"FERTILIZER — {c} — {nutrient} ({element}): "
                                    f"{val.get('value','')} {val.get('unit','')} ({val.get('year','')})"
                                )

        # ── 14. Rainfall data ──
        rain_kw = ["rain", "rainfall", "monsoon", "baarish", "barish", "precipitation"]
        if any(kw in q for kw in rain_kw):
            rainfall = self.kb.get("india_rainfall", [])
            if rainfall:
                latest = rainfall[-1] if rainfall else {}
                parts.append(
                    f"RAINFALL — India ({latest.get('YEAR','')}): Annual {latest.get('ANNUAL','')}mm, "
                    f"Jun-Sep (monsoon): {latest.get('Jun-Sep','')}mm, "
                    f"Jan-Feb: {latest.get('Jan-Feb','')}mm, Mar-May: {latest.get('Mar-May','')}mm"
                )

        # ── 15. Temperature data ──
        temp_kw = ["temperature", "heat", "cold", "weather", "climate", "garmi", "sardi", "taapmaan"]
        if any(kw in q for kw in temp_kw):
            temps = self.kb.get("india_temperature", [])
            if temps:
                latest = temps[-1] if temps else {}
                parts.append(
                    f"TEMPERATURE — India ({latest.get('YEAR','')}): "
                    f"Annual min {latest.get('ANNUAL - MIN','')}°C, max {latest.get('ANNUAL - MAX','')}°C. "
                    f"Summer (Mar-May): {latest.get('MAR-MAY - MIN','')}-{latest.get('MAR-MAY - MAX','')}°C. "
                    f"Monsoon (Jun-Sep): {latest.get('JUN-SEP - MIN','')}-{latest.get('JUN-SEP - MAX','')}°C"
                )

        # ── 16. World Bank India ──
        if "india" in q or not countries:
            wb_keys = {
                "SP.POP.TOTL": "Population", "SP.RUR.TOTL.ZS": "Rural %",
                "NV.AGR.TOTL.ZS": "Agriculture % GDP", "SL.AGR.EMPL.ZS": "Agri Employment %",
                "AG.LND.ARBL.ZS": "Arable Land %", "AG.LND.IRIG.AG.ZS": "Irrigated %",
            }
            wb = self.kb.get("worldbank_india_agriculture", {})
            for code, label in wb_keys.items():
                d = wb.get(code)
                if d:
                    parts.append(
                        f"WB INDIA — {label}: {d['latest_value']} ({d['latest_year']}), "
                        f"was {d.get('value_2001','N/A')} in 2001"
                    )

        # ── 17. World Bank global ──
        if any(kw in q for kw in ["world", "global", "compare", "country"]):
            wb_w = self.kb.get("worldbank_world_agriculture", {})
            for code in ["SP.POP.TOTL", "NV.AGR.TOTL.ZS", "SL.AGR.EMPL.ZS"]:
                d = wb_w.get(code)
                if d:
                    parts.append(f"WB GLOBAL — {d['name'][:60]}: {d['latest_value']} ({d['latest_year']})")

        # ── 18. Census data ──
        census_kw = ["census", "population", "literacy", "worker", "household", "demographic"]
        if any(kw in q for kw in census_kw):
            census = self.kb.get("india_census_2011", {})
            if census:
                for key, val in list(census.items())[:8]:
                    parts.append(f"CENSUS — {key}: {val}")
            compare = self.kb.get("india_2001_vs_2024", {})
            if compare:
                for key, val in list(compare.items())[:5]:
                    parts.append(f"INDIA 2001 vs 2024 — {key}: {val}")

        # ── Fallback: keyword search in crop_damage if nothing matched ──
        if not crops and not countries and not states:
            for crop, damage in self.kb.get("crop_damage", {}).items():
                for dtype, info in damage.items():
                    if any(w in info.lower() for w in q.split() if len(w) > 3):
                        parts.append(f"CROP DAMAGE — {crop} — {dtype}: {info}")
                        if len(parts) > 10:
                            break

        # Groq/Llama 3.3 70B handles larger context — allow up to 6000 chars
        parts = parts[:25]
        context = "\n".join(parts)
        return context[:6000] if len(context) > 6000 else context
