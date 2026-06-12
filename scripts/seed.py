"""Inicializa indices, colecciones vectoriales y dispara el primer ciclo."""
import asyncio

from factory.memory.mongo import ensure_indexes, get_db
from factory.memory.redis_bus import EventBus
from factory.models import Task


async def main() -> None:
    db = get_db()
    await ensure_indexes(db)
    try:
        from factory.memory.vector_store import VectorStore
        await VectorStore().ensure_collections()
        print("Qdrant: colecciones listas")
    except Exception as e:
        print(f"Qdrant no disponible (opcional en demo): {e}")
    bus = EventBus()
    await bus.push_task("market_research", Task(type="research_daily"))
    print("Seed OK: primer ciclo de investigacion encolado")


if __name__ == "__main__":
    asyncio.run(main())
