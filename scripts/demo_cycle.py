"""DEMO sin infraestructura: ejecuta el ciclo completo de la fabrica en memoria.

No requiere Docker, Mongo ni Redis: usa mongomock-motor y fakeredis.
    pip install -e ".[dev]"
    python scripts/demo_cycle.py

Veras: investigacion -> persona -> spec -> generacion (malla real con trimesh)
-> QC -> catalogo -> publicacion (dry-run) -> ventas sinteticas -> aprendizaje.
"""
import asyncio
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

# Always override live settings, including values inherited from the shell.
os.environ.update(HUMAN_GATE_PUBLISH="false", PUBLISH_MODE="dry_run",
                  GENERATION_PROVIDER="mock", ANTHROPIC_API_KEY="",
                  MESHY_API_KEY="", TRIPO_API_KEY="", SKETCHFAB_API_TOKEN="",
                  CGTRADER_API_KEY="")

from fakeredis import aioredis as fakeaioredis        # noqa: E402
from mongomock_motor import AsyncMongoMockClient      # noqa: E402
from rich.console import Console                      # noqa: E402
from rich.table import Table                          # noqa: E402

from factory.agents import ALL_AGENTS                 # noqa: E402
from factory.memory.redis_bus import STREAM_EVENTS, EventBus  # noqa: E402
from factory.models import Event, Task                # noqa: E402
from factory.orchestrator.router import route_event   # noqa: E402

console = Console()


async def drain(bus: EventBus, agents: dict, db, max_steps: int = 200) -> None:
    """Mini-orchestrator sincrono: procesa tareas y rutea eventos hasta vaciar colas."""
    redis = bus.redis
    for _ in range(max_steps):
        progressed = False
        # 1) rutear eventos pendientes
        events = await redis.xrange(STREAM_EVENTS)
        await redis.delete(STREAM_EVENTS)
        for _id, fields in events:
            ev = Event.model_validate_json(fields[b"payload"])
            await route_event(bus, ev)
            progressed = True
        # 2) ejecutar una tarea pendiente de cada agente
        for key, agent in agents.items():
            stream = f"tasks:{key}"
            msgs = await redis.xrange(stream, count=1)
            if not msgs:
                continue
            msg_id, fields = msgs[0]
            await redis.xdel(stream, msg_id)
            task = Task.model_validate_json(fields[b"payload"])
            await agent.execute(task)
            progressed = True
        if not progressed:
            break


async def main() -> None:
    db = AsyncMongoMockClient()["factory_db"]
    bus = EventBus(redis=fakeaioredis.FakeRedis())
    agents = {cls.key: cls(bus, db) for cls in ALL_AGENTS}

    console.rule("[bold]3D Object Factory — ciclo demo end-to-end")

    # Ciclo 1: investigacion -> ... -> publicacion
    await bus.push_task("market_research", Task(type="research_daily"))
    await drain(bus, agents, db)

    # Simular 7 dias de tracking de ventas + aprendizaje
    for day in range(7):
        await bus.push_task("sales_tracker", Task(type="track_sales"))
        await drain(bus, agents, db)
    await bus.push_task("learning", Task(type="learn_now"))
    await drain(bus, agents, db)

    # ---- Resumen ----
    t = Table(title="Resultado del ciclo")
    t.add_column("Coleccion"); t.add_column("Docs", justify="right")
    for col in ["opportunities", "personas", "product_specs", "assets",
                "qc_reports", "listings", "sales_events", "costs",
                "niche_scores", "strategy_updates", "agent_runs"]:
        n = await db[col].count_documents({})
        t.add_row(col, str(n))
    console.print(t)

    sales = await db.sales_events.aggregate([
        {"$group": {"_id": None, "net": {"$sum": "$net"}, "n": {"$sum": 1}}}]).to_list(1)
    if sales:
        console.print(f"[bold green]Ventas simuladas:[/] {sales[0]['n']} | "
                      f"ingreso neto: ${sales[0]['net']:.2f}")
    listing = await db.listings.find_one({"status": "live"})
    if listing:
        console.print(f"[bold]Listing live (dry-run):[/] {listing['title']} -> {listing['url']}")
    strat = await db.strategy_updates.find_one({})
    if strat:
        console.print(f"[bold]Estrategia actualizada:[/] {strat['version']} | "
                      f"asignaciones bandit: {strat['niche_allocations']}")


if __name__ == "__main__":
    from factory import settings
    with TemporaryDirectory() as tmp:
        settings.CONFIG_DIR = shutil.copytree(settings.CONFIG_DIR, Path(tmp) / "config")
        os.environ["ASSETS_ROOT"] = str(Path(tmp) / "assets")
        settings.get_settings.cache_clear()
        asyncio.run(main())
