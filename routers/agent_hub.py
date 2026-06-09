# routers/agent_hub.py — Added PDF Export & Enhanced Activity Logging

import re
import asyncio
import json
import uuid
import io
from datetime import datetime
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from typing import Optional, List
from services.supabase_service import get_lead, get_lead_requirements, supabase
from services.gemini_service import ask_travel_assistant, generate_itinerary, revise_itinerary
from services.tripjack_real import get_real_flights
from services.rategain_hotel import get_real_hotels as get_rategain_hotels
from services.unsplash_service import get_destination_image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor

router = APIRouter(prefix="/agent", tags=["Agent Hub"])

class AgentTriggerRequest(BaseModel):
    command: str
    lead_id: Optional[str] = None
    rm_id:   Optional[str] = None

class AgentRevisionRequest(BaseModel):
    itinerary_id: str
    message: str

def _log_activity(lead_id: str, action_type: str, message: str, itinerary_id: str = None):
    """Log an activity to ai_interactions."""
    try:
        uuid.UUID(str(lead_id))
        record = {
            "lead_id": lead_id,
            "type": action_type,
            "message": message,
            "itinerary_id": itinerary_id
        }
        supabase.table("ai_interactions").insert(record).execute()
        
        # Update lead's updated_at to trigger UI refresh
        supabase.table("leads").update({"updated_at": datetime.utcnow().isoformat()}).eq("id", lead_id).execute()
    except Exception as e:
        print(f"[AgentHub] Could not log activity: {e}")

@router.get("/leads/list")
async def list_active_leads():
    try:
        res = supabase.table("leads").select("*").order("updated_at", desc=True).limit(50).execute()
        leads_data = res.data or []
        if not leads_data:
            return {"success": True, "leads": []}
            
        lead_ids = [l["id"] for l in leads_data]
        
        itin_res = supabase.table("ai_itineraries").select("id, status, lead_id").in_("lead_id", lead_ids).execute()
        itin_map = {}
        for row in (itin_res.data or []):
            itin_map[row["lead_id"]] = row
            
        int_res = supabase.table("ai_interactions").select("message, lead_id, created_at").in_("lead_id", lead_ids).order("created_at", desc=True).execute()
        int_map = {}
        for row in (int_res.data or []):
            if row["lead_id"] not in int_map:
                int_map[row["lead_id"]] = row["message"]
        
        leads = []
        for l in leads_data:
            has_itinerary = l["id"] in itin_map
            itin_status = itin_map[l["id"]]["status"] if has_itinerary else None
            itin_id = itin_map[l["id"]]["id"] if has_itinerary else None
            last_msg = int_map.get(l["id"], "")
            
            leads.append({
                **l,
                "has_itinerary": has_itinerary,
                "itinerary_id": itin_id,
                "itinerary_status": itin_status,
                "last_interaction": last_msg,
                "proposal_link": f"/itinerary/{itin_id}" if itin_id else None
            })
        return {"success": True, "leads": leads}
    except Exception as e:
        return {"success": False, "message": str(e), "leads": []}

@router.get("/leads/{lead_id}/interactions")
async def get_lead_interactions(lead_id: str):
    try:
        res = supabase.table("ai_interactions").select("*").eq("lead_id", lead_id).order("created_at", desc=True).limit(20).execute()
        interactions = []
        for row in (res.data or []):
            interactions.append({
                "id": row["id"],
                "created_at": row["created_at"],
                "type": row["type"],
                "message": row["message"],
            })
        return {"success": True, "interactions": interactions}
    except Exception as e:
        return {"success": False, "interactions": []}

@router.get("/proposal/{itinerary_id}")
async def get_proposal(itinerary_id: str):
    try:
        res = supabase.table("ai_itineraries").select("*").eq("id", itinerary_id).execute()
        if not res.data:
            res = supabase.table("ai_itineraries").select("*").eq("lead_id", itinerary_id).order("created_at", desc=True).limit(1).execute()
        if not res.data:
            return {"success": False, "message": "Proposal not found."}
        proposal = res.data[0]
        lead = get_lead(str(proposal.get("lead_id", "")))
        
        # Inject dynamic hero image if not stored
        if not proposal.get("hero_image"):
            try:
                proposal["hero_image"] = get_destination_image(proposal.get("destination", "travel"))
            except Exception:
                proposal["hero_image"] = "https://images.unsplash.com/photo-1488085061387-422e29b40080?auto=format&fit=crop&q=80&w=1600"
        
        return {"success": True, "proposal": proposal, "lead": lead or {}}
    except Exception as e:
        return {"success": False, "message": str(e)}

@router.get("/proposal/{itinerary_id}/live-options")
async def get_live_options(itinerary_id: str, cabin_class: str = "ECONOMY", trip_type: str = "roundtrip"):
    """
    Lazy-loaded endpoint: fetches LIVE flight prices from TripJack
    and LIVE hotel prices from RateGain for the proposal's destination.
    Accepts cabin_class query param: ECONOMY | PREMIUM_ECONOMY | BUSINESS | FIRST
    Accepts trip_type query param: oneway | roundtrip (default: roundtrip)
    Called separately from the main proposal load so the page renders instantly.
    """
    try:
        res = supabase.table("ai_itineraries").select(
            "destination, origin, travel_date, travelers, duration_days"
        ).eq("id", itinerary_id).execute()
        if not res.data:
            return {"success": False, "flights": [], "hotels": [], "message": "Proposal not found."}
        
        p = res.data[0]
        dest = p.get("destination", "Dubai")
        origin = p.get("origin", "Delhi")
        travelers = p.get("travelers") or 2
        duration = p.get("duration_days") or 7
        
        # Normalize cabin class
        cabin = cabin_class.upper().strip()
        if cabin not in ("ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"):
            cabin = "ECONOMY"
        
        # Normalize trip type
        t_type = trip_type.lower().strip()
        if t_type not in ("oneway", "roundtrip"):
            t_type = "roundtrip"
        
        # Use travel_date if available, else 30 days from now
        from datetime import timedelta
        travel_date = p.get("travel_date")
        if not travel_date:
            travel_date = (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d")
        
        # Calculate return date for round-trip (travel_date + duration_days)
        return_date = None
        if t_type == "roundtrip":
            try:
                dep_dt = datetime.strptime(travel_date[:10], "%Y-%m-%d")
                return_date = (dep_dt + timedelta(days=int(duration))).strftime("%Y-%m-%d")
            except Exception:
                return_date = (datetime.utcnow() + timedelta(days=30 + int(duration))).strftime("%Y-%m-%d")
        
        print(f"[DEBUG] Flight Search: {origin} -> {dest} | Trip: {t_type} | Dep: {travel_date} | Ret: {return_date}")

        # --- Fetch LIVE Flights from TripJack ---
        onward_flights = []
        return_flights = []
        try:
            print(f"[LiveOptions] Fetching TripJack flights ({t_type}): {origin} -> {dest} | Cabin: {cabin}", flush=True)
            flight_result = await asyncio.to_thread(
                get_real_flights, origin, dest, travel_date,
                adults=travelers, cabin_class=cabin,
                trip_type=t_type, return_date=return_date
            )
            
            if t_type == "roundtrip" and isinstance(flight_result, dict):
                onward_flights = flight_result.get("onward", [])
                return_flights = flight_result.get("return", [])
            else:
                onward_flights = flight_result if isinstance(flight_result, list) else []
        except Exception as fe:
            print(f"[LiveOptions] TripJack flight error: {fe}")
        
        # --- Fetch LIVE Hotels from RateGain (primary) ---
        hotels = []
        try:
            print(f"[LiveOptions] Fetching RateGain hotels for {dest}", flush=True)
            hotels = await asyncio.to_thread(
                get_rategain_hotels, dest, travel_date, adults=travelers
            )
        except Exception as he:
            print(f"[LiveOptions] RateGain hotel error: {he}")
        
        # --- Fallback: TripJack Hotels if RateGain returned nothing ---
        if not hotels:
            try:
                from services.tripjack_real import get_real_hotels as get_tj_hotels
                print(f"[LiveOptions] RateGain empty, falling back to TripJack hotels for {dest}", flush=True)
                hotels = await asyncio.to_thread(
                    get_tj_hotels, dest, travel_date, adults=travelers
                )
            except Exception as tje:
                print(f"[LiveOptions] TripJack hotel fallback error: {tje}")
        
        return {
            "success": True,
            "trip_type": t_type,
            "cabin_class": cabin,
            "flights": onward_flights[:5],           # backward compat (one-way consumers)
            "onward_flights": onward_flights[:5],     # new: outbound flights
            "return_flights": return_flights[:5],     # new: return flights
            "hotels": hotels[:5],
            "search_params": {
                "origin": origin,
                "destination": dest,
                "date": travel_date,
                "return_date": return_date,
                "travelers": travelers,
                "duration": duration,
                "cabin_class": cabin,
                "trip_type": t_type,
            }
        }
    except Exception as e:
        print(f"[LiveOptions] Error: {e}")
        return {"success": False, "flights": [], "onward_flights": [], "return_flights": [], "hotels": [], "message": str(e)}

@router.post("/leads/{lead_id}/approve")
async def approve_proposal(lead_id: str, body: dict = {}):
    try:
        tier = body.get("tier", "value")
        supabase.table("leads").update({"status": "converted", "stage": "Closed Won"}).eq("id", lead_id).execute()
        supabase.table("ai_itineraries").update({
            "status": "approved",
            "approved_at": datetime.utcnow().isoformat(),
            "approved_tier": tier
        }).eq("lead_id", lead_id).execute()
        _log_activity(lead_id, "approval", f"Client approved the {tier} package!")
        return {"success": True, "message": "Proposal approved!"}
    except Exception as e:
        return {"success": False, "message": str(e)}

@router.post("/trigger")
async def trigger_agent(request: AgentTriggerRequest):
    steps = []
    def step(label: str, status: str = "success", step_type: str = "system"):
        steps.append({"id": str(len(steps) + 1), "type": step_type, "status": status, "label": label, "timestamp": datetime.now().strftime("%I:%M %p")})

    try:
        command = request.command or ""
        lead_id = None
        # 1. Prioritize explicit hex ID in the command text (e.g. #711e96, a939769c, or full UUID)
        match = re.search(r'\b([0-9a-fA-F]{6,36})\b', command)
        if match:
            short_id = match.group(1).lower()
            res = supabase.table("leads").select("id").limit(5000).execute()
            for row in (res.data or []):
                if str(row.get("id", "")).lower().startswith(short_id):
                    lead_id = row["id"]
                    break
                    
        # 2. Fall back to the selected sidebar lead if no explicit ID is in the command
        if not lead_id:
            lead_id = request.lead_id
        
        if not lead_id:
            return {"success": False, "steps": [{"label": "No Lead ID found. Use #<ID>", "status": "error"}], "final_output": "Lead ID missing."}

        step(f"Agent activated. Resolving lead...")
        print(f"[AgentHub] Triggered for command: {command}")
        
        lead_data = get_lead(lead_id)
        if not lead_data:
            print(f"[AgentHub] Error: Lead {lead_id} not found")
            step("Lead not found.", "error")
            return {"success": False, "steps": steps, "final_output": "Lead not found."}

        # Extract requirements from Supabase
        print(f"[AgentHub] Fetching requirements for {lead_id}...")
        reqs = get_lead_requirements(lead_id)
        
        # 1. Resolve Destination (to_location or destination)
        dest_raw = None
        if reqs:
            dest_raw = reqs.get("to_location") or reqs.get("destination")
        if not dest_raw:
            dest_raw = lead_data.get("destination")
        if not dest_raw:
            dest_raw = "Dubai"
        dest = dest_raw.split(",")[0].strip() if "," in dest_raw else dest_raw

        # 2. Resolve Origin (from_location or origin)
        origin_raw = None
        if reqs:
            origin_raw = reqs.get("from_location") or reqs.get("origin")
        if not origin_raw:
            origin_raw = lead_data.get("origin") or lead_data.get("city")
        if not origin_raw:
            origin_raw = "Delhi"
        origin = origin_raw.split(",")[0].strip() if "," in origin_raw else origin_raw

        # 3. Resolve Budget
        budget = None
        if reqs:
            budget = reqs.get("budget")
        if not budget:
            budget = lead_data.get("budget")
        if not budget:
            budget = "Luxury"

        # 4. Resolve Travel Date
        dates = None
        if reqs:
            dates = reqs.get("travel_date")
        if not dates:
            dates = lead_data.get("travel_date")
        if not dates:
            dates = "Oct 2026"

        # 5. Resolve Travelers
        pax = None
        if reqs:
            pax = reqs.get("travelers")
        if not pax:
            pax = lead_data.get("travelers")
        if not pax:
            pax = "2 adults"

        # 6. Resolve Duration
        duration_days = 5
        if reqs and reqs.get("travel_date") and reqs.get("return_date"):
            try:
                from datetime import date
                d1 = date.fromisoformat(str(reqs.get("travel_date")))
                d2 = date.fromisoformat(str(reqs.get("return_date")))
                duration_days = max(1, (d2 - d1).days)
            except Exception:
                pass
        if duration_days == 5:
            dur_src = (reqs.get("trip_duration") if reqs else None) or lead_data.get("trip_duration")
            if dur_src:
                try:
                    duration_days = int(re.search(r'\d+', str(dur_src)).group())
                except Exception:
                    pass
        
        step(f"Lead resolved: {lead_data.get('name')} → {dest}")
        step(f"Extracted requirements: {budget}, {dates}, {pax}")
        step(f"Searching live GDS inventory...", "success", "search")
        
        # AI Generation using requirements
        print(f"[AgentHub] Generating itinerary for {dest}...")
        try:
            itinerary_data = await asyncio.to_thread(
                generate_itinerary, 
                destination=dest, 
                duration_days=duration_days,
                budget=budget,
                travelers=pax,
                travel_date=dates,
                preferences=reqs.get("notes") if reqs else None
            )
            
            if not itinerary_data or "days" not in itinerary_data:
                print(f"[AgentHub] AI Generation Error: Model returned empty or invalid data")
                step("AI model busy or rate limited. Please retry.", "error")
                return {"success": False, "steps": steps, "final_output": "AI generation failed. Please try again in a moment."}
                
            step("Generating AI day-by-day itinerary...", "success", "generate")
        except Exception as ai_err:
            print(f"[AgentHub] AI Generation Error: {ai_err}")
            step(f"AI Generation failed: {str(ai_err)}", "error")
            return {"success": False, "steps": steps, "final_output": "AI Generation failed."}
        
        # Save
        print(f"[AgentHub] Saving proposal to database...")
        # Ensure days_json is a clean list of dicts
        days_to_save = itinerary_data.get("days", [])
        if not isinstance(days_to_save, list):
            days_to_save = []

        # Fetch destination hero image (Unsplash -> Fallback -> Default)
        step("Fetching destination imagery...", "success", "search")
        try:
            hero_image = await asyncio.to_thread(get_destination_image, dest)
        except Exception:
            hero_image = "https://images.unsplash.com/photo-1488085061387-422e29b40080?auto=format&fit=crop&q=80&w=1600"

        # Use resolved origin and travelers
        travel_date_raw = dates
        travelers_count = 2
        try:
            travelers_count = int(re.search(r'\d+', str(pax)).group())
        except Exception:
            pass

        record = {
            "lead_id": lead_id, 
            "client_name": lead_data.get("name"), 
            "client_email": lead_data.get("email"),
            "destination": dest,
            "origin": origin,
            "travelers": travelers_count,
            "duration_days": duration_days,
            "status": "draft", 
            "days_json": json.dumps(days_to_save),
            "budget_price": 450000, 
            "value_price": 520000, 
            "premium_price": 680000,
            "created_by_rm": "AI Agent v5"
        }
        
        try:
            itin_res = supabase.table("ai_itineraries").insert(record).execute()
            itinerary_id = itin_res.data[0]["id"]
        except Exception as db_err:
            print(f"[AgentHub] Database Insert Error (ai_itineraries): {db_err}")
            step("Failed to save proposal to DB.", "error")
            return {"success": False, "steps": steps, "final_output": f"Database Error: {str(db_err)}"}
        
        step("Proposal saved successfully!", "success", "system")
        
        try:
            _log_activity(lead_id, "proposal_generated", f"AI generated a new proposal for {dest}.", itinerary_id=itinerary_id)
        except Exception as log_err:
            print(f"[AgentHub] Activity Log Error: {log_err}")
            # Don't fail the whole mission if just logging fails
        
        try:
            supabase.table("leads").update({"stage": "Proposal Sent"}).eq("id", lead_id).execute()
        except Exception as update_err:
            print(f"[AgentHub] Warning: Could not update lead stage: {update_err}")

        print(f"[AgentHub] Mission Accomplished for {lead_id}")
        return {"success": True, "lead_id": lead_id, "itinerary_id": itinerary_id, "steps": steps, "final_output": f"✅ Proposal ready for {lead_data.get('name')}!"}
    except Exception as e:
        print(f"[AgentHub] Global Exception: {e}")
        return {"success": False, "steps": steps, "final_output": str(e)}

@router.post("/revise")
async def revise_proposal(request: AgentRevisionRequest):
    try:
        res = supabase.table("ai_itineraries").select("*").eq("id", request.itinerary_id).execute()
        if not res.data:
            return {"success": False, "final_output": "Proposal not found."}
        proposal = res.data[0]
        lead_id = proposal.get("lead_id")
        dest = proposal.get("destination", "")
        duration = proposal.get("duration_days", 5)
        
        # Log the client's revision request
        _log_activity(lead_id, "revision_request", request.message, itinerary_id=request.itinerary_id)
        
        # Parse current days_json
        current_days = proposal.get("days_json", "[]")
        if isinstance(current_days, str):
            try:
                current_days = json.loads(current_days)
            except:
                current_days = []
        
        current_prices = {
            "budget_price": proposal.get("budget_price", 0),
            "value_price": proposal.get("value_price", 0),
            "premium_price": proposal.get("premium_price", 0),
        }
        
        # Call AI to revise the itinerary
        print(f"[Revise] AI revising itinerary for '{dest}': {request.message}", flush=True)
        revised = await asyncio.to_thread(
            revise_itinerary,
            current_days_json=current_days,
            client_message=request.message,
            destination=dest,
            duration_days=duration,
            current_prices=current_prices,
        )
        
        if not revised or "days" not in revised:
            # AI couldn't revise — just acknowledge
            supabase.table("ai_itineraries").update({
                "client_message": request.message
            }).eq("id", request.itinerary_id).execute()
            return {
                "success": True,
                "revised": False,
                "final_output": "I've noted your request. Our travel consultant will review and update your proposal shortly."
            }
        
        # Save revised itinerary to DB
        new_days = revised["days"]
        summary = revised.get("summary", "Itinerary updated based on your feedback.")
        new_prices = revised.get("prices", {})
        revision_count = (proposal.get("revision_count") or 0) + 1
        
        update_payload = {
            "days_json": json.dumps(new_days),
            "status": "revised",
            "client_message": request.message,
            "revision_count": revision_count,
            "updated_at": datetime.utcnow().isoformat(),
        }
        
        if new_prices:
            update_payload["budget_price"] = new_prices.get("budget_price", current_prices["budget_price"])
            update_payload["value_price"] = new_prices.get("value_price", current_prices["value_price"])
            update_payload["premium_price"] = new_prices.get("premium_price", current_prices["premium_price"])
        
        supabase.table("ai_itineraries").update(update_payload).eq("id", request.itinerary_id).execute()
        
        _log_activity(lead_id, "revision_applied", f"AI revised itinerary: {summary}", itinerary_id=request.itinerary_id)
        print(f"[Revise] Successfully revised. Summary: {summary}", flush=True)
        
        return {
            "success": True,
            "revised": True,
            "days_json": new_days,
            "prices": update_payload, # Return the potentially updated prices
            "final_output": f"✨ {summary}",
        }
    except Exception as e:
        print(f"[Revise] Error: {e}", flush=True)
        return {"success": False, "final_output": str(e)}

@router.get("/proposal/{itinerary_id}/pdf")
async def download_pdf(itinerary_id: str):
    """Generates a PDF of the itinerary."""
    try:
        res = supabase.table("ai_itineraries").select("*").eq("id", itinerary_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Itinerary not found")
            
        proposal = res.data[0]
        dest = proposal.get("destination", "Unknown Destination")
        days_json = proposal.get("days_json", "[]")
        
        # Build PDF
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter
        
        c.setFillColor(HexColor("#4F46E5"))
        c.setFont("Helvetica-Bold", 24)
        c.drawString(50, height - 80, f"KLAR Travel Proposal: {dest}")
        
        c.setFillColor(HexColor("#64748B"))
        c.setFont("Helvetica", 12)
        c.drawString(50, height - 105, f"Prepared by Klar AI Agent v5")
        
        c.setStrokeColor(HexColor("#E2E8F0"))
        c.line(50, height - 120, width - 50, height - 120)
        
        y = height - 160
        c.setFillColor(HexColor("#0F172A"))
        c.setFont("Helvetica", 10)
        
        if isinstance(days_json, str):
            try:
                days = json.loads(days_json)
            except:
                days = []
        else:
            days = days_json
            
        for day in days:
            if y < 100:
                c.showPage()
                y = height - 80
                
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(HexColor("#4F46E5"))
            c.drawString(50, y, f"Day {day.get('day', '?')}: {day.get('title', 'Activity')}")
            y -= 25
            
            c.setFont("Helvetica", 11)
            c.setFillColor(HexColor("#334155"))
            for act in day.get("activities", []):
                if y < 50:
                    c.showPage()
                    y = height - 80
                    c.setFont("Helvetica", 11)
                    c.setFillColor(HexColor("#334155"))
                
                time_str = act.get("time", "")
                desc = act.get("activity", "")
                c.drawString(70, y, f"• {time_str} - {desc}")
                y -= 20
            
            y -= 15
            
        c.save()
        buffer.seek(0)
        
        headers = {
            'Content-Disposition': f'attachment; filename="Klar_Proposal_{dest}.pdf"'
        }
        return Response(content=buffer.getvalue(), media_type="application/pdf", headers=headers)
        
    except Exception as e:
        print(f"[PDF Gen Error] {e}")
        raise HTTPException(status_code=500, detail=str(e))
