# services/gemini_service.py — Gemini with Groq fallback on quota exceeded

import json
import re
import google.generativeai as genai
from config import config

genai.configure(api_key=config.GEMINI_API_KEY)

def _call_gemini(prompt: str, temperature: float = 0.7) -> str:
    """Gemini call with automatic Groq fallback on quota exceeded."""
    # Tier 1: Gemini Pool (Flash 2.0 -> Flash 1.5 -> Pro)
    for model_name in ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-flash-8b", "gemini-1.0-pro"]:
        try:
            model = genai.GenerativeModel(model_name)
            generation_config = genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=4096,
            )
            response = model.generate_content(prompt, generation_config=generation_config)
            return response.text.strip()
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "not found" in err.lower() or "limit" in err.lower():
                print(f"[Brain-Cascade] Gemini {model_name} exhausted. Trying next...")
                continue
            else:
                raise e

    # Tier 2: Groq Cascade (Smart 70B -> High-Limit 8B -> Mixtral)
    print("[Brain-Cascade] All Gemini models exhausted. Switching to Groq Cascade...")
    return _call_groq_cascade(prompt, temperature)


def _call_groq_cascade(prompt: str, temperature: float = 0.7) -> str:
    """Groq fallback that cascades through models to bypass rate limits."""
    from groq import Groq
    client = Groq(api_key=config.GROQ_API_KEY)
    
    # Try models in descending order of 'smartness' but ascending order of 'availability'
    models = [
        config.GROQ_MODEL_SMART,      # llama-3.3-70b-versatile
        config.GROQ_MODEL_FAST,       # llama-3.1-8b-instant (High limits)
        "mixtral-8x7b-32768"          # Third resort
    ]
    
    for model_name in models:
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=4096,
                timeout=30,
            )
            print(f"[Brain-Cascade] Response received from Groq: {model_name}")
            return response.choices[0].message.content.strip()
        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower():
                print(f"[Brain-Cascade] Groq {model_name} rate limited. Falling back...")
                continue
            else:
                print(f"[Brain-Cascade] Groq {model_name} unexpected error: {e}")
                continue
                
    return "I'm sorry, all my AI brains are currently resting (rate limits exceeded). Please try again in a few minutes."


def _extract_json(text: str) -> dict:
    """Extract JSON from response safely."""
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text.strip())
    except Exception:
        return {}


def ask_travel_assistant(question: str, context: str = None, lead_id: str = None) -> str:
    """Intelligent AI travel knowledge assistant that routes to specific tools."""
    prompt = f"""You are the master "Travel Brain" for KLAR Tours.
    
    User Query: {question}
    Current Context: {context if context else 'General Hub'}
    Selected Lead ID: {lead_id if lead_id else 'None'}
    
    Capabilities:
    1. Travel Knowledge: General destinations, visas, tips.
    2. Lead Intelligence: Summary of specific leads, status, history. (If Lead ID provided)
    3. Flight Search: Finding flights between cities.
    
    STRICT RULES FOR FORMATTING:
    - ALWAYS use clear Markdown: ## for main headers, ### for subheaders.
    - Use **bold** for emphasis on important names, prices, or dates.
    - Use bullet points for clear, scannable lists.
    - If providing a travel plan, use a clear Day-by-Day breakdown with spacing.
    - If listing flights, use a properly formatted Markdown Table.
    - Ensure there is a blank line between all paragraphs and list items for readability.
    
    Instructions:
    - Answer the question clearly and professionally.
    - **CRITICAL**: If this is a follow-up question (context exists or query implies continuation), DO NOT provide a general introduction to KLAR Tours.
    - **FLIGHT FORMATTING**: If 'LIVE FLIGHT DATA' is in context, you MUST present the options in a **clean Markdown Table**. 
    - **HOTEL FORMATTING**: If 'LIVE HOTEL DATA' is in context, you MUST present the options in a **clean Markdown Table**. 
    - **PRICING BREAKDOWN**: To ensure transparency, the tables MUST include:
      - **Price Per Adult**
      - **Price Per Child** (if children are in the group)
      - **Total Group Price** (Highlighted in **bold**)
    - Use Star Emojis (⭐) for hotel ratings.
    - NEVER provide flights or hotels as a plain list or block of text. 
    - The flight table must include: Airline, Code, Departure, Arrival, Price/Adult, Price/Child, and **Total Price**.
    - The hotel table must include: Hotel Name, Stars, Location, Price/Night, and **Total Stay Price**.
    - If the user specifies PAX (e.g., 2 adults), acknowledge it: "I've found these options for your group of 2..."
    - End your response with a clear 'Next Step' or advice.
    """
    return _call_gemini(prompt, temperature=0.7)


def generate_itinerary(
    destination: str,
    duration_days: int,
    budget: str = None,
    category: str = None,
    travelers: str = None,
    travel_date: str = None,
    preferences: str = None,
) -> dict:
    """Generate full day-by-day itinerary with retries for JSON stability."""
    prompt = f"""You are a luxury travel planner for KLAR Tours, India.
    Create a detailed day-by-day itinerary for {destination} for {duration_days} days.
    
    Travelers: {travelers or '2 adults'}
    Budget: {budget or 'Moderate'}
    Travel Date: {travel_date or 'Flexible'}
    Preferences: {preferences or 'Mix of culture and relaxation'}

    STRICT: Return ONLY valid JSON. No conversational text.
    Format:
    {{
      "destination": "{destination}",
      "duration": "{duration_days} days",
      "days": [
        {{
          "day": 1,
          "title": "Arrival",
          "activities": [
            {{"time": "Morning", "activity": "Check-in", "tip": "Rest"}}
          ]
        }}
      ],
      "inclusions": ["Accommodation"],
      "tips": ["Sunscreen"],
      "estimated_cost": "{budget or 'Contact us'}"
    }}"""

    for attempt in range(2):
        raw = _call_gemini(prompt, temperature=0.7)
        data = _extract_json(raw)
        if data and "days" in data:
            return data
        print(f"[Gemini] Attempt {attempt+1} failed to produce valid JSON. Retrying...")
    
    return {}


def revise_itinerary(
    current_days_json: list,
    client_message: str,
    destination: str = "",
    duration_days: int = 0,
    current_prices: dict = None,
) -> dict:
    """
    AI Concierge: revises an existing itinerary based on client feedback.
    Returns { "days": [...], "summary": "what changed", "prices": {...} } or empty dict.
    """
    prompt = f"""You are a luxury travel concierge for KLAR Tours.
    A client is viewing their travel proposal for {destination} ({duration_days} days) and has requested changes.

    CLIENT REQUEST: "{client_message}"

    CURRENT ITINERARY (JSON):
    {json.dumps(current_days_json, indent=2)}

    CURRENT PRICES (INR):
    {json.dumps(current_prices or {}, indent=2)}

    INSTRUCTIONS:
    1. Read the client's request carefully.
    2. Modify ONLY the parts of the itinerary that relate to their request. Keep unchanged days exactly as they are.
    3. If they ask to swap activities, replace with better alternatives for {destination}.
    4. If they ask for flight/hotel upgrades or downgrades, YOU MUST ADJUST THE PRICES accordingly in the output JSON.
    5. Maintain the exact same JSON structure for days.

    STRICT: Return ONLY valid JSON. No conversational text before or after.
    Format:
    {{
      "days": [
        {{
          "day": 1,
          "title": "...",
          "activities": [
            {{"time": "Morning", "activity": "...", "tip": "..."}}
          ]
        }}
      ],
      "summary": "Brief 1-line summary of what was changed",
      "prices": {{
        "budget_price": 450000,
        "value_price": 520000,
        "premium_price": 680000
      }}
    }}"""

    for attempt in range(2):
        raw = _call_gemini(prompt, temperature=0.6)
        data = _extract_json(raw)
        if data and "days" in data:
            print(f"[Gemini] Itinerary revision successful on attempt {attempt+1}")
            return data
        print(f"[Gemini] Revision attempt {attempt+1} failed. Retrying...")

    return {}
