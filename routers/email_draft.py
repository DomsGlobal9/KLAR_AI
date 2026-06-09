# routers/email_draft.py — POST /ai/draft-email
# Generates personalized email draft for RM to send to customer

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from services.gemini_service import _call_gemini
from services.supabase_service import get_lead, get_lead_requirements

router = APIRouter(prefix="/ai", tags=["Email Draft"])


class EmailDraftRequest(BaseModel):
    lead_id:      Optional[str] = None
    email_type:   str = "follow_up"  # follow_up / itinerary / quote / proposal / reminder
    rm_name:      Optional[str] = None
    custom_notes: Optional[str] = None
    # Optional overrides if lead_id not provided
    customer_name:Optional[str] = None
    destination:  Optional[str] = None
    budget:       Optional[str] = None
    travel_date:  Optional[str] = None
    travelers:    Optional[str] = None
    category:     Optional[str] = None


class EmailDraftResponse(BaseModel):
    success:  bool
    subject:  Optional[str] = None
    body:     Optional[str] = None
    tone:     Optional[str] = None
    error:    Optional[str] = None


@router.post("/draft-email", response_model=EmailDraftResponse)
async def draft_email(request: EmailDraftRequest):
    """
    Generate a personalized email draft for RM to send to customer.

    email_type options:
    - follow_up:  Check in after initial inquiry
    - itinerary:  Send itinerary with day-by-day plan
    - quote:      Send pricing and package options
    - proposal:   Full travel proposal
    - reminder:   Payment or booking reminder

    Example:
    {
        "lead_id": "uuid",
        "email_type": "follow_up",
        "rm_name": "Priya"
    }
    """
    try:
        # Fetch lead data from Supabase if lead_id provided
        customer_name = request.customer_name or "Valued Customer"
        destination   = request.destination or ""
        budget        = request.budget or ""
        travel_date   = request.travel_date or ""
        travelers     = request.travelers or ""
        category      = request.category or ""
        service_type  = ""

        if request.lead_id:
            lead = get_lead(request.lead_id)
            if lead:
                customer_name = lead.get("name") or customer_name
                destination   = lead.get("destination") or destination
                budget        = lead.get("budget") or budget
                travel_date   = lead.get("travel_date") or travel_date
                travelers     = lead.get("travelers") or travelers
                category      = lead.get("category") or category
                service_type  = lead.get("service_type") or ""

            lr = get_lead_requirements(request.lead_id)
            if lr:
                destination   = lr.get("to_location") or destination
                budget        = lr.get("budget") or budget
                travel_date   = lr.get("travel_date") or travel_date
                travelers     = str(lr.get("travelers", "")) or travelers
                service_type  = lr.get("services") or service_type

        email_type_prompts = {
            "follow_up":  "a warm follow-up email checking in on their travel inquiry",
            "itinerary":  "an email presenting a travel itinerary with highlights",
            "quote":      "an email presenting package pricing and options",
            "proposal":   "a detailed travel proposal email",
            "reminder":   "a gentle reminder email about completing their booking",
        }

        purpose = email_type_prompts.get(request.email_type, "a professional email")
        rm = request.rm_name or "KLAR Tours Team"
        notes = f"\nAdditional context: {request.custom_notes}" if request.custom_notes else ""

        prompt = f"""You are {rm} from KLAR Tours, writing {purpose} to a customer.

Customer Details:
- Name: {customer_name}
- Service: {service_type or 'Travel Inquiry'}
- Destination: {destination or 'To be discussed'}
- Category: {category or 'General'}
- Budget: {budget or 'Not specified'}
- Travel Date: {travel_date or 'Not specified'}
- Travelers: {travelers or 'Not specified'}{notes}

Write a professional, warm and personalized email.
- Subject line must be specific and compelling
- Body should be 150-200 words
- Friendly but professional tone
- End with clear next step (call, reply, click link)
- Sign off as {rm}, KLAR Tours

Return as plain text:
SUBJECT: [subject here]

[email body here]"""

        raw = _call_gemini(prompt, temperature=0.8)
        if not raw:
            return EmailDraftResponse(success=False, error="Could not generate email draft")

        # Parse subject and body
        lines = raw.strip().split('\n')
        subject = ""
        body_lines = []
        found_subject = False

        for line in lines:
            if line.upper().startswith("SUBJECT:"):
                subject = line.split(":", 1)[1].strip()
                found_subject = True
            elif found_subject:
                body_lines.append(line)

        body = '\n'.join(body_lines).strip()

        if not subject:
            subject = f"Your {destination or 'Travel'} Inquiry — KLAR Tours"
        if not body:
            body = raw.strip()

        return EmailDraftResponse(
            success=True,
            subject=subject,
            body=body,
            tone="Professional & Warm",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
