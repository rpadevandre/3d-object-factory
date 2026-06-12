"""Control de presupuesto: la autonomia nunca debe quemar dinero sin limite."""
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from factory.settings import get_settings


async def spent_today_usd(db: AsyncIOMotorDatabase) -> float:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = await db.costs.aggregate([
        {"$match": {"occurred_at": {"$gte": start}}},
        {"$group": {"_id": None, "usd": {"$sum": "$amount_usd"}}},
    ]).to_list(1)
    return rows[0]["usd"] if rows else 0.0


async def budget_available(db: AsyncIOMotorDatabase) -> bool:
    return await spent_today_usd(db) < get_settings().daily_budget_usd
