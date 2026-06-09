# services/groq_service.py — Groq API wrapper

import json
import re
from groq import Groq
from config import config

client = Groq(api_key=config.GROQ_API_KEY)

def _call_groq(prompt: str, system: str, model: str = None, temperature: float = 0.3) -> str:
    """Base Groq call — returns raw text."""
    model = model or config.GROQ_MODEL_FAST
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": prompt}
        ],
        temperature=temperature,
        max_tokens=2048,
    )
    return response.choices[0].message.content.strip()

def _extract_json(text: str) -> dict:
    """Extract JSON from LLM response safely."""
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*',     '', text)
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}

# ==================== LEAD PARSER ====================

LEAD_PARSER_SYSTEM = """You are an AI assistant for KLAR Tours, a travel company CRM.
Your job is to extract structured lead information from raw customer messages.
Always respond with valid JSON only — no explanation, no markdown, just the JSON object.

Extract these fields (use null if not found):
- name: customer name
- email: email address
- phone: phone number
- destination: travel destination(s)
- service_type: one of [Holiday Package, Visa, Event, Corporate Tour, Honeymoon, Adventure]
- travel_date: when they want to travel
- trip_duration: number of days/nights
- budget: budget amount or range (keep original currency)
- travelers: number of people
- category: one of [Honeymoon, Family, Solo, Group, Corporate, Adventure]
- notes: any other important details
- confidence: float 0.0-1.0 indicating how complete the extracted data is
"""

def parse_lead_from_message(message: str, source: str = "whatsapp") -> dict:
    """Parse a raw message and extract lead fields using Groq."""
    prompt = f"""Source: {source}
Customer Message:
\"\"\"{message}\"\"\"

Extract all lead information from this message and return as JSON."""
    raw    = _call_groq(prompt, LEAD_PARSER_SYSTEM, model=config.GROQ_MODEL_SMART)
    result = _extract_json(raw)
    result["source"] = source
    return result

# ==================== CALL SUMMARY ====================

CALL_SUMMARY_SYSTEM = """You are an AI assistant for KLAR Tours CRM.
Analyze call notes or transcripts and extract structured information.
Always respond with valid JSON only — no explanation, no markdown.

Extract these fields:
- customer_name: name of the customer
- destination: travel destination mentioned
- budget: budget mentioned
- travel_date: travel date or timeframe
- travelers: number of travelers
- category: trip category (Honeymoon/Family/Solo/Group/Corporate/Adventure)
- key_requirements: list of key requirements mentioned
- next_steps: list of action items from the call
- follow_up_tasks: list of objects with {task, due_in, priority}
- sentiment: positive | neutral | negative
- summary_text: 2-3 sentence summary of the call
"""

def summarize_call(transcript: str, rm_name: str = None) -> dict:
    """Summarize a call transcript using Groq."""
    rm_ctx = f"RM Name: {rm_name}\n" if rm_name else ""
    prompt = f"""{rm_ctx}Call Transcript/Notes:
\"\"\"{transcript}\"\"\"

Extract structured information from this call and return as JSON."""
    raw = _call_groq(prompt, CALL_SUMMARY_SYSTEM, model=config.GROQ_MODEL_SMART)
    return _extract_json(raw)

# ==================== SMART LEAD ASSIGNMENT ====================

ASSIGNMENT_SYSTEM = """You are a smart lead routing AI for KLAR Tours CRM.
Given a lead's details and a list of RMs with their profiles, pick the best RM.
Return ONLY valid JSON:
{
  "rm_id": "string",
  "rm_name": "string",
  "reason": "1-sentence reason why this RM is best",
  "match_score": 0-100
}
"""

def suggest_rm_assignment(lead_data: dict, rm_profiles: list) -> dict:
    """
    Suggest the best RM to assign a lead to.
    rm_profiles: list of dicts with id, name, expertise, destinations, workload, conversion_rate
    """
    prompt = f"""Lead Details:
{json.dumps(lead_data, indent=2)}

Available RMs:
{json.dumps(rm_profiles, indent=2)}

Pick the best RM for this lead and return JSON."""
    raw = _call_groq(prompt, ASSIGNMENT_SYSTEM, model=config.GROQ_MODEL_SMART)
    return _extract_json(raw)

# ==================== FOLLOW-UP SUGGESTIONS ====================

FOLLOWUP_SYSTEM = """You are a follow-up AI assistant for KLAR Tours CRM.
Generate smart follow-up message suggestions for a travel RM.
Return ONLY valid JSON:
{
  "suggestions": [
    {
      "message": "exact message the RM can send",
      "send_via": "whatsapp|email|call",
      "send_at": "best time e.g. Today 7 PM",
      "urgency": "high|medium|low",
      "reason": "why this message works"
    }
  ]
}
Generate 2-3 suggestions with different tones/channels.
Keep WhatsApp messages conversational and concise.
Keep email messages more formal.
"""

def suggest_followup(lead_data: dict, context: str = None) -> dict:
    """Generate follow-up message suggestions for a lead."""
    ctx = f"\nAdditional context: {context}" if context else ""
    prompt = f"""Lead Details:
{json.dumps(lead_data, indent=2)}{ctx}

Generate smart follow-up suggestions for this lead."""
    raw = _call_groq(prompt, FOLLOWUP_SYSTEM, model=config.GROQ_MODEL_SMART, temperature=0.6)
    return _extract_json(raw)

# ==================== CUSTOMER PROFILE INTELLIGENCE ====================

PROFILE_SYSTEM = """You are a customer intelligence AI for KLAR Tours CRM.
Analyze customer history and interactions to build an intelligent customer profile.
Return ONLY valid JSON:
{
  "preferred_destinations": ["list of destinations they love"],
  "budget_range": "e.g. ₹1.5L - ₹3L per person",
  "travel_style": "Luxury | Mid-range | Budget | Adventure | Cultural",
  "hotel_preference": "e.g. 5-star boutique, beach resorts",
  "food_preferences": ["list"],
  "travel_frequency": "e.g. 2-3 times per year",
  "best_time_to_contact": "e.g. Evenings after 7 PM",
  "upsell_opportunities": ["specific upsell ideas"],
  "suggested_packages": ["package recommendations"],
  "summary": "2-3 sentence customer profile summary"
}
"""

def build_customer_profile(customer_data: dict) -> dict:
    """Build an intelligent customer profile from their history."""
    prompt = f"""Customer Data:
{json.dumps(customer_data, indent=2)}

Build a comprehensive customer intelligence profile."""
    raw = _call_groq(prompt, PROFILE_SYSTEM, model=config.GROQ_MODEL_SMART, temperature=0.4)
    return _extract_json(raw)

# ==================== REVENUE FORECAST ====================

FORECAST_SYSTEM = """You are a revenue forecasting AI for KLAR Tours CRM.
Analyze the pipeline data and predict monthly revenue and performance metrics.
Return ONLY valid JSON:
{
  "expected_revenue": "e.g. ₹1.8 Cr",
  "expected_revenue_range": {"min": "₹1.5 Cr", "max": "₹2.1 Cr"},
  "expected_bookings": 45,
  "conversion_rate_prediction": "32%",
  "top_performing_rm": "RM name",
  "top_destination": "destination",
  "revenue_by_service": {"Tour Packages": "₹80L", "Flights": "₹30L"},
  "risk_leads": ["leads at risk of going cold"],
  "opportunities": ["specific actions to increase revenue"],
  "monthly_trend": "Increasing | Stable | Declining",
  "confidence": "High | Medium | Low",
  "insights": ["key insights from the data"]
}
"""

def forecast_revenue(pipeline_data: dict) -> dict:
    """Forecast monthly revenue from pipeline data."""
    prompt = f"""Pipeline Data:
{json.dumps(pipeline_data, indent=2)}

Generate revenue forecast and insights."""
    raw = _call_groq(prompt, FORECAST_SYSTEM, model=config.GROQ_MODEL_SMART, temperature=0.2)
    return _extract_json(raw)

# ==================== TEAM PERFORMANCE AI ====================

TEAM_SYSTEM = """You are a team performance AI for KLAR Tours admin.
Analyze RM performance data and generate actionable recommendations.
Return ONLY valid JSON:
{
  "top_performers": [{"name": "RM", "reason": "why they're top"}],
  "needs_support": [{"name": "RM", "issue": "what's wrong", "suggestion": "how to help"}],
  "recommendations": [
    {"action": "specific action", "target_rm": "RM name or All", "expected_impact": "impact"}
  ],
  "team_insights": ["key observations about the team"],
  "lead_redistribution": [{"from": "RM A", "to": "RM B", "reason": "why", "lead_type": "type"}]
}
"""

def analyze_team_performance(team_data: dict) -> dict:
    """Analyze team performance and generate recommendations."""
    prompt = f"""Team Performance Data:
{json.dumps(team_data, indent=2)}

Generate performance analysis and actionable recommendations."""
    raw = _call_groq(prompt, TEAM_SYSTEM, model=config.GROQ_MODEL_SMART, temperature=0.3)
    return _extract_json(raw)
