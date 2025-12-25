import logging
from typing import List, Dict, Any

import aiohttp

logger = logging.getLogger(__name__)


class OllamaClient:
    """Minimal Ollama HTTP client.

    This client sends an OpenAI-compatible chat payload to the configured
    Ollama endpoint. The exact endpoint path may vary; the config should
    provide a base `endpoint` URL that accepts POST requests with a JSON
    body similar to OpenAI's `/v1/chat/completions`.
    """

    def __init__(self, endpoint: str, api_key: str | None = None, session: aiohttp.ClientSession | None = None):
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self._own_session = False
        if session is None:
            self.session = aiohttp.ClientSession()
            self._own_session = True
        else:
            self.session = session

    async def close(self):
        if self._own_session:
            await self.session.close()

    async def create_chat_completion(self, model: str, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        url = f"{self.endpoint}/v1/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {"model": model, "messages": messages}
        logger.debug("Ollama request to %s payload=%s", url, payload)

        from ..utils.ai_logger import write_request_response

        try:
            async with self.session.post(url, json=payload, headers=headers, timeout=60) as resp:
                text = await resp.text()
                try:
                    data = await resp.json()
                except Exception:
                    logger.error("Non-JSON response from Ollama (status=%s): %s", resp.status, text)
                    try:
                        write_request_response("ollama_nonjson", payload, {"status": resp.status, "body": text})
                    except Exception:
                        logger.exception("Failed to write AI request/response log")
                    raise

                if resp.status >= 400:
                    logger.error("Ollama returned error status %s: %s", resp.status, data)
                    try:
                        write_request_response("ollama_error", payload, {"status": resp.status, "body": data})
                    except Exception:
                        logger.exception("Failed to write AI request/response log")
                    resp.raise_for_status()

                logger.debug("Ollama response: %s", data)
                try:
                    write_request_response("ollama", payload, data)
                except Exception:
                    logger.exception("Failed to write AI request/response log")

                return data
        except Exception:
            logger.exception("Failed to call Ollama")
            raise
