"""Capa de estado permanente: MongoDB (motor async)."""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from factory.settings import get_settings

_client: AsyncIOMotorClient | None = None


def get_db() -> AsyncIOMotorDatabase:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(get_settings().mongo_uri)
    return _client[get_settings().mongo_db]


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.opportunities.create_index([("score", -1), ("status", 1)])
    await db.opportunities.create_index("niche")
    await db.assets.create_index("status")
    await db.assets.create_index("spec_id")
    await db.listings.create_index([("channel", 1), ("external_id", 1)], unique=True, sparse=True)
    await db.sales_events.create_index([("occurred_at", -1)])
    await db.sales_events.create_index("asset_id")
    await db.costs.create_index([("occurred_at", -1)])
    await db.niche_scores.create_index("niche", unique=True)
    await db.agent_runs.create_index([("agent", 1), ("started_at", -1)])
    # Observabilidad: limpiar runs antiguos a los 90 dias
    await db.agent_runs.create_index("started_at", expireAfterSeconds=90 * 24 * 3600)
