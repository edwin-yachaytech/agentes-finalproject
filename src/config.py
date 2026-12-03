"""Central configuration: models, inference profiles per node, paths and limits.

Every value can be overridden with an environment variable so that the
experiments (E1-E3) and the oral-defence "live change" (e.g. swap the model)
only need one line.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BOOK_DIR = DATA_DIR / "book"
NOTES_DIR = DATA_DIR / "notes"
EXERCISES_FILE = DATA_DIR / "exercises.json"
CHROMA_DIR = DATA_DIR / "chroma"

# --- Open-weight models served by Ollama (R10) -----------------------------
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
SMALL_MODEL = os.getenv("PYTUTOR_SMALL_MODEL", "qwen2.5:3b")   # routing, redirects
LARGE_MODEL = os.getenv("PYTUTOR_LARGE_MODEL", "qwen2.5:7b")   # generation
EMBED_MODEL = os.getenv("PYTUTOR_EMBED_MODEL", "bge-m3")       # multilingual embeddings

# --- Inference profiles (R11) ------------------------------------------------
# deterministic: classification and JSON hints must be stable and parseable.
# balanced:      explanations need fluent text but must stay grounded.
# creative:      exercise presentation benefits from variety between runs.
PROFILES = {
    "deterministic": {"temperature": 0.1, "top_p": 0.9, "top_k": 20},
    "balanced": {"temperature": 0.6, "top_p": 0.9, "top_k": 40},
    "creative": {"temperature": 0.9, "top_p": 0.95, "top_k": 100},
}

# node name -> (model, profile)
NODE_CONFIG = {
    "router": (SMALL_MODEL, "deterministic"),
    "explain": (LARGE_MODEL, "balanced"),
    "exercise": (LARGE_MODEL, "creative"),
    "hint": (LARGE_MODEL, "deterministic"),
    "off_topic": (SMALL_MODEL, "balanced"),
}

# Router prompting strategy used by the agent: "zero_shot", "few_shot" or "cot" (E2)
ROUTER_STRATEGY = os.getenv("PYTUTOR_ROUTER_STRATEGY", "few_shot")

# Check loop (R7): how many times a failed answer is regenerated (E3 sets 0)
MAX_RETRIES = int(os.getenv("PYTUTOR_MAX_RETRIES", "2"))

# Conversation buffer memory (R6): number of previous messages sent to prompts
HISTORY_WINDOW = 6

# Retrieval (R12): chunks retrieved from each source
TOP_K_BOOK = 3
TOP_K_NOTES = 2

# --- Code sandbox (security decision, see tools.py) -------------------------
SANDBOX_TIMEOUT_S = 5
SANDBOX_MEMORY_MB = 256

TOPICS = ["conditionals", "loops", "functions", "lists_dicts", "recursion", "classes"]
