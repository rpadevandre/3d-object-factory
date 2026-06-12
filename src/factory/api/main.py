"""Dashboard API (FastAPI): metricas, finanzas, pipeline y cola de aprobacion.

Ejecutar: uvicorn factory.api.main:app --reload
"""
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException

from factory.memory.mongo import get_db
from factory.memory.redis_bus import EventBus
from factory.models import Task

app = FastAPI(title="3D Object Factory", version="0.1.0")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/metrics/finance")
async def finance(days: int = 30):
    db = get_db()
    since = datetime.now(timezone.utc) - timedelta(days=days)
    revenue = await db.sales_events.aggregate([
        {"$match": {"occurred_at": {"$gte": since}, "type": "sale"}},
        {"$group": {"_id": None, "gross": {"$sum": "$gross"},
                    "net": {"$sum": "$net"}, "sales": {"$sum": 1}}},
    ]).to_list(1)
    costs = await db.costs.aggregate([
        {"$match": {"occurred_at": {"$gte": since}}},
        {"$group": {"_id": "$kind", "usd": {"$sum": "$amount_usd"}}},
    ]).to_list(None)
    total_cost = sum(c["usd"] for c in costs)
    net = revenue[0]["net"] if revenue else 0.0
    return {
        "window_days": days,
        "gross_revenue": round(revenue[0]["gross"], 2) if revenue else 0.0,
        "net_revenue": round(net, 2),
        "sales": revenue[0]["sales"] if revenue else 0,
        "costs_by_kind": {c["_id"]: round(c["usd"], 2) for c in costs},
        "total_cost": round(total_cost, 2),
        "roi": round((net - total_cost) / total_cost, 2) if total_cost else None,
    }


@app.get("/metrics/finance/by-niche")
async def finance_by_niche(days: int = 30):
    db = get_db()
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = await db.sales_events.aggregate([
        {"$match": {"occurred_at": {"$gte": since}, "type": "sale"}},
        {"$lookup": {"from": "opportunities", "localField": "attribution.opportunity_id",
                     "foreignField": "_id", "as": "opp"}},
        {"$unwind": "$opp"},
        {"$group": {"_id": "$opp.niche", "net_revenue": {"$sum": "$net"},
                    "sales": {"$sum": 1}}},
        {"$sort": {"net_revenue": -1}},
    ]).to_list(None)
    return rows


@app.get("/metrics/pipeline")
async def pipeline():
    db = get_db()
    by_status = await db.assets.aggregate([
        {"$group": {"_id": "$status", "n": {"$sum": 1}}},
    ]).to_list(None)
    qc = await db.qc_reports.aggregate([
        {"$group": {"_id": "$result", "n": {"$sum": 1}}},
    ]).to_list(None)
    return {"assets_by_status": {r["_id"]: r["n"] for r in by_status},
            "qc_results": {r["_id"]: r["n"] for r in qc}}


@app.get("/opportunities")
async def opportunities(limit: int = 20):
    db = get_db()
    return await db.opportunities.find({}, {"sources": 0}) \
        .sort("score", -1).limit(limit).to_list(limit)


@app.get("/assets")
async def assets(limit: int = 50):
    db = get_db()
    return await db.assets.find({}).sort("created_at", -1).limit(limit).to_list(limit)


@app.get("/niches/bandit")
async def bandit_state():
    db = get_db()
    return await db.niche_scores.find({}).sort("roi", -1).to_list(None)


@app.get("/agents/runs")
async def agent_runs(limit: int = 50):
    db = get_db()
    return await db.agent_runs.find({}).sort("started_at", -1).limit(limit).to_list(limit)


# ---- Human gate: cola de aprobacion de publicaciones ----

@app.get("/approvals/pending")
async def pending_approvals():
    db = get_db()
    return await db.listings.find({"status": "pending_approval"}).to_list(100)


@app.post("/approvals/{listing_id}/approve")
async def approve(listing_id: str):
    db = get_db()
    listing = await db.listings.find_one({"_id": listing_id})
    if not listing:
        raise HTTPException(404, "listing no encontrado")
    bus = EventBus()
    await bus.push_task("publisher", Task(type="approve_listing",
                                          input={"listing_id": listing_id}))
    return {"queued": True}


@app.post("/cycles/research/trigger")
async def trigger_research():
    """Dispara manualmente un ciclo de investigacion (util en demo/desarrollo)."""
    bus = EventBus()
    await bus.push_task("market_research", Task(type="research_daily"))
    return {"queued": True}
