"""MarketResearchAgent: detecta oportunidades en marketplaces 3D.

En produccion: scrapers/APIs por marketplace (respetando ToS) + Google Trends.
En este esqueleto: fuente 'mock' determinista + scoring real configurable.
"""
import random

from factory.agents.base import BaseAgent
from factory.llm import LLMClient
from factory.models import Event, MarketStats, Opportunity, Task
from factory.settings import get_strategy


def opportunity_score(m: MarketStats, weights: dict, capability_fit: float = 0.7,
                      trend_saturation: float = 0.3) -> float:
    """Score 0-1. Los pesos los recalibra el LearningAgent con ventas reales."""
    demand = min(m.est_monthly_sales / 50.0, 1.0)
    inv_comp = 1.0 / (1.0 + m.competitors / 100.0)
    price = min(m.avg_price / 100.0, 1.0)
    return round(
        weights.get("demand", 0.35) * demand
        + weights.get("inverse_competition", 0.25) * inv_comp
        + weights.get("avg_price", 0.15) * price
        + weights.get("capability_fit", 0.15) * capability_fit
        - weights.get("trend_saturation_penalty", 0.10) * trend_saturation,
        4,
    )


class MarketResearchAgent(BaseAgent):
    name = "MarketResearchAgent"
    key = "market_research"

    async def handle(self, task: Task) -> list[Event]:
        if task.type not in ("research_daily", "reload_strategy"):
            return []
        if task.type == "reload_strategy":
            return []  # la estrategia se relee de strategy.yaml en cada ciclo

        strategy = get_strategy()
        weights = strategy.get("opportunity_score_weights", {})
        niches = await self._collect_market_data(strategy.get("niche_seeds", []))

        opportunities: list[Opportunity] = []
        for niche, stats, keywords in niches:
            score = opportunity_score(stats, weights)
            fee = 0.30
            est_revenue_12m = stats.avg_price * stats.est_monthly_sales * 12 * (1 - fee)
            est_cost = 1.5  # costo medio de produccion por activo (USD), se recalibra
            expected_roi = round(est_revenue_12m / max(est_cost, 0.01) / 100, 2)
            opportunities.append(Opportunity(
                niche=niche, category="3d-assets", keywords=keywords,
                market=stats, score=score, expected_roi=expected_roi,
                confidence=0.6, strategy_version=str(strategy.get("version", "v1")),
                sources=[{"marketplace": "mock", "url": ""}],
            ))

        opportunities.sort(key=lambda o: o.score, reverse=True)
        top = opportunities[:10]
        if top:
            await self.db.opportunities.insert_many(
                [o.model_dump(by_alias=True) for o in top]
            )
        return [Event(type="opportunities.detected",
                      data={"opportunity_ids": [o.id for o in top[:3]],
                            "top": [{"niche": o.niche, "score": o.score,
                                     "expected_roi": o.expected_roi} for o in top[:3]]})]

    async def _collect_market_data(self, niche_seeds: list[str]):
        """Punto de extension: aqui van los scrapers/APIs reales por marketplace.

        Cada adapter debe devolver (niche, MarketStats, keywords).
        """
        rng = random.Random(42)  # determinista para demo
        out = []
        for niche in niche_seeds:
            stats = MarketStats(
                avg_price=round(rng.uniform(8, 60), 2),
                median_price=round(rng.uniform(6, 45), 2),
                competitors=rng.randint(15, 400),
                est_monthly_sales=round(rng.uniform(2, 40), 1),
                top_seller_age_days=rng.randint(60, 900),
                review_density=round(rng.uniform(0.05, 0.6), 2),
            )
            keywords = [niche] + [f"{niche.split()[0]} {kw}" for kw in ("pack", "kit", "set")]
            out.append((niche, stats, keywords))
        # Un LLM puede ampliar semillas con tendencias (Google Trends, lanzamientos):
        llm = LLMClient(cheap=True)
        extra = await llm.complete_json(
            system="Eres analista de mercados de modelos 3D.",
            user=("Sugiere 3 nichos emergentes de modelos 3D con baja competencia. "
                  'JSON: [{"niche": str, "keywords": [str]}]'),
            mock_response=[],
        )
        for item in extra or []:
            out.append((item["niche"], MarketStats(avg_price=20, competitors=30,
                                                   est_monthly_sales=10),
                        item.get("keywords", [])))
        return out
