"""
Configuration settings for GenAI Windows Patch Analyzer
"""
import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
PROMPTS_DIR = BASE_DIR / "prompts"

# Ensure directories exist
OUTPUT_DIR.mkdir(exist_ok=True)

# Ollama Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))

# File paths
INFRASTRUCTURE_FILE = DATA_DIR / "infrastructure.json"
ERROR_CODES_FILE = DATA_DIR / "error_codes.json"
SCENARIOS_FILE = DATA_DIR / "scenarios.json"

# Analysis settings
MAX_PATCH_HISTORY_DAYS = 90
CRITICAL_CVSS_THRESHOLD = 7.0
RTO_TARGET_HOURS = 24

# Streamlit settings
APP_TITLE = "🔧 GenAI Windows Patch Analyzer"
APP_ICON = "🛡️"
CHAT_HISTORY_LIMIT = 50