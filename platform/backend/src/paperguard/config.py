"""Platform settings: configs/platform.yaml, overridable with PAPERGUARD_* environment variables."""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]          # the platform/backend/ folder


def load_settings(path: str | Path | None = None) -> dict:
    path = Path(path or os.environ.get("PAPERGUARD_CONFIG", ROOT / "configs" / "platform.yaml"))
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    secrets = ROOT / "configs" / "secrets.yaml"         # local only (git-ignored): API keys, contact e-mail
    if secrets.exists():
        for section, values in (yaml.safe_load(secrets.read_text(encoding="utf-8")) or {}).items():
            cfg.setdefault(section, {}).update(values or {})
    lay = cfg.setdefault("layout", {})
    for key, env in (("backend", "PAPERGUARD_LAYOUT_BACKEND"), ("remote_url", "PAPERGUARD_LAYOUT_URL"),
                     ("checkpoint", "PAPERGUARD_CHECKPOINT"), ("device", "PAPERGUARD_DEVICE")):
        if os.environ.get(env):
            lay[key] = os.environ[env]
    for key in ("data_dir", "templates_dir"):
        cfg[key] = str((ROOT / cfg[key]).resolve()) if not Path(cfg[key]).is_absolute() else cfg[key]
    if lay.get("checkpoint") and not Path(lay["checkpoint"]).is_absolute():
        lay["checkpoint"] = str((ROOT / lay["checkpoint"]).resolve())
    refs = cfg.setdefault("references", {})
    refs.setdefault("online", True)
    if os.environ.get("PAPERGUARD_REFS_ONLINE"):
        refs["online"] = os.environ["PAPERGUARD_REFS_ONLINE"].lower() in ("1", "true", "yes")
    if os.environ.get("PAPERGUARD_CONTACT_EMAIL"):
        refs["contact_email"] = os.environ["PAPERGUARD_CONTACT_EMAIL"]
    if os.environ.get("PAPERGUARD_OPENALEX_KEY"):           # keeps the key out of the committed config file
        refs["openalex_api_key"] = os.environ["PAPERGUARD_OPENALEX_KEY"]
    refs["cache_dir"] = str((ROOT / refs.get("cache_dir", "data/refcache")).resolve())
    return cfg
