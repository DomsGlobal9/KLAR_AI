
import random

def get_mock_hotels(city: str, check_in: str = "2026-06-15", adults: int = 2, children: int = 0, offset: int = 0):
    """
    Returns realistic, high-fidelity mock hotel data for testing UI and logic.
    """
    city_upper = city.upper()
    
    # Premium Goa Inventory
    goa_hotels = [
        {"name": "Taj Exotica Resort & Spa, Goa", "stars": "⭐⭐⭐⭐⭐", "base_price": 18500, "amenities": "Private Beach, Pool, Spa, Kids Club"},
        {"name": "Grand Hyatt Goa", "stars": "⭐⭐⭐⭐⭐", "base_price": 15200, "amenities": "Bay View, Luxury Spa, Multiple Dining, AC"},
        {"name": "W Goa (Vagator)", "stars": "⭐⭐⭐⭐⭐", "base_price": 22000, "amenities": "Ocean Front, Bar, Fitness Center, WiFi"},
        {"name": "The Leela Goa", "stars": "⭐⭐⭐⭐⭐", "base_price": 19800, "amenities": "Golf Course, Lagoon, Fine Dining, AC"},
        {"name": "Novotel Goa Resort & Spa", "stars": "⭐⭐⭐⭐", "base_price": 8500, "amenities": "Vitality Pool, Kids Play Area, Gym, Bar"},
        {"name": "Fairfield by Marriott Goa", "stars": "⭐⭐⭐⭐", "base_price": 6200, "amenities": "Free WiFi, Pool, Restaurant, Breakfast"},
        {"name": "ITC Grand Goa", "stars": "⭐⭐⭐⭐⭐", "base_price": 17400, "amenities": "Village Style Resort, Spa, Beach Access"},
        {"name": "Radisson Blu Resort Goa", "stars": "⭐⭐⭐⭐", "base_price": 9800, "amenities": "Portuguese Style, Large Pool, Near Beach"},
    ]
    
    # Standard fallback inventory
    generic_hotels = [
        {"name": f"Luxury Plaza {city_upper}", "stars": "⭐⭐⭐⭐⭐", "base_price": 12000, "amenities": "City View, Pool, Breakfast"},
        {"name": f"Comfort Inn {city_upper}", "stars": "⭐⭐⭐⭐", "base_price": 4500, "amenities": "WiFi, AC, Near Station"},
        {"name": f"The Royal Suites {city_upper}", "stars": "⭐⭐⭐⭐⭐", "base_price": 15000, "amenities": "Gym, Spa, Airport Transfer"},
    ]
    
    source_list = goa_hotels if "GOA" in city_upper or "GOI" in city_upper else generic_hotels
    
    # Apply Offset
    paginated_list = source_list[offset : offset + 3] # Show 3 hotels at a time
    
    formatted_hotels = []
    for i, h in enumerate(paginated_list):
        # Calculate dynamic price based on adults (full) and children (50%)
        pax_multiplier = adults + (children * 0.5)
        nightly_price = h["base_price"] * pax_multiplier
        
        # Add slight randomness
        nightly_price += random.randint(-500, 500)
        
        formatted_hotels.append({
            "id": f"MOCK-H-{i + offset + 100}",
            "name": h["name"],
            "stars": h["stars"],
            "location": city_upper,
            "room_type": "Luxury King Room" if h["base_price"] > 10000 else "Deluxe Room",
            "price": round(nightly_price, 2),
            "currency": "INR",
            "amenities": h["amenities"]
        })
        
    return formatted_hotels
