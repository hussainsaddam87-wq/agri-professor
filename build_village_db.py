"""
Build complete India village database from Bhuvan (ISRO/NRSC) reverse geocoding API.
One-time run — saves all village data with lat/lon for offline lookup.

Bhuvan API: https://bhuvan-app1.nrsc.gov.in/api/api_proximity/curl_reverse_village.php
Returns Census 2001 village data: name, district HQ, tehsil HQ, population, households, etc.
"""
import requests
import json
import time
import os
import sys

BHUVAN_TOKEN = os.environ.get("BHUVAN_TOKEN", "1f9c0b17c69ffdd5c543587aab4711f8926d30ee")
BHUVAN_URL = "https://bhuvan-app1.nrsc.gov.in/api/api_proximity/curl_reverse_village.php"
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "village_db.json")
PROGRESS_FILE = os.path.join(os.path.dirname(__file__), "village_db_progress.json")

# India bounding box: lat 6.5-37.5, lon 68-97.5
# Grid spacing: 0.1 degree (~11km) — good enough to hit most villages
# Total points: ~310 x 295 = ~91,450 queries
LAT_MIN, LAT_MAX = 6.5, 37.5
LON_MIN, LON_MAX = 68.0, 97.5
STEP = 0.1

HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}


def load_progress():
    """Load previously saved progress to resume."""
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"villages": {}, "last_lat": LAT_MIN, "last_lon": LON_MIN, "total_queries": 0, "hits": 0}


def save_progress(data):
    """Save progress for resume capability."""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def query_bhuvan(lat, lon):
    """Query Bhuvan API for village at given coordinates."""
    try:
        r = requests.get(
            f"{BHUVAN_URL}?lat={lat:.5f}&lon={lon:.5f}&token={BHUVAN_TOKEN}",
            headers=HEADERS,
            timeout=10
        )
        if r.status_code == 200:
            text = r.text.strip()
            if text and text.lower() != "false" and text != "[]":
                data = r.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        return None
    except Exception as e:
        print(f"  Error at ({lat}, {lon}): {e}")
        return None


def build_database():
    """Scan India grid and collect all village data."""
    progress = load_progress()
    villages = progress["villages"]
    start_lat = progress["last_lat"]
    start_lon = progress["last_lon"]
    total_queries = progress["total_queries"]
    hits = progress["hits"]

    # Calculate total grid points
    lat_steps = int((LAT_MAX - LAT_MIN) / STEP) + 1
    lon_steps = int((LON_MAX - LON_MIN) / STEP) + 1
    total_points = lat_steps * lon_steps

    print(f"=== Bhuvan Village Database Builder ===")
    print(f"Grid: {lat_steps} x {lon_steps} = {total_points:,} points")
    print(f"Step: {STEP}° (~{STEP * 111:.1f} km)")
    print(f"Resuming from: ({start_lat}, {start_lon})")
    print(f"Villages found so far: {len(villages)}")
    print(f"Queries done: {total_queries:,}")
    print(f"=" * 40)

    lat = start_lat
    batch_count = 0

    while lat <= LAT_MAX:
        lon = start_lon if lat == start_lat else LON_MIN
        while lon <= LON_MAX:
            total_queries += 1
            result = query_bhuvan(lat, lon)

            if result:
                # Clean whitespace from values
                cleaned = {}
                for k, v in result.items():
                    cleaned[k] = v.strip() if isinstance(v, str) else v

                vid = cleaned.get("vid", "")
                name = cleaned.get("name1", "")
                key = f"{vid}_{name}" if vid else f"{lat:.2f}_{lon:.2f}_{name}"

                if key not in villages:
                    cleaned["query_lat"] = round(lat, 5)
                    cleaned["query_lon"] = round(lon, 5)
                    villages[key] = cleaned
                    hits += 1
                    print(f"  [{hits}] {name} — DHQ: {cleaned.get('dhq_name','?')}, THQ: {cleaned.get('thq_name','?')} | Pop: {cleaned.get('tot_p','?')} | ({lat:.2f}, {lon:.2f})")

            batch_count += 1

            # Save progress every 500 queries
            if batch_count % 500 == 0:
                progress["villages"] = villages
                progress["last_lat"] = lat
                progress["last_lon"] = lon
                progress["total_queries"] = total_queries
                progress["hits"] = hits
                save_progress(progress)
                pct = (total_queries / total_points) * 100
                print(f"\n--- Progress: {total_queries:,}/{total_points:,} ({pct:.1f}%) | Unique villages: {len(villages)} | Hits: {hits} ---\n")

            # Rate limit — be respectful to Bhuvan servers
            time.sleep(0.05)

            lon = round(lon + STEP, 5)
        lat = round(lat + STEP, 5)

    # Final save
    print(f"\n=== COMPLETE ===")
    print(f"Total queries: {total_queries:,}")
    print(f"Unique villages found: {len(villages)}")

    # Build final database with lookup-friendly structure
    final_db = {
        "meta": {
            "source": "Bhuvan NRSC/ISRO Census 2001",
            "total_villages": len(villages),
            "grid_step_deg": STEP,
            "coverage": "All India"
        },
        "villages": list(villages.values())
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_db, f, ensure_ascii=False, indent=1)
    print(f"Saved to: {OUTPUT_FILE}")

    # Clean up progress file
    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)


if __name__ == "__main__":
    build_database()
