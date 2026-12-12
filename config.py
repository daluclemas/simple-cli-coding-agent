"""Settings for the local Dalu agent."""
import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
WORKSPACE = PROJECT_DIR / "workspace"
MODEL = os.environ.get("DALU_MODEL", "gemma3:1b")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MAX_STEPS = 12
MAX_FILE_BYTES = 8000
MAX_WRITE_BYTES = 8000
MAX_TOOL_OUTPUT = 3500
CONTEXT_WINDOW = 3072
