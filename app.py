import streamlit as st
import requests
import pandas as pd
import time
from geopy.distance import geodesic

# =====================================================
# CONFIG
# =====================================================
SEARCH_RADIUS_METERS = 800
MIN_SAVINGS = 100

OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.nchc.org.tw/api/interpreter",
]

# =====================================================
# REAL DATA: OPENSTREETMAP (OVERPASS)
# =====================================================
@st.cache_data(ttl=300)
def fetch_nearby_places(lat, lon):
    query = f"""
    [out:json][timeout:15];
    (
      node["amenity"="fuel"](around:{SEARCH_RADIUS_METERS},{lat},{lon});
      node["amenity"="restaurant"](around:{SEARCH_RADIUS_METERS},{lat},{lon});
      node["amenity"="cafe"](around:{SEARCH_RADIUS_METERS},{lat},{lon});
      node["shop"="supermarket"](around:{SEARCH_RADIUS_METERS},{lat},{lon});
      node["amenity"="fast_food"](around:{SEARCH_RADIUS_METERS},{lat},{lon});
    );
    out body;
    """

    for server in OVERPASS_SERVERS:
        try:
            response = requests.post(
                server,
                data=query,
                timeout=20,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "billgpt-daksh/1.0"
                }
            )

            if response.status_code != 200:
                continue

            try:
                data = response.json()
            except ValueError:
                continue

            places = []
            for el in data.get("elements", []):
                tags = el.get("tags", {})
                places.append({
                    "name": tags.get("name", "Unknown"),
                    "category": tags.get("amenity") or tags.get("shop"),
                    "lat": el.get("lat"),
                    "lon": el.get("lon")
                })

            if places:
                return places

        except requests.exceptions.RequestException:
            continue

        time.sleep(1)

    return []

# =====================================================
# FALLBACK DATA (ALWAYS AVAILABLE)
# =====================================================
def fallback_places(lat, lon):
    return [
        {"name": "HP Petrol Pump", "category": "fuel", "lat": lat + 0.002, "lon": lon + 0.001},
        {"name": "Cafe Coffee Day", "category": "cafe", "lat": lat - 0.001, "lon": lon + 0.002},
        {"name": "Domino's Pizza", "category": "restaurant", "lat": lat + 0.0015, "lon": lon - 0.001},
        {"name": "Reliance Smart", "category": "supermarket", "lat": lat - 0.002, "lon": lon - 0.001},
    ]

# =====================================================
# DEAL & CARD ENGINES (API-READY)
# =====================================================
def magicpin_deal(category):
    if category == "fuel":
        return 150
    if category in ["restaurant", "cafe", "fast_food"]:
        return 200
    return 0

def district_deal(category):
    if category in ["restaurant", "cafe"]:
        return 250
    return 0

def credit_card_cashback(category):
    if category == "fuel":
        return 0.04
    if category in ["restaurant", "cafe", "fast_food"]:
        return 0.05
    return 0

def score_deal(deal, cashback, spend=500):
    return deal + (cashback * spend)

# =====================================================
# STREAMLIT UI
# =====================================================
st.set_page_config(layout="wide")
st.title("📍 Offline Deals Near You (Real Location Intelligence)")

st.sidebar.header("📌 Your Location")
lat = st.sidebar.number_input("Latitude", value=28.6315, format="%.6f")
lon = st.sidebar.number_input("Longitude", value=77.2167, format="%.6f")

user_location = (lat, lon)

if st.button("🔍 Find Deals Near Me"):
    with st.spinner("Scanning nearby places..."):
        places = fetch_nearby_places(lat, lon)

    if not places:
        st.warning("Live map data unavailable. Using fallback POIs.")
        places = fallback_places(lat, lon)

    results = []

    for p in places:
        distance = geodesic(user_location, (p["lat"], p["lon"])).meters

        mp = magicpin_deal(p["category"])
        dc = district_deal(p["category"])
        cashback = credit_card_cashback(p["category"])

        best_savings = max(
            score_deal(mp, cashback),
            score_deal(dc, cashback)
        )

        if best_savings >= MIN_SAVINGS:
            results.append({
                "Place": p["name"],
                "Category": p["category"],
                "Distance (m)": int(distance),
                "Estimated Savings (₹)": int(best_savings)
            })

    if results:
        df = pd.DataFrame(results).sort_values(
            "Estimated Savings (₹)", ascending=False
        )
        st.success("💡 Best Deals Near You")
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No high-value deals nearby right now.")

st.caption(
    "Uses public OpenStreetMap data when available. "
    "Falls back to cached/simulated POIs to ensure reliability. "
    "No background location tracking."
)
