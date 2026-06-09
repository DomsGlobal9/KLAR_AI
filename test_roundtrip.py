import requests
import json

itinerary_id = "10628097-af25-4289-a676-189f96244b51"
url = f"http://127.0.0.1:8000/api/v1/agent/proposal/{itinerary_id}/live-options?cabin_class=ECONOMY&trip_type=roundtrip"

print(f"Fetching: {url}")
try:
    r = requests.get(url, timeout=30)
    data = r.json()
    print("Success!")
    print(f"Onward flights: {len(data.get('onward_flights', []))}")
    print(f"Return flights: {len(data.get('return_flights', []))}")
    if data.get('onward_flights'):
        print(f"First onward: {data['onward_flights'][0]['airline']} at {data['onward_flights'][0]['price_per_adult']}")
    if data.get('return_flights'):
        print(f"First return: {data['return_flights'][0]['airline']} at {data['return_flights'][0]['price_per_adult']}")
except Exception as e:
    print(f"Error: {e}")
