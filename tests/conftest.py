import json
import sys
from pathlib import Path

# Ensure project root is on sys.path so tests can import `src` package
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest


@pytest.fixture
def tmp_config_files(tmp_path):
    cfg = {
        "aiSystem": "openwebui",
        "backends": {
            "openwebui": {
                "baseUrl": "http://localhost:3000",
                "model": "test-model",
            }
        },
        "systemPrompt": "You are a helpful assistant.",
    }
    sec = {
        "discordToken": "TEST_TOKEN",
        "backends": {"openwebui": {"apiKey": "TEST_KEY"}},
    }

    cfg_path = tmp_path / "config.json"
    sec_path = tmp_path / "secrets.json"
    cfg_path.write_text(json.dumps(cfg))
    sec_path.write_text(json.dumps(sec))

    return str(cfg_path), str(sec_path)
