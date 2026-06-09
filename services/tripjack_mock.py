
# services/tripjack_mock.py
import random
from datetime import datetime, timedelta

def get_mock_flights(origin: str, destination: str, date: str = None, adults: int = 1, children: int = 0):
    """
    Returns a list of realistic mock flight options for core Indian routes.
    Includes PAX-aware pricing logic.
    """
    airlines = [
        {"name": "Indigo", "code": "6E", "color": "#001b94"},
        {"name": "Air India", "code": "AI", "color": "#ed1c24"},
        {"name": "Vistara", "code": "UK", "color": "#5d2d5d"},
        {"name": "Akasa Air", "code": "QP", "color": "#ff6d00"}
    ]

    # Generate 4-6 diverse options
    options = []
    base_price = 4500 if "MUMBAI" in destination.upper() or "DELHI" in destination.upper() else 6500
    
    for i in range(random.randint(4, 6)):
        airline = random.choice(airlines)
        departure_hour = random.randint(5, 22)
        duration_mins = random.randint(110, 160)
        
        # Calculate times
        dep_time = f"{departure_hour:02d}:{random.choice([0, 15, 30, 45]):02d}"
        arr_hour = (departure_hour + (duration_mins // 60)) % 24
        arr_min = (random.randint(0, 59))
        arr_time = f"{arr_hour:02d}:{arr_min:02d}"
        
        # Calculate price per person
        p_adult = base_price + random.randint(-1000, 3500)
        p_child = int(p_adult * 0.75)  # 25% discount for kids
        
        # Total trip price
        total_price = (p_adult * adults) + (p_child * children)
        
        options.append({
            "id": f"FL-{airline['code']}-{random.randint(1000, 9999)}",
            "airline": airline['name'],
            "code": airline['code'],
            "color": airline['color'],
            "origin": origin.upper(),
            "destination": destination.upper(),
            "departure": dep_time,
            "arrival": arr_time,
            "duration": f"{duration_mins // 60}h {duration_mins % 60}m",
            "price_per_adult": p_adult,
            "price_per_child": p_child,
            "total_price": total_price,
            "pax_summary": f"{adults} Adult(s), {children} Child(ren)",
            "currency": "INR",
            "stops": "Non-stop" if random.random() > 0.3 else "1 Stop",
            "cabin": "Economy"
        })

    # Sort by total price
    return sorted(options, key=lambda x: x['total_price'])
