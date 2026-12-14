"""
config.py

Central configuration for AutoResearch AI. Loads environment variables
once and exposes typed constants used across every module. No other
file should call os.getenv() directly - import from here instead.

Provider architecture (new in this rebuild):
Instead of one generic "try providers in priority order" pool, each
pipeline TASK has its own default provider, matched to what that
provider is actually good at:

    repo_analysis  -> Groq        (fast, cheap - good for quick summarisation)
    content        -> OpenRouter  (access to strong writing-quality models)
    diagram        -> Hugging Face (used to decide diagram content/structure)

NVIDIA and Google AI Studio (Gemini) are not tied to a specific task -
they are the shared fallback pool used by ANY task if its primary
provider fails. This mapping is deliberately declared here as data
(TASK_DEFAULT_PROVIDER / FALLBACK_PROVIDERS), not hardcoded in
llm_client.py, so it can be reconfigured via .env without touching code.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")


def _get_int(name: str, default: int) -> int:
    val = os.getenv(name)
    try:
        return int(val) if val else default
    except ValueError:
        return default


def _get_list(name: str, default: list[str]) -> list[str]:
    val = os.getenv(name)
    if not val:
        return default
    return [p.strip().lower() for p in val.split(",") if p.strip()]


# ------------------------------------------------------------------
# Directories
# ------------------------------------------------------------------
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "./outputs")).resolve()
TEMP_DIR = Path(os.getenv("TEMP_DIR", "./temp_repo")).resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------
# LLM provider configuration
# ------------------------------------------------------------------
# Optional global pin: if set to a specific provider name, EVERY task
# uses only that provider (no task routing, no fallback). Useful if you
# only have one API key. Default "auto" enables task-based routing below.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()

LLM_MAX_RETRIES = _get_int("LLM_MAX_RETRIES", 3)
LLM_TIMEOUT_SECONDS = _get_int("LLM_TIMEOUT_SECONDS", 60)

PROVIDER_CONFIGS = {
    "groq": {
        "api_key": os.getenv("GROQ_API_KEY", "").strip(),
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip(),
    },
    "openrouter": {
        "api_key": os.getenv("OPENROUTER_API_KEY", "").strip(),
        "model": os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct").strip(),
        "base_url": os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip(),
    },
    "huggingface": {
        "api_key": os.getenv("HUGGINGFACE_API_KEY", "").strip(),
        "model": os.getenv("HUGGINGFACE_MODEL", "meta-llama/Llama-3.1-8B-Instruct").strip(),
        "base_url": os.getenv("HUGGINGFACE_BASE_URL", "https://router.huggingface.co/v1").strip(),
    },
    "nvidia": {
        "api_key": os.getenv("NVIDIA_API_KEY", "").strip(),
        "model": os.getenv("NVIDIA_MODEL", "openai/gpt-oss-20b").strip(),
        "base_url": os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").strip(),
    },
    "gemini": {
        "api_key": os.getenv("GEMINI_API_KEY", "").strip(),
        "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip(),
    },
}

# Providers that speak the OpenAI chat-completions wire format (just a
# different base_url + key each). Groq and Gemini use their own SDKs
# and are handled by dedicated provider classes instead.
OPENAI_COMPATIBLE_PROVIDERS = {"openrouter", "huggingface", "nvidia"}


def configured_providers() -> list[str]:
    """Return provider names that currently have an API key set."""
    return [name for name, cfg in PROVIDER_CONFIGS.items() if cfg.get("api_key")]


# Which provider each task tries FIRST. Overridable via .env, e.g.
# TASK_PROVIDER_CONTENT=nvidia to switch the content task's primary
# provider without touching code.
TASK_DEFAULT_PROVIDER = {
    "repo_analysis": os.getenv("TASK_PROVIDER_REPO_ANALYSIS", "groq").strip().lower(),
    "content": os.getenv("TASK_PROVIDER_CONTENT", "openrouter").strip().lower(),
    "diagram": os.getenv("TASK_PROVIDER_DIAGRAM", "huggingface").strip().lower(),
}

# Shared fallback pool, tried in this order, for ANY task whose primary
# provider fails (or isn't configured at all).
FALLBACK_PROVIDERS = _get_list("FALLBACK_PROVIDER_PRIORITY", ["nvidia", "gemini"])

SUPPORTED_TASKS = list(TASK_DEFAULT_PROVIDER.keys())

# ------------------------------------------------------------------
# GitHub
# ------------------------------------------------------------------
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()

# ------------------------------------------------------------------
# Paper generation constants
# ------------------------------------------------------------------
SUPPORTED_JOURNALS = ["IEEE", "Springer", "Elsevier", "ACM"]
SUPPORTED_PAGE_LENGTHS = [4, 6, 8, 10, 12, 15]

ALL_SECTIONS = [
    "Abstract", "Keywords", "Introduction", "Literature Review", "Research Gap",
    "Objectives", "Proposed Methodology", "System Architecture", "Implementation",
    "Mathematical Model", "Results and Discussion", "Conclusion", "Future Scope",
    "References", "Acknowledgement",
]
OPTIONAL_SECTIONS = ["Viva Questions"]
