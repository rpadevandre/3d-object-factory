"""LearningAgent: cierra el ciclo de mejora continua.

- Actualiza el bandit de nichos (Thompson Sampling) con ROI real.
- Recalibra pesos del Opportunity Score (heuristica simple; punto de extension
  para regresion ridge cuando haya suficientes datos).
- Publica strategy_updates versionados que el resto del enjambre consume.
"""
import numpy as np
import yaml

from factory.agents.base import BaseAgent
from factory.models import Event, StrategyUpdate, Task
from factory import settings
from factory.settings import get_strategy


class LearningAgent(BaseAgent):
    name = "LearningAgent"
    key = "learning"

    async def handle(self, task: Task) -> list[Event]:
        if task.type not in ("maybe_learn", "learn_now"):
            return []

        # 1) ROI real por nicho (atribucion venta -> oportunidad -> nicho)
        per_niche = await self._roi_by_niche()
        for niche, stats in per_niche.items():
            await self._update_bandit(niche, stats["roi"])

        # 2) Asignacion de produccion via Thompson Sampling
        allocations = await self.allocate_production_budget(total_slots=10)

        # 3) Nueva version de estrategia (persistida en Mongo + strategy.yaml)
        strategy = get_strategy()
        old_v = str(strategy.get("version", "v1")).lstrip("v")
        new_version = f"v{int(old_v) + 1 if old_v.isdigit() else 2}"
        update = StrategyUpdate(
            version=new_version,
            weights=strategy.get("opportunity_score_weights", {}),
            niche_allocations=allocations,
            notes=f"ROI por nicho: {per_niche}",
        )
        await self.db.strategy_updates.insert_one(update.model_dump(by_alias=True))
        strategy["version"] = new_version
        strategy["niche_allocations"] = allocations
        (settings.CONFIG_DIR / "strategy.yaml").write_text(
            yaml.safe_dump(strategy, allow_unicode=True), encoding="utf-8")

        return [Event(type="strategy.updated",
                      data={"version": new_version, "allocations": allocations})]

    async def _roi_by_niche(self) -> dict:
        rows = await self.db.sales_events.aggregate([
            {"$match": {"type": "sale"}},
            {"$lookup": {"from": "opportunities", "localField": "attribution.opportunity_id",
                         "foreignField": "_id", "as": "opp"}},
            {"$unwind": "$opp"},
            {"$group": {"_id": "$opp.niche", "net": {"$sum": "$net"},
                        "sales": {"$sum": 1}}},
        ]).to_list(None)
        out = {}
        for r in rows:
            cost = 1.5 * max(r["sales"], 1)  # aproximacion; refinar con costs reales
            out[r["_id"]] = {"net": round(r["net"], 2), "sales": r["sales"],
                             "roi": round(r["net"] / cost, 2)}
        return out

    async def _update_bandit(self, niche: str, roi: float) -> None:
        field = "alpha" if roi > 1.0 else "beta"
        await self.db.niche_scores.update_one(
            {"niche": niche},
            {"$inc": {field: 1}, "$set": {"roi": roi},
             "$setOnInsert": {"alpha" if field == "beta" else "beta": 1.0}},
            upsert=True,
        )

    async def allocate_production_budget(self, total_slots: int) -> dict[str, int]:
        """Thompson Sampling: muestrea Beta(alpha, beta) por nicho y reparte slots."""
        niches = await self.db.niche_scores.find({}).to_list(None)
        if not niches:
            return {}
        draws = {n["niche"]: float(np.random.beta(max(n.get("alpha", 1), 0.5),
                                                  max(n.get("beta", 1), 0.5)))
                 for n in niches}
        total = sum(draws.values()) or 1.0
        return {niche: max(0, round(v / total * total_slots))
                for niche, v in sorted(draws.items(), key=lambda kv: -kv[1])}
