"""Agent Swarm Orchestrator.

Responsabilidades:
- Consumir events:factory y rutear cada evento como tarea del siguiente agente.
- Disparar ciclos periodicos (scheduler).
- Aplicar el gate de presupuesto antes de tareas que gastan dinero.

Ejecutar:  python -m factory.orchestrator.orchestrator
"""
import asyncio

from rich.console import Console

from factory.memory.mongo import ensure_indexes, get_db
from factory.memory.redis_bus import STREAM_EVENTS, EventBus
from factory.models import Event
from factory.orchestrator.budget import budget_available
from factory.orchestrator.router import route_event
from factory.orchestrator.scheduler import build_scheduler

console = Console()

SPENDING_TASKS = {"specs.approved"}  # eventos cuya tarea derivada gasta dinero


async def main() -> None:
    db = get_db()
    await ensure_indexes(db)
    bus = EventBus()
    scheduler = build_scheduler(bus)
    scheduler.start()
    console.log("[bold magenta]Orchestrator[/] activo. Ruteando events:factory")

    async for msg_id, payload in bus.consume(STREAM_EVENTS, consumer="orchestrator"):
        event = Event(**payload)
        if event.type in SPENDING_TASKS and not await budget_available(db):
            console.log(f"[yellow]Presupuesto diario agotado[/]: pausando {event.type}")
            # sin ACK: se reintentara cuando el presupuesto se libere (nuevo dia)
            await asyncio.sleep(60)
            continue
        tasks = await route_event(bus, event)
        await bus.ack(STREAM_EVENTS, msg_id)
        if tasks:
            console.log(f"[magenta]route[/] {event.type} -> "
                        f"{[t.type for t in tasks]}")


if __name__ == "__main__":
    asyncio.run(main())
