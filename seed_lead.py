import os
import uuid
import json
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_SERVICE_KEY")
supabase = create_client(url, key)

lead_id = str(uuid.uuid4())

# Create Lead
lead_data = {
    "id": lead_id,
    "name": "Sarah Jenkins",
    "email": "sarah.j@example.com",
    "phone": "+91 9988776655",
    "destination": "Maldives Luxury",
    "travel_date": "2024-12-15",
    "trip_duration": "5 Nights",
    "travelers": "2 Adults",
    "budget": "$5,000",
    "stage": "Proposal Ready",
    "assigned_to": "Sadasiba",
    "has_itinerary": True,
    "itinerary_id": str(uuid.uuid4())
}

try:
    res = supabase.table("leads").insert(lead_data).execute()
    print(f"Inserted Lead: {res.data[0]['name']} (ID: {lead_id})")

    # Insert interactions
    interactions = [
        {
            "lead_id": lead_id,
            "type": "revision_request",
            "message": "Can we upgrade the room to a water villa for the first 2 nights?"
        },
        {
            "lead_id": lead_id,
            "type": "revision_applied",
            "message": "AI revised itinerary: Upgraded accommodation to Overwater Pool Villa for nights 1-2."
        },
        {
            "lead_id": lead_id,
            "type": "revision_request",
            "message": "Add a sunset dolphin cruise to the itinerary."
        },
        {
            "lead_id": lead_id,
            "type": "revision_applied",
            "message": "AI revised itinerary: Added Sunset Dolphin Cruise on Day 3."
        }
    ]

    for inter in interactions:
        supabase.table("lead_interactions").insert(inter).execute()

    print("Inserted 4 AI interactions.")
except Exception as e:
    print(f"Error: {e}")
