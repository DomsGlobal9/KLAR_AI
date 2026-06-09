# config.py — Central configuration for KLAR AI Service

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # AI APIs
    GROQ_API_KEY:        str = os.getenv("GROQ_API_KEY", "")
    GEMINI_API_KEY:      str = os.getenv("GEMINI_API_KEY", "")
    HUGGINGFACE_API_KEY: str = os.getenv("HUGGINGFACE_API_KEY", "")

    # Supabase
    SUPABASE_URL:         str = os.getenv("SUPABASE_URL", "")
    SUPABASE_SERVICE_KEY: str = os.getenv("SUPABASE_SERVICE_KEY", "")

    # Server
    PORT:            int  = int(os.getenv("PORT", 8000))
    ALLOWED_ORIGINS: list = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173"
    ).split(",")

    # Groq Models
    GROQ_MODEL_FAST  = "llama-3.1-8b-instant"
    GROQ_MODEL_SMART = "llama-3.3-70b-versatile"

    # Gemini Model
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # ML Model path
    LEAD_SCORER_MODEL_PATH: str = "services/ml/lead_scorer_model.joblib"

config = Config()
