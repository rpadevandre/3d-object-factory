"""ProductPlannerAgent: selecciona oportunidades y genera el PDD (ProductSpec)."""
from factory.agents.base import BaseAgent
from factory.llm import LLMClient
from factory.models import Event, ProductSpec, SpecVariant, Task
from factory.settings import get_ops_config


class ProductPlannerAgent(BaseAgent):
    name = "ProductPlannerAgent"
    key = "product_planner"

    async def handle(self, task: Task) -> list[Event]:
        if task.type != "plan_products":
            return []
        opp_id = task.input.get("opportunity_id")
        persona = await self.db.personas.find_one({"_id": task.input.get("persona_id")})
        opp = await self.db.opportunities.find_one({"_id": opp_id})
        if not (opp and persona):
            return []

        max_specs = get_ops_config().get("production", {}).get("max_specs_per_cycle", 5)
        in_flight = await self.db.product_specs.count_documents({"status": "approved"})
        if in_flight >= max_specs:
            return []  # capacidad llena; el siguiente ciclo lo retoma

        spec = await self._draft_spec(opp, persona)
        if spec.projected_roi < 1.0:
            await self.db.opportunities.update_one(
                {"_id": opp_id}, {"$set": {"status": "discarded"}})
            return []

        await self.db.product_specs.insert_one(spec.model_dump(by_alias=True))
        await self.db.opportunities.update_one({"_id": opp_id}, {"$set": {"status": "planned"}})
        return [Event(type="specs.approved",
                      data={"spec_id": spec.id, "name": spec.name,
                            "projected_roi": spec.projected_roi})]

    async def _draft_spec(self, opp: dict, persona: dict) -> ProductSpec:
        segment = persona["segment"]
        formats = ["glb", "fbx", "obj"]
        variants = [SpecVariant(name="standard", tris_budget=40_000)]
        if segment == "gamedev":
            variants = [SpecVariant(name="LOD0", tris_budget=30_000),
                        SpecVariant(name="LOD1", tris_budget=8_000)]
        elif segment in ("3dprint", "collectibles"):
            formats = ["stl", "obj"]
            variants = [SpecVariant(name="print", tris_budget=500_000)]

        llm = LLMClient()
        draft = await llm.complete_json(
            system="Eres director de producto de una fabrica de activos 3D.",
            user=(f"Nicho: {opp['niche']}. Persona: {persona['segment']}, "
                  f"criterios {persona['buying_criteria']}. "
                  'JSON: {"name": str, "base_prompt": str, "complexity": "S|M|L", '
                  '"est_hours": float}'),
            mock_response={"name": f"{opp['niche'].title()} Pack Vol.1",
                           "base_prompt": f"{opp['niche']}, high quality, "
                                          f"{', '.join(persona.get('aesthetic', []))}",
                           "complexity": "M", "est_hours": 2.5},
        )
        avg_price = opp["market"]["avg_price"]
        price = round(min(max(avg_price * 0.95, persona["price_range"][0]),
                          persona["price_range"][1]), 2)
        fee, est_cost = 0.30, 1.5
        projected_roi = round(
            (price * opp["market"]["est_monthly_sales"] * 12 * (1 - fee)) / max(est_cost, 0.01) / 100,
            2,
        )
        return ProductSpec(
            opportunity_id=opp["_id"], persona_id=persona["_id"],
            name=draft["name"], variants=variants, formats=formats,
            base_prompt=draft["base_prompt"], complexity=draft["complexity"],
            est_hours=draft["est_hours"],
            pricing={"sketchfab": price, "cgtrader": round(price * 0.92, 2)},
            projected_roi=projected_roi,
        )
