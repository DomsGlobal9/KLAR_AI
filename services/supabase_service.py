# services/supabase_service.py — Supabase read/write for production schema

from supabase import create_client, Client
from config import config
from typing import Optional
import json

supabase: Client = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)

# ==================== LEADS ====================

def save_parsed_lead(parsed_lead: dict, source: str = "whatsapp") -> Optional[str]:
    try:
        db_lead = {
            "name":          parsed_lead.get("name") or "Unknown",
            "email":         parsed_lead.get("email"),
            "phone":         parsed_lead.get("phone"),
            "service_type":  parsed_lead.get("service_type"),
            "destination":   parsed_lead.get("destination"),
            "budget":        parsed_lead.get("budget"),
            "travel_date":   parsed_lead.get("travel_date"),
            "trip_duration": parsed_lead.get("trip_duration"),
            "travelers":     parsed_lead.get("travelers"),
            "category":      parsed_lead.get("category"),
            "status":        "active",
            "type":          "travel",
            "captured_from": "api",
            "source":        source,
            "parsed_from":   source,
        }
        db_lead = {k: v for k, v in db_lead.items() if v is not None}
        response = supabase.table("leads").insert(db_lead).execute()
        if response.data:
            return response.data[0]["id"]
        return None
    except Exception as e:
        print(f"[Supabase] Error saving lead: {e}")
        return None

def update_lead_score(lead_id: str, score: int, reason: str) -> bool:
    try:
        supabase.table("leads").update({
            "ai_score": score, "ai_score_reason": reason
        }).eq("id", lead_id).execute()
        return True
    except Exception as e:
        print(f"[Supabase] Error updating lead score: {e}")
        return False

def update_lead_assignment(lead_id: str, rm_id: str) -> bool:
    try:
        supabase.table("leads").update({"assigned_to": rm_id}).eq("id", lead_id).execute()
        return True
    except Exception as e:
        print(f"[Supabase] Error updating assignment: {e}")
        return False

def get_lead(lead_id: str) -> Optional[dict]:
    try:
        response = supabase.table("leads").select("*").eq("id", lead_id).single().execute()
        return response.data
    except Exception as e:
        print(f"[Supabase] Error fetching lead: {e}")
        return None

def get_lead_requirements(lead_id: str) -> Optional[dict]:
    try:
        response = supabase.table("lead_requirements").select("*").eq("lead_id", lead_id).limit(1).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"[Supabase] Error fetching lead requirements: {e}")
        return None

# ==================== USERS / RMs ====================

def get_all_rms() -> list:
    """Fetch RMs — maps full_name to name for AI compatibility."""
    try:
        response = (
            supabase.table("users")
            .select("id, full_name, username, email, role, status, department, notes, assigned_leads_count")
            .eq("role", "rm").eq("status", "active").execute()
        )
        rms = []
        for u in (response.data or []):
            stats = get_rm_lead_count(u["id"])
            rms.append({
                "id":          u.get("id"),
                "name":        u.get("full_name") or u.get("username") or "Unknown",
                "email":       u.get("email"),
                "role":        u.get("role"),
                "department":  u.get("department"),
                "notes":       u.get("notes"),
                "open_leads":  stats["open_leads"],
                "won_leads":   stats["won_leads"],
            })
        return rms
    except Exception as e:
        print(f"[Supabase] Error fetching RMs: {e}")
        return []

def get_rm_lead_count(rm_id: str) -> dict:
    try:
        open_res = supabase.table("leads").select("id", count="exact").eq("assigned_to", rm_id).in_("status", ["active", "new"]).execute()
        won_res  = supabase.table("leads").select("id", count="exact").eq("assigned_to", rm_id).eq("stage", "Closed Won").execute()
        return {"open_leads": open_res.count or 0, "won_leads": won_res.count or 0}
    except Exception as e:
        return {"open_leads": 0, "won_leads": 0}

# ==================== ITINERARIES ====================

def save_itinerary(lead_id: Optional[str], destination: str, content: dict) -> Optional[str]:
    """Save to itinerary_services (production table)."""
    try:
        record = {
            "service_name": destination,
            "service_code": "ITINERARY",
            "service_icon": "map",
            "is_primary":   True,
            "sort_order":   1,
            "itinerary_id": lead_id or "00000000-0000-0000-0000-000000000000",
        }
        response = supabase.table("itinerary_services").insert(record).execute()
        if response.data:
            return response.data[0]["id"]
        return None
    except Exception as e:
        print(f"[Supabase] Itinerary save skipped: {e}")
        return None

# ==================== CALL SUMMARIES & TASKS ====================
# Production doesn't have call_summaries or tasks tables yet
# Using audit_logs as fallback

def save_call_summary(interaction_id: Optional[str], transcript: str, summary: dict) -> bool:
    try:
        supabase.table("audit_logs").insert({
            "action":      "CALL_SUMMARY",
            "entity_type": "lead",
            "entity_id":   interaction_id or "unknown",
            "new_values":  json.dumps({"transcript": transcript[:500], "summary": summary}),
        }).execute()
        return True
    except Exception as e:
        print(f"[Supabase] Error saving call summary: {e}")
        return False

def save_followup_tasks(tasks: list, lead_id: Optional[str], rm_name: Optional[str]) -> bool:
    try:
        for task in tasks:
            supabase.table("audit_logs").insert({
                "action":      "FOLLOWUP_TASK",
                "entity_type": "lead",
                "entity_id":   lead_id or "unknown",
                "new_values":  json.dumps({
                    "title":    task.get("task", "Follow up"),
                    "priority": task.get("priority", "medium"),
                    "due_in":   task.get("due_in", ""),
                    "rm_name":  rm_name,
                }),
            }).execute()
        return True
    except Exception as e:
        print(f"[Supabase] Error saving tasks: {e}")
        return False

# ==================== INTERACTIONS ====================

def save_interaction(interaction_data: dict) -> Optional[str]:
    try:
        response = supabase.table("audit_logs").insert({
            "action":      "INTERACTION",
            "entity_type": "lead",
            "entity_id":   interaction_data.get("lead_id", "unknown"),
            "new_values":  json.dumps(interaction_data),
        }).execute()
        if response.data:
            return response.data[0]["id"]
        return None
    except Exception as e:
        print(f"[Supabase] Error saving interaction: {e}")
        return None

def get_interactions(lead_id: str) -> list:
    try:
        response = (
            supabase.table("audit_logs")
            .select("*").eq("entity_id", lead_id).eq("action", "INTERACTION")
            .order("created_at", desc=True).execute()
        )
        return response.data or []
    except Exception as e:
        return []

# ==================== PIPELINE ====================

def get_pipeline_snapshot() -> dict:
    try:
        leads_res = (
            supabase.table("leads")
            .select("id, name, destination, budget, service_type, category, stage, status, assigned_to, created_at")
            .in_("status", ["active", "new"]).execute()
        )
        leads = leads_res.data or []
        stage_counts: dict = {}
        budgets = []
        for lead in leads:
            stage = lead.get("stage", "lead")
            stage_counts[stage] = stage_counts.get(stage, 0) + 1
            b = lead.get("budget", "")
            if b:
                try:
                    num = float("".join(c for c in str(b) if c.isdigit() or c == "."))
                    if num > 0: budgets.append(num)
                except Exception:
                    pass
        return {
            "total_active_leads":   len(leads),
            "leads_by_stage":       stage_counts,
            "total_pipeline_value": sum(budgets),
            "avg_deal_size":        round(sum(budgets) / len(budgets), 2) if budgets else 0,
        }
    except Exception as e:
        print(f"[Supabase] Error building pipeline snapshot: {e}")
        return {}

def save_ai_quote(lead_id: str, lead_data: dict, proposal_text: str) -> Optional[str]:
    """Save an AI-generated proposal as a Quote in the database."""
    try:
        import random
        quote_num = f"AI-QT-{random.randint(10000, 99999)}"
        
        record = {
            "lead_id":       lead_id,
            "quote_number":  quote_num,
            "client_name":   lead_data.get("name", "Client"),
            "client_email":  lead_data.get("email", ""),
            "destination":   lead_data.get("destination", ""),
            "status":        "draft",
            "total":         0, # To be updated by RM
            "itinerary_details": {
                "ai_generated": True,
                "proposal_text": proposal_text,
                "tiers": ["Budget", "Value", "Premium"]
            }
        }
        
        response = supabase.table("quotes").insert(record).execute()
        if response.data:
            return response.data[0]["id"]
        return None
    except Exception as e:
        print(f"[Supabase] Error saving AI quote: {e}")
        return None
