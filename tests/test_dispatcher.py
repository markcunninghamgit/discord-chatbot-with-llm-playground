import asyncio
import pytest
import logging
import time

from src.config import load_config
from src.services.dispatcher import RequestDispatcher, RequestRejected


@pytest.mark.asyncio
async def test_dispatcher_queue_and_reject(tmp_path):
    logging.getLogger().setLevel(logging.DEBUG)
    log = logging.getLogger("test_dispatcher")
    start_ts = time.time()

    # make a minimal config
    cfg_file = tmp_path / "config.json"
    sec_file = tmp_path / "secrets.json"

    cfg = {
        "aiSystem": "ollama",
        "backends": {"ollama": {"endpoint": "http://x", "max_concurrent": 1, "queue_size": 1}},
        "backpressure": {"policy": "queue", "queue_timeout_seconds": 1},
        "max_concurrent_per_user": 1,
        "max_queue_per_user": 1,
    }
    sec = {"discordToken": "T", "backends": {"ollama": {}}}
    cfg_file.write_text(__import__("json").dumps(cfg))
    sec_file.write_text(__import__("json").dumps(sec))

    cfg_obj = load_config(str(cfg_file), str(sec_file))
    disp = RequestDispatcher(cfg_obj)

    results = []

    async def make_task(n, delay=0.2):
        async def _coro():
            await asyncio.sleep(delay)
            return f"done-{n}"

        return _coro

    # user 1 submits one long-running task
    log.debug("[%s] submitting fut1", time.time() - start_ts)
    fut1 = disp.submit("user1", "ollama", await make_task(1, delay=0.5))
    log.debug("[%s] submitted fut1; user_running=%s user_queued=%s qsize=%s", time.time() - start_ts, disp.user_running.get("user1"), disp.user_queued.get("user1"), disp.backend_queues["ollama"].qsize())

    # user1 cannot have another concurrent run; it can have one queued
    log.debug("[%s] submitting fut2", time.time() - start_ts)
    fut2 = disp.submit("user1", "ollama", await make_task(2, delay=0.1))
    log.debug("[%s] submitted fut2; user_running=%s user_queued=%s qsize=%s", time.time() - start_ts, disp.user_running.get("user1"), disp.user_queued.get("user1"), disp.backend_queues["ollama"].qsize())

    # third submission for same user should be rejected due to max_queue_per_user=1
    log.debug("[%s] submitting fut3 (expected reject)", time.time() - start_ts)
    with pytest.raises(RequestRejected):
        disp.submit("user1", "ollama", await make_task(3))
    log.debug("[%s] fut3 rejected as expected; user_running=%s user_queued=%s qsize=%s", time.time() - start_ts, disp.user_running.get("user1"), disp.user_queued.get("user1"), disp.backend_queues["ollama"].qsize())
    # await results with timeouts to avoid hangs; provide debug output if missing
    try:
        r1 = await asyncio.wait_for(fut1, timeout=2.0)
    except Exception as e:
        log.exception("fut1 did not complete: user_running=%s user_queued=%s qsize=%s", disp.user_running.get("user1"), disp.user_queued.get("user1"), disp.backend_queues["ollama"].qsize())
        raise

    try:
        r2 = await asyncio.wait_for(fut2, timeout=2.0)
    except Exception as e:
        log.exception("fut2 did not complete: user_running=%s user_queued=%s qsize=%s", disp.user_running.get("user1"), disp.user_queued.get("user1"), disp.backend_queues["ollama"].qsize())
        raise
    assert r1 == "done-1"
    assert r2 == "done-2"

