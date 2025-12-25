"""Minimal entrypoint CLI that wires config, logging and starts the bot.
"""
import argparse
import asyncio

import aiohttp
import discord

from .config import load_config
from .ai.openwebui_client import OpenWebUIClient
from .discord_bot import DiscordAIBridge
from .utils.logging_setup import setup_logging


def parse_args():
    p = argparse.ArgumentParser(description="Discord -> AI backend bot")
    p.add_argument("--config", default=None, help="Path to config.json")
    p.add_argument("--secrets", default=None, help="Path to secrets.json")
    p.add_argument("--log-file", default="bot.log", help="Path to log file")
    p.add_argument("--log-level", default="INFO", help="Logging level (DEBUG, INFO, WARNING, ERROR)")
    p.add_argument("--no-console-log", action="store_true", help="Disable logging to console (only log to file)")
    return p.parse_args()


async def main():
    args = parse_args()

    # Require explicit config and secrets paths. `run_bot.sh` supplies them when
    # called without args; do not default to built-in `src/` files here.
    cfg_path = args.config
    sec_path = args.secrets
    missing = []
    if not cfg_path:
        missing.append("--config")
    if not sec_path:
        missing.append("--secrets")
    if missing:
        raise SystemExit(f"Missing required argument(s): {', '.join(missing)}. If you run ./run_bot.sh without args it will pass src/config.json and src/secrets.json when present.")

    cfg = load_config(cfg_path, sec_path)
    setup_logging(args.log_file, args.log_level, console=not args.no_console_log)
    import logging
    logger = logging.getLogger(__name__)
    logger.info("Starting bot: aiSystem=%s, log_file=%s, log_level=%s, console=%s", cfg.ai_system, args.log_file, args.log_level, not args.no_console_log)

    async with aiohttp.ClientSession() as session:
        # Choose AI backend implementation based on config.ai_system
        ai_name = cfg.ai_system
        if ai_name == "openwebui":
            # OpenWebUI client uses the existing module
            backend_cfg = cfg.get_backend_cfg("openwebui")
            backend_secrets = cfg.get_backend_secrets("openwebui")
            openwebui = OpenWebUIClient(backend_cfg.get("baseUrl"), backend_secrets.get("apiKey"), session=session)
            ai_client = openwebui
        elif ai_name == "ollama":
            from .ai import OllamaClient

            backend_cfg = cfg.get_backend_cfg("ollama")
            backend_secrets = cfg.get_backend_secrets("ollama")
            ollama = OllamaClient(backend_cfg.get("endpoint"), backend_secrets.get("apiKey"), session=session)
            ai_client = ollama
        else:
            raise ValueError(f"Unsupported aiSystem: {ai_name}")

        intents = discord.Intents.default()
        intents.messages = True
        intents.message_content = True

        client = DiscordAIBridge(cfg, ai_client, intents=intents)

        try:
            await client.start(cfg.discord_token)
        finally:
            # Close whichever client was created if it supports `close`
            try:
                await ai_client.close()
            except Exception:
                pass


if __name__ == "__main__":
    asyncio.run(main())
