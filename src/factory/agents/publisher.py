"""PublisherAgent: genera copy SEO y publica via adapters por marketplace."""
from datetime import datetime, timezone

from factory.agents.base import BaseAgent
from factory.llm import LLMClient
from factory.models import Event, Listing, Task
from factory.publishing.adapters import get_adapter
from factory.settings import get_channels_config, get_ops_config, get_settings


class PublisherAgent(BaseAgent):
    name = "PublisherAgent"
    key = "publisher"

    async def handle(self, task: Task) -> list[Event]:
        if task.type == "publish_asset":
            return await self._publish(task.input["asset_id"])
        if task.type == "approve_listing":  # llega desde el dashboard (human gate)
            return await self._go_live(task.input["listing_id"])
        return []

    async def _publish(self, asset_id: str) -> list[Event]:
        asset = await self.db.assets.find_one({"_id": asset_id})
        spec = asset and await self.db.product_specs.find_one({"_id": asset["spec_id"]})
        opp = spec and await self.db.opportunities.find_one({"_id": spec["opportunity_id"]})
        if not (asset and spec and opp):
            return []

        channels_cfg = get_channels_config()
        channels = [c for c in get_ops_config().get("publishing", {}).get(
            "default_channels", ["sketchfab"]) if channels_cfg.get(c, {}).get("enabled")]
        human_gate = get_settings().human_gate_publish

        events = []
        for channel in channels:
            copy = await self._seo_copy(spec, opp, channels_cfg[channel])
            listing = Listing(
                asset_id=asset_id, channel=channel,
                title=copy["title"], description=copy["description"],
                tags=copy["tags"], price=spec["pricing"].get(channel, 19.0),
                status="pending_approval" if human_gate else "draft",
            )
            await self.db.listings.insert_one(listing.model_dump(by_alias=True))
            if human_gate:
                events.append(Event(type="listing.pending_approval",
                                    data={"listing_id": listing.id, "channel": channel}))
            else:
                events += await self._go_live(listing.id)
        return events

    async def _go_live(self, listing_id: str) -> list[Event]:
        listing = await self.db.listings.find_one({"_id": listing_id})
        asset = listing and await self.db.assets.find_one({"_id": listing["asset_id"]})
        if not (listing and asset):
            return []
        adapter = get_adapter(listing["channel"])
        result = await adapter.publish(asset=asset, listing=listing)
        await self.db.listings.update_one(
            {"_id": listing_id},
            {"$set": {"status": "live", "external_id": result["external_id"],
                      "url": result["url"],
                      "published_at": datetime.now(timezone.utc)}})
        await self.db.assets.update_one({"_id": asset["_id"]}, {"$set": {"status": "live"}})
        return [Event(type="listing.live",
                      data={"listing_id": listing_id, "asset_id": asset["_id"],
                            "channel": listing["channel"], "url": result["url"]})]

    async def _seo_copy(self, spec: dict, opp: dict, channel_cfg: dict) -> dict:
        llm = LLMClient()
        max_len = channel_cfg.get("title_max_len", 60)
        max_tags = channel_cfg.get("tags_max", 15)
        copy = await llm.complete_json(
            system="Eres copywriter SEO especializado en marketplaces de modelos 3D.",
            user=(f"Producto: {spec['name']}. Nicho: {opp['niche']}. "
                  f"Keywords: {opp['keywords']}. Formatos: {spec['formats']}. "
                  f'JSON: {{"title": str (max {max_len} chars), "description": str, '
                  f'"tags": [str] (max {max_tags})}}'),
            mock_response={
                "title": spec["name"][:max_len],
                "description": (f"{spec['name']} — pack de modelos 3D para {opp['niche']}. "
                                f"Formatos incluidos: {', '.join(spec['formats']).upper()}. "
                                "Topologia limpia, escala real y texturas PBR."),
                "tags": (opp["keywords"] + ["3d model", "game ready", "pbr"])[:max_tags],
            },
        )
        copy["title"] = copy["title"][:max_len]
        copy["tags"] = copy["tags"][:max_tags]
        return copy
