import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class Config:
    discord_token: str
    ai_system: str
    system_prompt: str
    backends: Dict[str, Any]
    secrets: Dict[str, Any]
    # Rate limiting / backpressure defaults
    max_concurrent_global: int = 0
    backpressure: Dict[str, Any] = None
    max_concurrent_per_user: int = 1
    max_queue_per_user: int = 1

    def get_backend_cfg(self, name: str) -> Dict[str, Any]:
        return self.backends.get(name, {})

    def get_backend_secrets(self, name: str) -> Dict[str, Any]:
        # secrets may nest backend keys under 'backends'
        s = self.secrets.get("backends") or {}
        return s.get(name, {})


def load_config(config_path: str = "config.json", secrets_path: str = "secrets.json") -> Config:
    p_cfg = Path(config_path)
    if not p_cfg.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}. Copy config.json.example and fill values.")

    p_sec = Path(secrets_path)
    if not p_sec.exists():
        raise FileNotFoundError(f"Secrets file not found: {secrets_path}. Copy secrets.json.example to {secrets_path} and fill values.")

    cfg_data = json.loads(p_cfg.read_text())
    sec_data = json.loads(p_sec.read_text())

    # Validate top-level fields
    ai_system = cfg_data.get("aiSystem", "openwebui")
    if "backends" not in cfg_data or not isinstance(cfg_data["backends"], dict):
        raise ValueError("config.json must contain a 'backends' mapping with backend configurations")

    if ai_system not in cfg_data["backends"]:
        raise ValueError(f"aiSystem '{ai_system}' not found in config backends")

    # discord token must exist in secrets
    discord_token = sec_data.get("discordToken")
    if not discord_token:
        raise ValueError("Missing discordToken in secrets.json")

    # Logging moved to CLI args; keep no-op defaults here
    log_file = None
    log_level = None
    max_concurrent_global = cfg_data.get("max_concurrent_global", 0)
    backpressure = cfg_data.get("backpressure", {})
    max_concurrent_per_user = cfg_data.get("max_concurrent_per_user", 1)
    max_queue_per_user = cfg_data.get("max_queue_per_user", 1)
    # systemPrompt may be provided in config.json; default to empty string
    system_prompt = cfg_data.get("systemPrompt", "")

    return Config(
        discord_token=discord_token,
        ai_system=ai_system,
        system_prompt=system_prompt,
        backends=cfg_data.get("backends", {}),
        secrets=sec_data,
        max_concurrent_global=max_concurrent_global,
        backpressure=backpressure,
        max_concurrent_per_user=max_concurrent_per_user,
        max_queue_per_user=max_queue_per_user,
    )
