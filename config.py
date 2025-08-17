import os
from pathlib import Path

# API Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Paths
BASE_DIR = Path(__file__).parent
AUDIO_DIR = BASE_DIR / "downloads"
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"
EXPORTS_DIR = BASE_DIR / "exports"

# Create directories if they don't exist
AUDIO_DIR.mkdir(exist_ok=True)
TRANSCRIPTS_DIR.mkdir(exist_ok=True)
EXPORTS_DIR.mkdir(exist_ok=True)

# Whisper Configuration
WHISPER_MODEL = "medium"  # Good balance for 16GB RAM

# App Configuration
FASTAPI_HOST = "127.0.0.1"
FASTAPI_PORT = 8000
STREAMLIT_PORT = 8501