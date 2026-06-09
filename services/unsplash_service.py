# services/unsplash_service.py — Fetch destination hero images from Unsplash
import requests
import os
from dotenv import load_dotenv

load_dotenv()

UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "")

# Curated fallback images for popular destinations (free, no API key needed)
FALLBACK_IMAGES = {
    "DUBAI": "https://images.unsplash.com/photo-1512453979798-5ea266f8880c?auto=format&fit=crop&q=80&w=1600",
    "BANGKOK": "https://images.unsplash.com/photo-1508009603885-50cf7c579365?auto=format&fit=crop&q=80&w=1600",
    "BALI": "https://images.unsplash.com/photo-1537996194471-e657df975ab4?auto=format&fit=crop&q=80&w=1600",
    "PARIS": "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?auto=format&fit=crop&q=80&w=1600",
    "SINGAPORE": "https://images.unsplash.com/photo-1525625293386-3f8f99389edd?auto=format&fit=crop&q=80&w=1600",
    "MALDIVES": "https://images.unsplash.com/photo-1514282401047-d79a71a590e8?auto=format&fit=crop&q=80&w=1600",
    "GOA": "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&q=80&w=1600",
    "LONDON": "https://images.unsplash.com/photo-1513635269975-59663e0ac1ad?auto=format&fit=crop&q=80&w=1600",
    "NEW YORK": "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?auto=format&fit=crop&q=80&w=1600",
    "TOKYO": "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?auto=format&fit=crop&q=80&w=1600",
    "ROME": "https://images.unsplash.com/photo-1552832230-c0197dd311b5?auto=format&fit=crop&q=80&w=1600",
    "ISTANBUL": "https://images.unsplash.com/photo-1524231757912-21f4fe3a7200?auto=format&fit=crop&q=80&w=1600",
    "SYDNEY": "https://images.unsplash.com/photo-1506973035872-a4ec16b8e8d9?auto=format&fit=crop&q=80&w=1600",
    "JAIPUR": "https://images.unsplash.com/photo-1477587458883-47145ed94245?auto=format&fit=crop&q=80&w=1600",
    "MUMBAI": "https://images.unsplash.com/photo-1529253355930-ddbe423a2ac7?auto=format&fit=crop&q=80&w=1600",
    "DELHI": "https://images.unsplash.com/photo-1587474260584-136574528ed5?auto=format&fit=crop&q=80&w=1600",
    "KERALA": "https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&q=80&w=1600",
    "MANALI": "https://images.unsplash.com/photo-1626621338506-4e0d1fadf24d?auto=format&fit=crop&q=80&w=1600",
    "UDAIPUR": "https://images.unsplash.com/photo-1585135497273-1a86d9d90e2e?auto=format&fit=crop&q=80&w=1600",
    "SHIMLA": "https://images.unsplash.com/photo-1597074866923-dc0589150458?auto=format&fit=crop&q=80&w=1600",
}

DEFAULT_IMAGE = "https://images.unsplash.com/photo-1488085061387-422e29b40080?auto=format&fit=crop&q=80&w=1600"


def get_destination_image(destination: str) -> str:
    """
    Gets a hero image for the given destination.
    Priority: 1) Unsplash API  2) Curated fallback map  3) Default travel image
    """
    dest_upper = destination.strip().upper()

    # 1. Try Unsplash API if key is available
    if UNSPLASH_ACCESS_KEY:
        try:
            url = "https://api.unsplash.com/search/photos"
            params = {
                "query": f"{destination} city landscape travel",
                "per_page": 1,
                "orientation": "landscape",
                "content_filter": "high",
            }
            headers = {"Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}"}
            resp = requests.get(url, params=params, headers=headers, timeout=8)
            if resp.status_code == 200:
                results = resp.json().get("results", [])
                if results:
                    img_url = results[0]["urls"]["regular"]
                    print(f"[Unsplash] Found image for {destination}: {img_url[:60]}...")
                    return img_url
        except Exception as e:
            print(f"[Unsplash] API failed for {destination}: {e}")

    # 2. Try curated fallback map
    if dest_upper in FALLBACK_IMAGES:
        print(f"[Unsplash] Using curated fallback for {destination}")
        return FALLBACK_IMAGES[dest_upper]

    # 3. Partial match in fallback map
    for key, url in FALLBACK_IMAGES.items():
        if key in dest_upper or dest_upper in key:
            print(f"[Unsplash] Partial match: {destination} -> {key}")
            return url

    # 4. Default travel image
    print(f"[Unsplash] No match for {destination}, using default travel image")
    return DEFAULT_IMAGE
