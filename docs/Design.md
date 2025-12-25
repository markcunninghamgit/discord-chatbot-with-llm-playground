Build a Discord Python bot that sends user messages to a configurable AI backend (OpenWebUI, Ollama, etc.) and returns the model’s response back to Discord.

Requirements & constraints:
- Language: Python 3
- Use discord.py
- Use asyncio and async HTTP requests
- Backends should expose an OpenAI-compatible /v1/chat/completions API (OpenWebUI) or an equivalent endpoint (Ollama). The bot supports multiple backends.
- use venv (one is already created but any interactions/running should make sure we've activated venv first)


Bot behavior:
- Respond only when:
	- The bot is mentioned (@BotName)
 - Strip the mention or command prefix before sending the message to the configured AI backend
- Preserve per-channel conversation history using an in-memory dictionary for now

Configuration:
- Load configuration from `config.json` using a top-level `aiSystem` selector and per-backend `backends` mapping (see example below).
- Split shareable config (`config.json`) from secrets (`secrets.json`).




API behavior:
 - Send requests to backends that support the OpenAI chat completion format:
	- model
	- messages (system + conversation history + user message)
- Return the assistant’s reply back to Discord
- Log errors to console logging (no alert, no blocking calls). Remember we're using asyncio so print won't work
- support different logging levels which should support full logging of all requests/responses and logic into the log file relevant in config.json

Code quality expectations:
- Clear separation of concerns:
	- Discord bot logic
	- AI backend client (e.g. OpenWebUI/OpenAI-compatible)
	- Configuration loading
- Use meaningful variable and function names
- No hardcoded secrets
- Structure the code so it can later be extended with:
	- Tool control
	- Knowledge base selection
	- Per-user or per-channel personas

Generate:
1) Suggested project file structure
2) Example config.json
3) Main bot entry file
4) AI backend client module(s)
5) .gitignore 

Suggested project file structure (updated)
---------------------------------------

Current root layout (keeps root small and share-safe):

 - `run_bot.sh` — root helper to activate `.venv` (if present) and start the bot (`python -m src.cli`).
- `run_tests.sh` — root helper to activate `.venv`, install test deps from `deps/`, and run tests.
- `config.json.example` — non-secret config (shareable)
- `secrets.json.example` — secrets template (NOT committed)
- `.gitignore`
- `src/` — application code
- `tests/` — unit/integration tests
- `docs/` — documentation (`README.md`, `Design.md`)
- `deps/` — pip requirement files (`requirements.txt`, `dev-requirements.txt`)

Top-level `src/` layout (small focused modules):

- `src/__init__.py`
- `src/config.py`           — load/validate/merge `config.json` + `secrets.json` only
 - `src/ai/`                — AI backend implementations (e.g. `openwebui`, `ollama`)
 - `src/ai/openwebui_client.py` — async HTTP client for OpenWebUI (aiohttp)
 - `src/cli.py`             — minimal entrypoint CLI that wires components and starts the bot
 - `src/cli.py`              — minimal entrypoint CLI that wires components and starts the bot
 - `src/bot.py`              — legacy/alternate entry (kept for compatibility); prefer `src/cli.py`
- `src/handlers/`           — optional message handlers and routing logic
- `src/services/`           — optional orchestration (history, personas)
- `src/utils/`              — utilities (logging setup, helpers)

Tests and local automation
 - `tests/` contains unit tests and fixtures (`test_config.py`, `test_openwebui_client.py`, `conftest.py`). Tests mock network calls and use temporary config files.
- `deps/requirements.txt` contains runtime deps; `deps/dev-requirements.txt` contains test/dev deps. This keeps the root clean while keeping install paths explicit.
- `run_tests.sh` installs `deps/requirements.txt` and `deps/dev-requirements.txt` (if present) into the active venv, then runs `pytest`.

Secrets policy
- `secrets.json` (local copy) is git-ignored. Commit only `secrets.json.example`.

Why this layout
- Root stays minimal and safe for screen sharing.
- Docs live under `docs/` making them easy to open and edit without exposing secrets.
- `deps/` groups dependency manifests and keeps the root uncluttered.
- Modules are small and focused so responsibilities are easy to test and extend.

Next steps (suggested)
- Add `src/services/history.py` if history management grows beyond a few lines.
- Expand tests to cover error paths, timeouts, and logging behavior.
- Optional: add a lightweight local `Makefile` or `justfile` to centralize common commands.

Multiple AI backends (configurable)
----------------------------------

Make the AI backend selectable via configuration so the same bot code can target either OpenWebUI (recommended) or Ollama directly. Add an `aiSystem` key to `config.json` (non-secret) and put any backend-specific secrets or endpoints in `secrets.json`.

Suggested config additions (`config.json` / `config.json.example`):

```json
{
	"aiSystem": "openwebui", // or "ollama" (top-level selector)    


	"backends": {
		"openwebui": {
			"baseUrl": "http://localhost:3000",
			"model": "qwen2.5:14b"
		},
		"ollama": {
			"endpoint": "http://localhost:11434",
			"model": "qwen2.5:14b"
		}
	}
}
```

Suggested secrets additions (`secrets.json.example`) — nested per-backend:

```json
{
	"discordToken": "YOUR_DISCORD_BOT_TOKEN",
	"backends": {
		"openwebui": { "apiKey": "YOUR_OPENWEBUI_API_KEY" },
		"ollama": { "apiKey": "OPTIONAL_OLLAMA_KEY" }
	}
}
```

Behavioral notes
 - When `aiSystem` is `openwebui`, the bot uses the OpenWebUI-compatible `/v1/chat/completions` API (model + messages). Use `backends.openwebui.baseUrl` and `secrets.backends.openwebui.apiKey` at runtime; the model to request is `backends.openwebui.model` (default `qwen2.5:14b`).
 - When `aiSystem` is `ollama`, the bot should instantiate an `OllamaClient` and call the configured Ollama endpoint (`backends.ollama.endpoint`) using `secrets.backends.ollama.apiKey` if required; the model to request is `backends.ollama.model` (default `qwen2.5:14b`).
 - Default and recommended value is `openwebui` so the OpenWebUI path remains well-supported, but the layout and code are backend-agnostic.

Security and policy
- Keep any real API keys or private endpoints in `secrets.json` (git-ignored). Do not log full secrets; redact keys in any debug dumps.

Rate Limiting & Concurrency
--------------------------------

Design notes and recommended defaults for protecting the bot and backends from abuse or overload:

- **Per-backend concurrent connections:** expose a config key `backends.<name>.max_concurrent` (integer). Default for `ollama` should be `1` to avoid overloading a local Ollama instance.
- **Global concurrent limit:** add `max_concurrent_global` to `config.json` to cap total outstanding backend requests across all backends.
- **Request queueing policy:** provide a configurable `backpressure.policy` value with options:
	- `queue` — place requests into a bounded FIFO queue (default), with a configurable `queue_size` per-backend.
	- `reject` — immediately reject requests when limits are reached and respond to the user with a polite retry message.
	- `discard_oldest` — drop the oldest queued task to make room for a new one (useful for short-lived chat sessions).
- **Per-user concurrency / queueing:** enforce `max_concurrent_per_user` and `max_queue_per_user` (suggest default `1` concurrent, `1` queued). This prevents a single user from monopolizing the queue.
- **Per-channel serialization (optional):** offer a `serialize_per_channel` boolean to force single-threaded conversation handling per channel to maintain conversational order.
- **Queue timeouts:** queued requests should have a `queue_timeout_seconds` (e.g., 30s); if a request times out before starting, notify the user and optionally requeue depending on policy.
- **Request timeouts & cancelation:** enforce a `request_timeout_seconds` (e.g., 30s) for backend calls and cancel tasks that exceed it; surface a friendly message to the user.
- **Drop-in messages to users:** when rejecting or queueing, send an explanatory message such as:
	- "I'm a bit busy right now — your request is queued (position #N)."
	- "I'm busy — please try again in a minute."
- **Implementation hints:** use an `asyncio.Semaphore` per-backend (and a global semaphore) to limit concurrency, and an `asyncio.Queue` for the bounded queue. Track per-user counters and queue entries in-memory (or Redis for multi-process deployments).
- **Metrics & monitoring:** emit metrics for `requests_total`, `requests_rejected`, `queue_depth`, `avg_latency`, and `tokens_used` so you can alert on saturation.
- **Admin overrides:** allow admin roles to have higher quotas via `secrets.json` or an admin mapping in `config.json` (auditable and limited by default).
- **Config example (snippet):**

```json
{
	"max_concurrent_global": 4,
	"backpressure": { "policy": "queue", "queue_timeout_seconds": 30 },
	"backends": {
		"ollama": { "endpoint": "http://localhost:11434", "model": "qwen2.5:14b", "max_concurrent": 1, "queue_size": 8 },
		"openwebui": { "baseUrl": "http://localhost:3000", "model": "qwen2.5:14b", "max_concurrent": 2, "queue_size": 16 }
	},
	"max_concurrent_per_user": 1,
	"max_queue_per_user": 1
}
```

These controls let the operator tune safety vs responsiveness depending on hosting, cost, and user expectations.

Implementation guidance (for later changes)
 - Add a thin `ai/` package with a common interface, e.g. `AIClient.create_chat_completion(model, messages)`, and provide `ai.openwebui.OpenWebUIClient` and `ai.ollama.OllamaClient` implementations. Each implementation should accept the specific backend config and secret subset (e.g., `backends.openwebui`, `backends.ollama`).
 - The top-level wiring (`src/cli.py`) should read `cfg.aiSystem` and instantiate the correct client class by passing the merged `backends[aiSystem]` config and `secrets["backends"][aiSystem]` secrets.
 - Keep tests for each client isolated and mock HTTP calls accordingly. Add tests that verify the config/secrets merge and client selection behavior.

