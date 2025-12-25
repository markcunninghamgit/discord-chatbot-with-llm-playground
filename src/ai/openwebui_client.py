import asyncio
import logging
from typing import List, Dict, Any

import aiohttp

logger = logging.getLogger(__name__)

from ..utils.ai_logger import write_request_response


class OpenWebUIClient:
    def __init__(self, base_url: str, api_key: str, session: aiohttp.ClientSession | None = None):
        self.base_url = base_url.rstrip("/")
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
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {"model": model, "messages": messages}

        logger.debug("OpenWebUI request: %s", payload)

        try:
            async with self.session.post(url, json=payload, headers=headers, timeout=60) as resp:
                text = await resp.text()
                try:
                    data = await resp.json()
                except Exception:
                    logger.error("Non-JSON response from OpenWebUI (status=%s): %s", resp.status, text)
                    raise

                if resp.status >= 400:
                    logger.error("OpenWebUI returned error status %s: %s", resp.status, data)
                    # still write request/response for debugging
                    try:
                        write_request_response("openwebui_error", payload, {"status": resp.status, "body": data})
                    except Exception:
                        logger.exception("Failed to write AI request/response log")
                    resp.raise_for_status()

                logger.debug("OpenWebUI response: %s", data)
                # write the request/response for later inspection at INFO level
                try:
                    write_request_response("openwebui", payload, data)
                except Exception:
                    logger.exception("Failed to write AI request/response log")

                return data
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Failed to call OpenWebUI")
            raise
