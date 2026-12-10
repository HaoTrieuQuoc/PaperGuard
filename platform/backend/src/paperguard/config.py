"""Platform settings, in order of precedence (highest first):

1. real environment variables PAPERGUARD_* (see .env.example)
2. platform/backend/.env               (git-ignored, KEY=VALUE lines; never overrides a real variable)
3. configs/secrets.yaml                (git-ignored, older way to keep API keys; still read)
4. configs/platform.yaml               (committed defaults, no secrets)
"""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]          # the platform/backend/ folder

# env variable -> (section or None for top level, key)
ENV = {
    "PAPERGUARD_DATA_DIR": (None, "data_dir"),
    "PAPERGUARD_HOST": ("server", "host"),
    "PAPERGUARD_PORT": ("server", "port"),
    "PAPERGUARD_LAYOUT_BACKEND": ("layout", "backend"),
    "PAPERGUARD_LAYOUT_URL": ("layout", "remote_url"),
    "PAPERGUARD_CHECKPOINT": ("layout", "checkpoint"),
    "PAPERGUARD_DEVICE": ("layout", "device"),
    "PAPERGUARD_REFS_ONLINE": ("references", "online"),
    "PAPERGUARD_CONTACT_EMAIL": ("references", "contact_email"),
    "PAPERGUARD_OPENALEX_KEY": ("references", "openalex_api_key"),
    "PAPERGUARD_S2_KEY": ("references", "semantic_scholar_api_key"),
    "PAPERGUARD_MEMORY_BACKEND": ("memory", "backend"),
    "PAPERGUARD_MEMORY_URL": ("memory", "remote_url"),
    "PAPERGUARD_MEMORY_API_KEY": ("memory", "api_key"),
    "PAPERGUARD_MEMORY_LLM_API_KEY": ("memory", "llm_api_key"),
    "PAPERGUARD_MEMORY_LLM_MODEL": ("memory", "llm_model"),
    "PAPERGUARD_MEMORY_LLM_PROVIDER": ("memory", "llm_provider"),
    "PAPERGUARD_MEMORY_LLM_FALLBACK_PROVIDER": ("memory", "llm_fallback_provider"),
    "PAPERGUARD_MEMORY_LLM_FALLBACK_MODEL": ("memory", "llm_fallback_model"),
    "PAPERGUARD_GEMINI_API_KEY": ("memory", "gemini_api_key"),
    "PAPERGUARD_OPENROUTER_API_KEY": ("memory", "openrouter_api_key"),
    "PAPERGUARD_MEMORY_LLM_CHAIN": ("memory", "llm_chain"),
    "PAPERGUARD_GEMINI_API_KEYS": ("memory", "gemini_api_keys"),
    "PAPERGUARD_OPENROUTER_API_KEYS": ("memory", "openrouter_api_keys"),
    "PAPERGUARD_MEMORY_LLM_API_KEYS": ("memory", "llm_api_keys"),
    "PAPERGUARD_MEMORY_LLM_BUDGET_SECONDS": ("memory", "llm_budget_seconds"),
    "PAPERGUARD_OPENROUTER_MAX_TOKENS": ("memory", "openrouter_max_tokens"),
    "PAPERGUARD_OPENROUTER_REASONING_EFFORT": ("memory", "openrouter_reasoning_effort"),
    "PAPERGUARD_MEMORY_DEVICE": ("memory", "device"),
    "PAPERGUARD_MEMORY_SEMANTIC_THRESHOLD": ("memory", "semantic_threshold"),
}


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """KEY=VALUE lines into os.environ (comments with #, optional quotes). Real variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def load_settings(path: str | Path | None = None) -> dict:
    load_dotenv()
    path = Path(path or os.environ.get("PAPERGUARD_CONFIG") or ROOT / "configs" / "platform.yaml")
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    secrets = ROOT / "configs" / "secrets.yaml"
    if secrets.exists():
        for section, values in (yaml.safe_load(secrets.read_text(encoding="utf-8")) or {}).items():
            cfg.setdefault(section, {}).update(values or {})
    for env, (section, key) in ENV.items():
        v = os.environ.get(env)
        if v:
            (cfg.setdefault(section, {}) if section else cfg)[key] = v
    srv, lay, refs = cfg.setdefault("server", {}), cfg.setdefault("layout", {}), cfg.setdefault("references", {})
    srv["port"] = int(srv.get("port", 8000))
    if isinstance(refs.get("online", True), str):
        refs["online"] = refs["online"].lower() in ("1", "true", "yes")
    refs.setdefault("online", True)
    for key in ("data_dir", "templates_dir"):
        cfg[key] = str((ROOT / cfg[key]).resolve()) if not Path(cfg[key]).is_absolute() else cfg[key]
    if lay.get("checkpoint") and not Path(lay["checkpoint"]).is_absolute():
        lay["checkpoint"] = str((ROOT / lay["checkpoint"]).resolve())
    refs["cache_dir"] = str((ROOT / refs.get("cache_dir", "data/refcache")).resolve())
    mem = cfg.setdefault("memory", {})
    mem_dir = mem.get("dir", "data/memory")
    mem["dir"] = str((ROOT / mem_dir).resolve()) if not Path(mem_dir).is_absolute() else mem_dir
    return cfg
