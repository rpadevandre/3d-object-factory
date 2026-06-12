"""Bus de eventos y colas de tareas sobre Redis Streams.

- Cada agente tiene su stream de tareas: tasks:<agent>
- Todos los eventos del sistema van a:   events:factory
- Consumer groups garantizan entrega al menos una vez + reintentos.
"""
import json
from typing import AsyncIterator

from redis.asyncio import Redis

from factory.models import Event, Task
from factory.settings import get_settings

STREAM_EVENTS = "events:factory"
GROUP = "factory"


def agent_stream(agent_key: str) -> str:
    return f"tasks:{agent_key}"


class EventBus:
    def __init__(self, redis: Redis | None = None):
        self.redis = redis or Redis.from_url(get_settings().redis_url)

    async def ensure_group(self, stream: str, group: str = GROUP) -> None:
        try:
            await self.redis.xgroup_create(stream, group, id="0", mkstream=True)
        except Exception:
            pass  # BUSYGROUP: ya existe

    async def push_task(self, agent_key: str, task: Task) -> None:
        await self.redis.xadd(
            agent_stream(agent_key),
            {"payload": task.model_dump_json()},
            maxlen=10_000,
        )

    async def emit_event(self, event: Event) -> None:
        await self.redis.xadd(
            STREAM_EVENTS,
            {"payload": event.model_dump_json()},
            maxlen=100_000,
        )

    async def consume(
        self, stream: str, consumer: str, group: str = GROUP, block_ms: int = 5000
    ) -> AsyncIterator[tuple[str, dict]]:
        """Itera mensajes pendientes (re-entrega) y nuevos del stream."""
        await self.ensure_group(stream, group)
        # 1) reclamar pendientes propios (crash recovery)
        pending = await self.redis.xreadgroup(group, consumer, {stream: "0"}, count=10)
        for _, entries in pending or []:
            for msg_id, fields in entries:
                yield msg_id.decode(), json.loads(fields[b"payload"])
        # 2) loop de nuevos
        while True:
            msgs = await self.redis.xreadgroup(
                group, consumer, {stream: ">"}, count=1, block=block_ms
            )
            for _, entries in msgs or []:
                for msg_id, fields in entries:
                    yield msg_id.decode(), json.loads(fields[b"payload"])

    async def ack(self, stream: str, msg_id: str, group: str = GROUP) -> None:
        await self.redis.xack(stream, group, msg_id)

    async def close(self) -> None:
        await self.redis.aclose()
