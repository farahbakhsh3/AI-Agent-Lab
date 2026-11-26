
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"
WORKSPACE_DIR = BASE_DIR / "workspace"
CONFIG_DIR = BASE_DIR / "config"

DATABASE_PATH = DATA_DIR / "ai_agent_lab.db"

APP_NAME = "AI Agent Lab"
APP_VERSION = "0.1.0"
DEBUG = True

# External API calls are disabled by default.
API_ENABLED = False

# No local language model will be used.
LOCAL_LLM_ENABLED = False
