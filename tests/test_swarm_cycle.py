"""Test de integracion: el enjambre completo corre un ciclo end-to-end en memoria."""
from factory.agents import ALL_AGENTS
from factory.memory.redis_bus import STREAM_EVENTS
from factory.models import Event, Task
from factory.orchestrator.router import route_event


async def drain(bus, agents, max_steps=200):
    redis = bus.redis
    for _ in range(max_steps):
        progressed = False
        events = await redis.xrange(STREAM_EVENTS)
        await redis.delete(STREAM_EVENTS)
        for _id, fields in events:
            await route_event(bus, Event.model_validate_json(fields[b"payload"]))
            progressed = True
        for key, agent in agents.items():
            msgs = await redis.xrange(f"tasks:{key}", count=1)
            if not msgs:
                continue
            msg_id, fields = msgs[0]
            await redis.xdel(f"tasks:{key}", msg_id)
            await agent.execute(Task.model_validate_json(fields[b"payload"]))
            progressed = True
        if not progressed:
            return


async def test_full_cycle_reaches_live_listing(bus, db):
    agents = {cls.key: cls(bus, db) for cls in ALL_AGENTS}
    await bus.push_task("market_research", Task(type="research_daily"))
    await drain(bus, agents)

    assert await db.opportunities.count_documents({}) > 0
    assert await db.product_specs.count_documents({}) > 0
    assert await db.assets.count_documents({}) > 0
    assert await db.qc_reports.count_documents({"result": "APPROVED"}) > 0
    assert await db.listings.count_documents({"status": "live"}) > 0


async def test_sales_and_learning_loop(bus, db):
    agents = {cls.key: cls(bus, db) for cls in ALL_AGENTS}
    await bus.push_task("market_research", Task(type="research_daily"))
    await drain(bus, agents)
    for _ in range(5):
        await bus.push_task("sales_tracker", Task(type="track_sales"))
        await drain(bus, agents)
    await bus.push_task("learning", Task(type="learn_now"))
    await drain(bus, agents)
    assert await db.strategy_updates.count_documents({}) > 0
