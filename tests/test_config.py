import os
import json
from pathlib import Path

from src.config import load_config


def test_load_config_merges(tmp_config_files):
    cfg_path, sec_path = tmp_config_files
    cfg = load_config(cfg_path, sec_path)

    assert cfg.discord_token == "TEST_TOKEN"
    assert cfg.get_backend_secrets("openwebui").get("apiKey") == "TEST_KEY"
    assert cfg.get_backend_cfg("openwebui").get("model") == "test-model"


def test_missing_files(tmp_path):
    # missing config
    sec = tmp_path / "secrets.json"
    sec.write_text(json.dumps({"discordToken": "T", "backends": {"openwebui": {"apiKey": "K"}}}))

    missing = tmp_path / "config.json"
    try:
        load_config(str(missing), str(sec))
        assert False, "Expected FileNotFoundError"
    except FileNotFoundError:
        pass
