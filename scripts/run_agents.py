"""Levanta los 9 agentes del enjambre como tareas asyncio concurrentes.

En produccion cada agente puede ser su propio contenedor/replica;
para desarrollo, un solo proceso es suficiente.
"""
import asyncio

from factory.agents import ALL_AGENTS
from factory.memory.mongo import ensure_indexes, get_db
from factory.memory.redis_bus import EventBus


async def main() -> None:
    db = get_db()
    await ensure_indexes(db)
    bus = EventBus()
    agents = [cls(bus, db) for cls in ALL_AGENTS]
    await asyncio.gather(*(a.run_forever() for a in agents))


if __name__ == "__main__":
    asyncio.run(main())
