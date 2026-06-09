# main.py — KLAR AI Service v4 (Clean)
# Only 9 endpoints needed

import sys
import io
# Fix Windows console encoding — prevents emoji/unicode crash in print()
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn
from config import config

from routers import (
    email_draft,
    agent_hub,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("KLAR Autonomous AI Agent v5 starting...")
    missing = []
    if not config.GROQ_API_KEY:   missing.append("GROQ_API_KEY")
    if not config.SUPABASE_URL:   missing.append("SUPABASE_URL")
    if missing:
        print(f"Warning: Missing: {', '.join(missing)}")
    else:
        print("All systems green - Agent ready")
    yield
    print("Shutting down...")

app = FastAPI(
    title="KLAR Autonomous AI Agent",
    description="The centralized brain for KLAR CRM — Live Flights, Hotels, and Interactive Proposals.",
    version="5.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers (Standardized with /api/v1)
app.include_router(email_draft.router, prefix="/api/v1")
app.include_router(agent_hub.router, prefix="/api/v1")

@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "KLAR Autonomous AI Agent",
        "version": "5.0.0",
        "status": "active",
        "mission": "Automate trip proposals and lead closure",
        "endpoints": {
            "trigger_agent":         "POST /api/v1/agent/trigger",
            "agent_status":          "GET  /api/v1/agent/status/{id}",
            "draft_email":           "POST /ai/v1/draft-email",
            "docs":                  "GET  /docs",
        }
    }

@app.get("/health", tags=["Health"])
async def health():
    checks = {
        "groq":     bool(config.GROQ_API_KEY),
        "supabase": bool(config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY),
    }
    all_ok = all(checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 206,
        content={"status": "healthy" if all_ok else "partial", "checks": checks}
    )

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=config.PORT, reload=True)
