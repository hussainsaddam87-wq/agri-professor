"""
Farm Calculator — Real-world Indian farming economics.
All costs verified against actual farmer expenditure data.
Base unit: per HECTARE. Convert to user's polygon area.

Key reference: Total input cost rice+wheat = 56-60K per hectare per crop.
Water measured in pump running hours (3 HP diesel pump standard).
"""
import re

# ============================================================
# UNIT CONVERSIONS
# ============================================================
LAND_TO_HECTARE = {
    "bigha": 0.25, "acre": 0.4047, "hectare": 1.0,
    "kanal": 0.0505, "gunta": 0.01012,
}
SQM_TO_HECTARE = 0.0001

# ============================================================
# PUMP DATA — real irrigation equipment
# ============================================================
PUMP_DATA = {
    "3hp_diesel": {
        "name": "3 HP Diesel Pump",
        "flow_liters_per_hour": 36000,
        "diesel_per_hour_liters": 1.2,
        "diesel_cost_per_liter": 95,
        "cost_per_hour": 114,  # 1.2 * 95
    },
    "5hp_diesel": {
        "name": "5 HP Diesel Pump",
        "flow_liters_per_hour": 54000,
        "diesel_per_hour_liters": 1.8,
        "diesel_cost_per_liter": 95,
        "cost_per_hour": 171,
    },
    "5hp_electric": {
        "name": "5 HP Electric Submersible",
        "flow_liters_per_hour": 54000,
        "units_per_hour": 3.7,
        "cost_per_unit": 7,  # subsidized agri rate
        "cost_per_hour": 26,
    },
    "7.5hp_electric": {
        "name": "7.5 HP Electric Submersible",
        "flow_liters_per_hour": 72000,
        "units_per_hour": 5.6,
        "cost_per_unit": 7,
        "cost_per_hour": 39,
    },
}

# ============================================================
# CROP DATA — per HECTARE, verified against real costs
# Total input cost target: 28-30K per hectare per crop (rice or wheat)
# ============================================================
CROP_DATA = {
    "rice": {
        "season": "Kharif (Jun nursery, Jul transplant, Oct-Nov harvest)",
        "duration_days": "120-150",
        "spacing": "20x15 cm, 2-3 seedlings per hill",
        # Real farmer costs per BIGHA (Eastern UP, 2026)
        # 1 hectare = 7.5 bigha
        "cost_per_bigha": {
            "nursery": 800,
            "ploughing_2pass": 1400,
            "puddling_2pass": 1400,
            "levelling": 700,
            "transplanting_labour": 1500,
            "urea_1bag": 1000,
            "dap_mop_zinc": 500,
            "diesel_6fills": 2400,
            "diesel_dryspell": 1500,
            "diesel_wasted_rain": 1500,
            "chemicals_spray": 700,
            "weeding": 500,
            "combine_harvest": 700,
        },
        "total_per_bigha_good_monsoon": 8500,
        "total_per_bigha_bad_monsoon": 10000,
        "yield_quintal_per_bigha": 5.5,  # farmer-verified Eastern UP (irrigated)
        "msp_per_quintal": 2369,
        "revenue_per_bigha": 13330,  # 5.5 * 2369 + 300 parali

        "seed_kg_ha": 25,
        "seed_cost_per_kg": 60,
        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 800,
        "urea_kg_ha": 130,
        "dap_kg_ha": 65,
        "mop_kg_ha": 40,
        "znso4_kg_ha": 25,
        "fertilizer_method": "Basal: full DAP + full MOP + 1/3 Urea at transplanting. Top dress: 1/3 Urea at 21 days (tillering), 1/3 Urea at 45 days (panicle). ZnSO4 25 kg/ha at transplanting.",
        "water_mm_season": 1200,
        "irrigations": 15,
        "pump_hours_ha_season": 31.5,
        "pesticide_cost_ha": 3000,
        "labour_cost_ha": 12000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 5000,
        "yield_quintal_ha": 41,  # 5.5 qtl/bigha × 7.5 = 41.25 qtl/ha
        "msp_per_quintal": 2369,
    },
    "wheat": {
        "season": "Rabi (Nov sow, Mar-Apr harvest)",
        "duration_days": "120-150",
        "spacing": "20-22.5 cm rows, 5 cm depth",
        # Real farmer costs per BIGHA (Eastern UP, 2026)
        "cost_per_bigha": {
            "ploughing_1pass": 700,
            "cultivator_2pass": 1400,
            "levelling": 700,
            "seed_15kg": 800,
            "sowing_drill": 700,
            "dap_ammonium_nitrate": 1000,
            "urea_mop_zinc": 400,
            "diesel_3irrigations": 1200,
            "weedicide_chemicals": 200,
            "spray_labour": 200,
            "combine_harvest": 700,
        },
        "total_per_bigha": 6000,
        "farmer_says_per_bigha": 6000,
        "yield_quintal_per_bigha": 5.5,  # farmer-verified Eastern UP (irrigated)
        "msp_per_quintal": 2585,
        "revenue_per_bigha": 14718,  # 5.5 * 2585 + 500 bhusa

        "seed_kg_ha": 100,
        "seed_cost_per_kg": 28,
        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 800,
        "urea_kg_ha": 130,
        "dap_kg_ha": 65,
        "mop_kg_ha": 33,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP/Ammonium Nitrate + full MOP + half Urea at sowing. Top dress: remaining Urea at crown root (21 days) and tillering (45 days). Note: Many UP farmers use Ammonium Nitrate instead of DAP.",
        "water_mm_season": 450,
        "irrigations": 3,
        "pump_hours_ha_season": 12,
        "pesticide_cost_ha": 1500,
        "labour_cost_ha": 8000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 0,
        "yield_quintal_ha": 41,  # 5.5 qtl/bigha × 7.5 = 41.25 qtl/ha
        "msp_per_quintal": 2585,
    },
    "potato": {
        "season": "Rabi (Oct plant, Jan-Feb harvest)",
        "duration_days": "75-120",
        "spacing": "60x20 cm on ridges, 10-15 cm depth",

        "seed_kg_ha": 2500,
        "seed_cost_per_kg": 20,

        "fym_tonnes_ha": 20,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 160,
        "dap_kg_ha": 65,
        "mop_kg_ha": 83,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP + full MOP + 1/3 Urea. Top dress 1/3 Urea at 25 days, 1/3 at 45 days with earthing up.",

        "water_mm_season": 500,
        "irrigations": 8,
        "pump_hours_ha_season": 14,

        "pesticide_cost_ha": 5000,
        "labour_cost_ha": 15000,
        "ploughing_cost_ha": 5000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 250,
        "msp_per_quintal": 0,
    },
    "sugarcane": {
        "season": "Plant Oct or Feb, harvest 10-14 months",
        "duration_days": "300-420",
        "spacing": "75-90 cm rows, 3-bud setts",

        "seed_kg_ha": 7000,
        "seed_cost_per_kg": 3,

        "fym_tonnes_ha": 20,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 325,
        "dap_kg_ha": 130,
        "mop_kg_ha": 83,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP + full MOP. Urea in 3 splits: at 30, 60, 90 days with earthing up each time.",

        "water_mm_season": 2000,
        "irrigations": 18,
        "pump_hours_ha_season": 55,

        "pesticide_cost_ha": 4000,
        "labour_cost_ha": 25000,
        "ploughing_cost_ha": 6000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 700,
        "msp_per_quintal": 340,
    },
    "maize": {
        "season": "Kharif (Jun sow, Sep-Oct harvest)",
        "duration_days": "90-120",
        "spacing": "60x20 cm, 5 cm depth",

        "seed_kg_ha": 20,
        "seed_cost_per_kg": 350,

        "fym_tonnes_ha": 8,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 130,
        "dap_kg_ha": 65,
        "mop_kg_ha": 33,
        "znso4_kg_ha": 25,
        "fertilizer_method": "Basal: full DAP + full MOP + 1/3 Urea + ZnSO4. Top dress 1/3 Urea at knee-high (25 days), 1/3 at pre-tasseling (45 days) with earthing up.",

        "water_mm_season": 600,
        "irrigations": 6,
        "pump_hours_ha_season": 16,

        "pesticide_cost_ha": 2500,
        "labour_cost_ha": 10000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 55,
        "msp_per_quintal": 2225,
    },
    "mustard": {
        "season": "Rabi (Oct sow, Feb-Mar harvest)",
        "duration_days": "110-140",
        "spacing": "30-45 cm rows, 2-3 cm depth",

        "seed_kg_ha": 5,
        "seed_cost_per_kg": 120,

        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 87,
        "dap_kg_ha": 43,
        "mop_kg_ha": 33,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP + full MOP + half Urea. Top dress remaining Urea at first irrigation (30 days). Apply Sulphur 20 kg/ha.",

        "water_mm_season": 300,
        "irrigations": 3,
        "pump_hours_ha_season": 8,

        "pesticide_cost_ha": 1500,
        "labour_cost_ha": 6000,
        "ploughing_cost_ha": 3500,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 15,
        "msp_per_quintal": 5950,
    },
    "chickpea": {
        "season": "Rabi (Oct sow, Feb-Mar harvest)",
        "duration_days": "90-120",
        "spacing": "30x10 cm, 5-8 cm depth",

        "seed_kg_ha": 80,
        "seed_cost_per_kg": 80,

        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 22,
        "dap_kg_ha": 43,
        "mop_kg_ha": 17,
        "znso4_kg_ha": 0,
        "fertilizer_method": "All at sowing. Chickpea fixes own nitrogen — low Urea needed. Rhizobium seed treatment important.",

        "water_mm_season": 250,
        "irrigations": 2,
        "pump_hours_ha_season": 6,

        "pesticide_cost_ha": 3000,
        "labour_cost_ha": 6000,
        "ploughing_cost_ha": 3500,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 18,
        "msp_per_quintal": 5650,
    },
    "soybean": {
        "season": "Kharif (Jun sow, Oct harvest)",
        "duration_days": "90-120",
        "spacing": "45x5 cm, 3-4 cm depth",

        "seed_kg_ha": 70,
        "seed_cost_per_kg": 90,

        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 22,
        "dap_kg_ha": 65,
        "mop_kg_ha": 33,
        "znso4_kg_ha": 0,
        "fertilizer_method": "All at sowing. Soybean fixes nitrogen. Rhizobium + PSB seed treatment.",

        "water_mm_season": 450,
        "irrigations": 2,
        "pump_hours_ha_season": 4,

        "pesticide_cost_ha": 2500,
        "labour_cost_ha": 8000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 20,
        "msp_per_quintal": 4892,
    },
    "cotton": {
        "season": "Kharif (May-Jun sow, Oct-Dec harvest)",
        "duration_days": "150-180",
        "spacing": "90x60 cm, 3-5 cm depth (Bt hybrid)",

        "seed_kg_ha": 2.5,
        "seed_cost_per_kg": 800,

        "fym_tonnes_ha": 8,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 130,
        "dap_kg_ha": 65,
        "mop_kg_ha": 50,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP + full MOP. Urea in 3 splits at 30, 60, 90 days.",

        "water_mm_season": 800,
        "irrigations": 7,
        "pump_hours_ha_season": 22,

        "pesticide_cost_ha": 6000,
        "labour_cost_ha": 15000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 20,
        "msp_per_quintal": 7521,
    },
    "groundnut": {
        "season": "Kharif (Jun sow, Oct harvest)",
        "duration_days": "100-130",
        "spacing": "30x10 cm, 5 cm depth",

        "seed_kg_ha": 100,
        "seed_cost_per_kg": 80,

        "fym_tonnes_ha": 5,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 22,
        "dap_kg_ha": 43,
        "mop_kg_ha": 33,
        "znso4_kg_ha": 0,
        "fertilizer_method": "All at sowing. Apply Gypsum 500 kg/ha at flowering (35-40 days) for calcium — critical for pod filling.",

        "water_mm_season": 500,
        "irrigations": 4,
        "pump_hours_ha_season": 10,

        "pesticide_cost_ha": 2000,
        "labour_cost_ha": 10000,
        "ploughing_cost_ha": 4000,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 22,
        "msp_per_quintal": 6377,
    },
    "okra": {
        "season": "Zaid (Feb-Mar sow) or Kharif (Jun sow)",
        "duration_days": "45-65 to first harvest",
        "spacing": "45x30 cm, 2-3 cm depth",

        "seed_kg_ha": 10,
        "seed_cost_per_kg": 800,

        "fym_tonnes_ha": 10,
        "fym_cost_per_tonne": 500,

        "urea_kg_ha": 110,
        "dap_kg_ha": 65,
        "mop_kg_ha": 42,
        "znso4_kg_ha": 0,
        "fertilizer_method": "Basal: full DAP + full MOP + 1/3 Urea. Top dress Urea at 30 and 60 days.",

        "water_mm_season": 400,
        "irrigations": 8,
        "pump_hours_ha_season": 11,

        "pesticide_cost_ha": 3000,
        "labour_cost_ha": 12000,
        "ploughing_cost_ha": 3500,
        "transplanting_cost_ha": 0,

        "yield_quintal_ha": 100,
        "msp_per_quintal": 0,
    },
}

# Fertilizer prices (2025-26 India)
FERT_PRICES = {
    "urea_per_kg": 5.35,      # Rs.267 per 50kg bag
    "dap_per_kg": 27.0,       # Rs.1350 per 50kg bag
    "mop_per_kg": 17.4,       # Rs.870 per 50kg bag
    "znso4_per_kg": 45.0,
}

# Crop name aliases
CROP_ALIASES = {
    "gehu":"wheat","gehun":"wheat","gandum":"wheat",
    "dhan":"rice","chawal":"rice","paddy":"rice",
    "aloo":"potato","aaloo":"potato",
    "ganna":"sugarcane","ikshu":"sugarcane",
    "makka":"maize","corn":"maize","bhutta":"maize",
    "sarson":"mustard","rai":"mustard","rapeseed":"mustard",
    "chana":"chickpea","gram":"chickpea",
    "kapas":"cotton","kapaa":"cotton",
    "moongfali":"groundnut","mungfali":"groundnut","peanut":"groundnut",
    "bhindi":"okra","bhendi":"okra",
    "soya":"soybean","soyabean":"soybean",
}


def extract_land_and_crop(text):
    t = text.lower()
    land_ha = None
    land_display = ""
    for pattern, unit in [(r'(\d+\.?\d*)\s*bigha','bigha'),(r'(\d+\.?\d*)\s*acre','acre'),(r'(\d+\.?\d*)\s*hectare','hectare')]:
        m = re.search(pattern, t)
        if m:
            val = float(m.group(1))
            land_ha = val * LAND_TO_HECTARE.get(unit, 0.25)
            land_display = f"{val} {unit}"
            break
    crop = None
    for alias, canonical in CROP_ALIASES.items():
        if alias in t:
            crop = canonical; break
    if not crop:
        for c in CROP_DATA:
            if c in t:
                crop = c; break
    return land_ha, land_display, crop


def compute_farming_data(text):
    """Compute from text query."""
    land_ha, land_display, crop = extract_land_and_crop(text)
    if not crop:
        return ""
    if not land_ha:
        land_ha = 1.0
        land_display = "1 hectare"
    return compute_for_area(crop, land_ha * 10000, land_display)


def compute_for_area(crop, area_sqm, land_display=""):
    """Core calculation from polygon area in sq meters. Uses real farmer-stated per-bigha costs."""
    if crop not in CROP_DATA:
        return ""

    cd = CROP_DATA[crop]
    ha = area_sqm * SQM_TO_HECTARE
    bigha = ha * 7.5  # UP bigha
    acres = ha * 2.471
    if not land_display:
        land_display = f"{round(area_sqm):,} sq.m"

    L = []
    L.append(f"Farm: {land_display} = {ha:.2f} hectare = {bigha:.1f} bigha = {acres:.2f} acres")
    L.append(f"Crop: {crop.upper()} | {cd['season']}")
    L.append(f"Duration: {cd['duration_days']} days")
    L.append("")

    # If we have per-bigha real farmer data, use that (most accurate)
    cpb = cd.get("cost_per_bigha")
    if cpb:
        L.append("Cost Breakdown (per bigha, farmer-verified):")
        total_per_bigha = 0
        for item, cost in cpb.items():
            name = item.replace("_", " ").title()
            L.append(f"  {name}: Rs.{cost:,}")
            total_per_bigha += cost

        total_farm = round(total_per_bigha * bigha)
        total_per_bigha_stated = cd.get("total_per_bigha", cd.get("total_per_bigha_good_monsoon", total_per_bigha))

        L.append(f"\nYour farm ({bigha:.1f} bigha):")
        L.append(f"  Total cost: Rs.{round(total_per_bigha_stated * bigha):,}")
        if "total_per_bigha_bad_monsoon" in cd:
            L.append(f"  (Bad monsoon: Rs.{round(cd['total_per_bigha_bad_monsoon'] * bigha):,})")

        # Yield & Revenue
        yq_bigha = cd.get("yield_quintal_per_bigha", 0)
        msp = cd.get("msp_per_quintal", 0)
        if yq_bigha and msp:
            total_yield = round(yq_bigha * bigha, 1)
            revenue_bigha = cd.get("revenue_per_bigha", yq_bigha * msp)
            total_revenue = round(revenue_bigha * bigha)
            total_cost = round(total_per_bigha_stated * bigha)
            profit = total_revenue - total_cost

            L.append(f"\nExpected Return:")
            L.append(f"  Yield: {total_yield} quintal ({round(total_yield * 100)} kg)")
            L.append(f"  MSP: Rs.{msp}/quintal")
            L.append(f"  Revenue: Rs.{total_revenue:,}")
            L.append(f"  Profit: Rs.{profit:,}")
            if profit < 0:
                L.append(f"  WARNING: Rice in kharif often runs at loss due to diesel costs!")

        # Irrigation detail
        pump_hrs = round(cd.get("pump_hours_ha_season", 0) * ha, 1)
        if pump_hrs:
            pump = PUMP_DATA['3hp_diesel']
            diesel = round(pump_hrs * pump['diesel_per_hour_liters'], 1)
            diesel_cost = round(diesel * pump['diesel_cost_per_liter'])
            L.append(f"\nIrrigation ({pump['name']}):")
            L.append(f"  Pump hours: {pump_hrs} hrs total season")
            L.append(f"  Diesel: {diesel} liters = Rs.{diesel_cost:,}")
            L.append(f"  Irrigations: {cd.get('irrigations', '?')} times")

        # Fertilizer detail
        L.append(f"\nFertilizer:")
        L.append(f"  {cd.get('fertilizer_method', '')}")

        return "\n".join(L)

    # Fallback: per-hectare calculation for crops without bigha data
    L.append("Cost per hectare (estimated):")
    seed = round(cd['seed_kg_ha'] * ha, 1)
    seed_cost = round(seed * cd['seed_cost_per_kg'])
    L.append(f"  Seed: {seed} kg — Rs.{seed_cost:,}")

    fym = round(cd.get('fym_tonnes_ha', 0) * ha, 1)
    fym_cost = round(fym * cd.get('fym_cost_per_tonne', 800))
    if fym: L.append(f"  FYM: {fym} tonnes — Rs.{fym_cost:,}")

    urea = round(cd.get('urea_kg_ha', 0) * ha, 1)
    dap = round(cd.get('dap_kg_ha', 0) * ha, 1)
    mop = round(cd.get('mop_kg_ha', 0) * ha, 1)
    urea_cost = round(urea * FERT_PRICES['urea_per_kg'])
    dap_cost = round(dap * FERT_PRICES['dap_per_kg'])
    mop_cost = round(mop * FERT_PRICES['mop_per_kg'])
    fert_total = urea_cost + dap_cost + mop_cost
    L.append(f"  Urea: {urea} kg ({round(urea/50,1)} bags) — Rs.{urea_cost:,}")
    L.append(f"  DAP: {dap} kg ({round(dap/50,1)} bags) — Rs.{dap_cost:,}")
    L.append(f"  MOP: {mop} kg ({round(mop/50,1)} bags) — Rs.{mop_cost:,}")
    L.append(f"  Method: {cd.get('fertilizer_method', '')}")

    pump_hrs = round(cd.get('pump_hours_ha_season', 0) * ha, 1)
    pump = PUMP_DATA['3hp_diesel']
    diesel = round(pump_hrs * pump['diesel_per_hour_liters'], 1)
    diesel_cost = round(diesel * pump['diesel_cost_per_liter'])
    L.append(f"  Irrigation: {pump_hrs} pump hrs, {diesel} L diesel = Rs.{diesel_cost:,}")

    pest = round(cd.get('pesticide_cost_ha', 0) * ha)
    labour = round(cd.get('labour_cost_ha', 0) * ha)
    plough = round(cd.get('ploughing_cost_ha', 0) * ha)
    total = seed_cost + fym_cost + fert_total + diesel_cost + pest + labour + plough
    L.append(f"  Total: Rs.{total:,}")

    yq = round(cd.get('yield_quintal_ha', 0) * ha, 1)
    msp_val = cd.get('msp_per_quintal', 0)
    if yq and msp_val:
        income = round(yq * msp_val)
        L.append(f"  Yield: {yq} qtl, Income: Rs.{income:,}, Profit: Rs.{income - total:,}")

    return "\n".join(L)
