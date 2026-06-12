"""SalesTrackerAgent: sincroniza ventas/costos y calcula ROI por activo y nicho."""
from factory.agents.base import BaseAgent
from factory.models import Event, SaleEvent, Task
from factory.publishing.adapters import get_adapter


class SalesTrackerAgent(BaseAgent):
    name = "SalesTrackerAgent"
    key = "sales_tracker"

    async def handle(self, task: Task) -> list[Event]:
        if task.type == "register_listing":
            return []  # ya queda en Mongo; aqui se podria programar el primer sync
        if task.type != "track_sales":
            return []

        new_sales = 0
        async for listing in self.db.listings.find({"status": "live"}):
            adapter = get_adapter(listing["channel"])
            for s in await adapter.fetch_sales(listing):
                # idempotencia: una venta = un id externo
                exists = await self.db.sales_events.find_one({"_id": s["id"]})
                if exists:
                    continue
                asset = await self.db.assets.find_one({"_id": listing["asset_id"]})
                spec = asset and await self.db.product_specs.find_one(
                    {"_id": asset["spec_id"]})
                sale = SaleEvent(
                    id=s["id"], listing_id=listing["_id"], asset_id=listing["asset_id"],
                    channel=listing["channel"], gross=s["gross"], fees=s["fees"],
                    net=s["gross"] - s["fees"],
                    attribution={"spec_id": asset["spec_id"] if asset else "",
                                 "opportunity_id": spec["opportunity_id"] if spec else ""},
                )
                await self.db.sales_events.insert_one(sale.model_dump(by_alias=True))
                new_sales += 1

        summary = await self._roi_summary()
        return [Event(type="sales.synced",
                      data={"new_sales": new_sales, "summary": summary})]

    async def _roi_summary(self) -> dict:
        rev = await self.db.sales_events.aggregate([
            {"$match": {"type": "sale"}},
            {"$group": {"_id": None, "net": {"$sum": "$net"}, "n": {"$sum": 1}}},
        ]).to_list(1)
        cost = await self.db.costs.aggregate([
            {"$group": {"_id": None, "usd": {"$sum": "$amount_usd"}}},
        ]).to_list(1)
        net = rev[0]["net"] if rev else 0.0
        total_cost = cost[0]["usd"] if cost else 0.0
        roi = round((net - total_cost) / total_cost, 2) if total_cost else 0.0
        return {"net_revenue": round(net, 2), "total_cost": round(total_cost, 2),
                "roi": roi, "sales": rev[0]["n"] if rev else 0}
