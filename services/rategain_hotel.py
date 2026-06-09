import os
import requests
import json
import uuid
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

RATEGAIN_BASE_URL = os.getenv("RATEGAIN_BASE_URL", "https://sandbox-smartdistribution.rategain.com")
RATEGAIN_API_KEY = os.getenv("RATEGAIN_API_KEY", "")
RATEGAIN_SECRET_KEY = os.getenv("RATEGAIN_SECRET_KEY", "")

# We load the destinations from the JSON file
DESTINATIONS = []
DEST_JSON_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "rategain_destinations.json")
if os.path.exists(DEST_JSON_PATH):
    with open(DEST_JSON_PATH, 'r', encoding='utf-8') as f:
        DESTINATIONS = json.load(f)

# Hardcoded quick-map for major cities
CITY_DEST_CODE_MAP = {
    "DELHI": "MU4SM1",
    "MUMBAI": "4JINLM",
    "GOA": "OP9PBS",
    "BANGALORE": "RI77YH",
    "BENGALURU": "RI77YH",
    "CHENNAI": "TE82DM",
    "KOLKATA": "CCU",
    "HYDERABAD": "HYD",
    "JAIPUR": "JAI",
    "PUNE": "PNQ",
    "NEW YORK": "NYC",
    "LONDON": "LON",
    "DUBAI": "DXB",
    "SINGAPORE": "SIN",
    "MALDIVES": "MLE",
    "MALE": "MLE",
}

CITY_ALIASES = {
    "BLR": "BENGALURU",
    "DEL": "DELHI",
    "NDLS": "DELHI",
    "HYD": "HYDERABAD",
    "BOM": "MUMBAI",
    "CCU": "KOLKATA",
    "MAA": "CHENNAI",
    "GOI": "GOA",
    "PNQ": "PUNE",
    "JAI": "JAIPUR"
}

def resolve_destination_code(city_name: str) -> str:
    """Finds the best RateGain destinationCode for a given city."""
    city_key = city_name.strip().upper()
    city_key = CITY_ALIASES.get(city_key, city_key)
    
    # 1. Check hardcoded map
    if city_key in CITY_DEST_CODE_MAP:
        return CITY_DEST_CODE_MAP[city_key]
        
    # 2. Substring check: "MALDIVES LUXURY" -> "MALDIVES" exists in Map
    for known_city in CITY_DEST_CODE_MAP:
        if known_city in city_key or city_key in known_city:
            return CITY_DEST_CODE_MAP[known_city]

    # 3. Search in downloaded destinations list
    for d in DESTINATIONS:
        dest_name = d.get("destName", "").upper()
        if city_key in dest_name:
            return d.get("destCode")
            
    # Default fallback
    print(f"!!! RATEGAIN WARNING !!! Could not find destination code for {city_name}. Falling back to DELHI (DEL).")
    return "DEL"

def get_real_hotels(city: str, checkin_date: str, adults: int = 2, children: int = 0, offset: int = 0):
    """
    Fetches real-time hotel data from RateGain SMART Distribution GetBestProperty API.
    Acts as a drop-in replacement for the TripJack hotel function.
    """
    if not RATEGAIN_API_KEY:
        print("[RateGain] Missing API Keys.")
        return []

    dest_code = resolve_destination_code(city)
    print(f"!!! LIVE RATEGAIN HOTEL CALL !!! Searching in {city.upper()} (Code: {dest_code}) for {checkin_date}...", flush=True)

    try:
        dt = datetime.strptime(checkin_date, "%Y-%m-%d")
        checkout_date = (dt + timedelta(days=1)).strftime("%Y-%m-%d")
    except Exception:
        checkin_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
        checkout_date = (datetime.now() + timedelta(days=31)).strftime("%Y-%m-%d")

    url = f"{RATEGAIN_BASE_URL}/api/SmartDistribution/bestproperties"
    headers = {
        "Content-Type": "application/json",
        "apikey": RATEGAIN_API_KEY.strip(),
        "apisecret": RATEGAIN_SECRET_KEY.strip(),
        "Accept": "application/json"
    }

    payload = {
        "destinationCode": dest_code,
        "checkin": checkin_date,
        "checkout": checkout_date,
        "CountryCode": "IN",
        "Currency": "INR",
        "Rooms": [
            {
                "NumberOfRoom": 1,
                "Adults": adults,
                "Children": children
            }
        ],
        "pageNo": int(offset / 10) + 1, # RateGain pages are 1-indexed, size 10
        "Echotoken": str(uuid.uuid4())
    }
    
    if children > 0:
        paxes = []
        for _ in range(children):
            paxes.append({"type": "Child", "age": 8})
        payload["Rooms"][0]["paxes"] = paxes

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            if not data.get("status"):
                print(f"[RateGain] API returned error: {data.get('description')}")
                return []
                
            raw_hotels = data.get("body", [])
            processed = []
            
            # RateGain pagination is likely 10 items per page, we will slice based on offset % 10
            local_offset = offset % 10
            sliced_hotels = raw_hotels[local_offset:local_offset+3]
            
            for h in sliced_hotels:
                # Extract amenities
                amenities_list = h.get("hotelAmenities", [])
                amenities_str = ", ".join(amenities_list[:3]) if amenities_list else "Standard Amenities"
                
                processed.append({
                    "id": h.get("propertyId"),
                    "name": h.get("propertyName", "Luxury Hotel"),
                    "stars": h.get("categoryName", "4 Star"),
                    "location": h.get("address", h.get("city", city.title())),
                    "price": round(float(h.get("price", 0)), 2),
                    "currency": h.get("currency", "INR"),
                    "amenities": amenities_str,
                    "refundable": True # GetBestProperty does not specify, default true
                })
            print(f"!!! LIVE RATEGAIN DATA RECEIVED !!! API Returned {len(raw_hotels)} total hotels for {city.upper()}. Injecting {len(processed)} into AI.", flush=True)
            return processed
        else:
            print("\n" + "="*50)
            print("!!! RATEGAIN API ERROR DETECTED !!!")
            print("="*50)
            print(f"URL HIT: {url}")
            print(f"HTTP STATUS CODE: {response.status_code}")
            print("-" * 50)
            print(">>> EXACT PAYLOAD SENT:")
            print(json.dumps(payload, indent=2))
            print("-" * 50)
            print(">>> EXACT HEADERS SENT (Secrets hidden):")
            safe_headers = headers.copy()
            safe_headers['apikey'] = safe_headers['apikey'][:4] + "****"
            safe_headers['apisecret'] = safe_headers['apisecret'][:4] + "****"
            print(json.dumps(safe_headers, indent=2))
            print("-" * 50)
            print("<<< EXACT RESPONSE RECEIVED FROM RATEGAIN:")
            print(response.text if response.text else "(Empty Response Body from RateGain Server)")
            print("="*50 + "\n")
            return []
    except Exception as e:
        print(f"[RateGain] Exception: {e}")
        return []
