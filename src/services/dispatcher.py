import asyncio
import logging
from typing import Any, Callable, Dict

logger = logging.getLogger(__name__)


class RequestRejected(Exception):
    pass


class RequestDispatcher:
    """Dispatches AI requests with per-backend concurrency, queues and per-user limits.

    Use `submit(user_id, backend_name, coro_factory)` to enqueue a request where
    `coro_factory` is a zero-arg async callable that performs the request and returns a value.
    Returns an awaitable future with the result or raises RequestRejected.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.loop = asyncio.get_event_loop()

        self.global_sem = None
        if getattr(cfg, "max_concurrent_global", 0) and cfg.max_concurrent_global > 0:
            self.global_sem = asyncio.Semaphore(cfg.max_concurrent_global)

        self.backend_queues: Dict[str, asyncio.Queue] = {}
        self.backend_sems: Dict[str, asyncio.Semaphore] = {}
        self.backend_workers: Dict[str, asyncio.Task] = {}

        # per-user accounting
        self.user_running: Dict[Any, int] = {}
        self.user_queued: Dict[Any, int] = {}

        # policy
        self.policy = (cfg.backpressure or {}).get("policy", "queue")
        self.queue_timeout = (cfg.backpressure or {}).get("queue_timeout_seconds", 30)

        for name, bcfg in (cfg.backends or {}).items():
            maxc = int(bcfg.get("max_concurrent", 1))
            qsize = int(bcfg.get("queue_size", 8))
            self.backend_sems[name] = asyncio.Semaphore(maxc)
            self.backend_queues[name] = asyncio.Queue(maxsize=qsize)
            # start worker
            self.backend_workers[name] = self.loop.create_task(self._worker(name))

    async def _worker(self, backend_name: str):
        q = self.backend_queues[backend_name]
        sem = self.backend_sems[backend_name]
        while True:
            user_id, coro_factory, fut, enqueued_at = await q.get()
            # check queue timeout
            if (asyncio.get_event_loop().time() - enqueued_at) > self.queue_timeout:
                self.user_queued[user_id] = max(0, self.user_queued.get(user_id, 1) - 1)
                if not fut.done():
                    fut.set_exception(RequestRejected("Request timed out in queue"))
                q.task_done()
                continue

            # acquire semaphores
            if self.global_sem:
                await self.global_sem.acquire()
            await sem.acquire()

            # mark running
            self.user_queued[user_id] = max(0, self.user_queued.get(user_id, 0) - 1)
            self.user_running[user_id] = self.user_running.get(user_id, 0) + 1

            # run
            try:
                try:
                    res = await coro_factory()
                    if not fut.done():
                        fut.set_result(res)
                except Exception as e:
                    if not fut.done():
                        fut.set_exception(e)
            finally:
                # release
                self.user_running[user_id] = max(0, self.user_running.get(user_id, 1) - 1)
                sem.release()
                if self.global_sem:
                    self.global_sem.release()
                q.task_done()

    def submit(self, user_id: Any, backend_name: str, coro_factory: Callable[[], Any]) -> asyncio.Future:
        """Submit a request; returns a Future.

        May raise RequestRejected if policy==reject and queue is full or per-user limits exceeded.
        """
        if backend_name not in self.backend_queues:
            raise ValueError("Unknown backend")

        # enforce per-user running limit
        max_run = getattr(self.cfg, "max_concurrent_per_user", 1)
        if self.user_running.get(user_id, 0) >= max_run:
            if self.policy == "reject":
                raise RequestRejected("User has too many concurrent requests")

        fut: asyncio.Future = self.loop.create_future()

        sem = self.backend_sems[backend_name]
        q = self.backend_queues[backend_name]

        # Try to run immediately if capacity exists (optimistic start) to avoid
        # queuing races where submitter expects the first task to start.
        can_start_immediately = False
        try:
            sem_val = getattr(sem, "_value", None)
            global_val = getattr(self.global_sem, "_value", None) if self.global_sem else None
            if sem_val is not None and sem_val > 0 and (global_val is None or global_val > 0):
                # also respect per-user running limit
                if self.user_running.get(user_id, 0) < getattr(self.cfg, "max_concurrent_per_user", 1):
                    can_start_immediately = True
        except Exception:
            can_start_immediately = False

        if can_start_immediately:
            # acquire semaphores synchronously
            if self.global_sem:
                # acquire without awaiting since we checked value; use acquire_nowait-like behavior
                self.global_sem._value -= 1
            sem._value -= 1

            # mark running
            self.user_running[user_id] = self.user_running.get(user_id, 0) + 1

            async def _run_and_set():
                try:
                    res = await coro_factory()
                    if not fut.done():
                        fut.set_result(res)
                except Exception as e:
                    if not fut.done():
                        fut.set_exception(e)
                finally:
                    # release
                    self.user_running[user_id] = max(0, self.user_running.get(user_id, 1) - 1)
                    # use proper release() to wake any waiters
                    try:
                        sem.release()
                    except Exception:
                        # fallback to direct increment if release fails
                        sem._value += 1
                    if self.global_sem:
                        try:
                            self.global_sem.release()
                        except Exception:
                            self.global_sem._value += 1

            self.loop.create_task(_run_and_set())
            return fut
        # enforce per-user queued limit (only if we couldn't start immediately)
        max_q = getattr(self.cfg, "max_queue_per_user", 1)
        if self.user_queued.get(user_id, 0) >= max_q:
            raise RequestRejected("User has too many queued requests")

        # attempt to put into queue
        try:
            q.put_nowait((user_id, coro_factory, fut, asyncio.get_event_loop().time()))
            self.user_queued[user_id] = self.user_queued.get(user_id, 0) + 1
        except asyncio.QueueFull:
            if self.policy == "reject":
                raise RequestRejected("Backend queue is full")
            elif self.policy == "discard_oldest":
                try:
                    # remove one item
                    _ = q.get_nowait()
                    q.task_done()
                    q.put_nowait((user_id, coro_factory, fut, asyncio.get_event_loop().time()))
                    self.user_queued[user_id] = self.user_queued.get(user_id, 0) + 1
                except Exception:
                    raise RequestRejected("Failed to enqueue request")
            else:
                raise RequestRejected("Backend queue is full")

        return fut
