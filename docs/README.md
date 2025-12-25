# Discord -> AI backend bridge

Minimal Discord bot that forwards user messages (when the bot is mentioned) to a configurable AI backend (OpenWebUI, Ollama, etc.) and returns the model response back to Discord.

Setup

1. Create and activate a virtualenv (a venv already exists in the workspace, ensure it's activated):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Copy `config.json.example` to `config.json` and `secrets.json.example` to `secrets.json`, then fill in values. Keep `secrets.json` out of version control.

Local automation
----------------

Two helper scripts live in the project root to keep the root clean and make local automation simple:

 - `run_bot.sh` — activates `.venv` if present and runs the bot (`python -m src.cli`).
 - `run_tests.sh` — activates `.venv`, installs `dev-requirements.txt` if present, and runs `pytest`.

Example usage:

```bash
# create venv and install deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# run bot
./run_bot.sh

# run tests (installs dev requirements automatically)
./run_tests.sh
```


3. Run the bot:

```bash
python -m src.cli
```

Files created
- `config.json.example` - example configuration
- `src/config.py` - config loader
 - `src/ai/openwebui_client.py` - async client for OpenWebUI (now under `src/ai`)
 - `src/cli.py` - main Discord bot entry

Notes
- Bot responds only when mentioned.
- Conversation history is stored per-channel in-memory.
- Logging is configured via CLI args: `--log-file` and `--log-level`.
