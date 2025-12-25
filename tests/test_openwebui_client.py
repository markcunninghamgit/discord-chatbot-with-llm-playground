import aiohttp
import pytest
from aioresponses import aioresponses

from src.ai.openwebui_client import OpenWebUIClient


@pytest.mark.asyncio
async def test_create_chat_completion_posts_payload():
    base = "http://localhost:3000"
    url = f"{base}/v1/chat/completions"
    response_payload = {"choices": [{"message": {"content": "ok"}}]}

    with aioresponses() as m:
        m.post(url, payload=response_payload, status=200)

        async with aiohttp.ClientSession() as session:
            client = OpenWebUIClient(base, "KEY", session=session)
            data = await client.create_chat_completion("model-x", [{"role":"user","content":"hi"}])

            assert data == response_payload
