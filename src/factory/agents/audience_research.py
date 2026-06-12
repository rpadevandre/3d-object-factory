"""AudienceResearchAgent: construye buyer personas por oportunidad."""
from factory.agents.base import BaseAgent
from factory.llm import LLMClient
from factory.models import Event, Persona, Task

SEGMENTS_HINTS = {
    "low poly": ("gamedev", ["Unity", "Godot"], ["atlas unico", "tris bajos", "estilo flat"]),
    "printable": ("3dprint", ["Cura", "PrusaSlicer"], ["watertight", "sin soportes", "escala mm"]),
    "miniature": ("collectibles", ["Cura", "Lychee"], ["detalle alto", "preparado para resina"]),
    "archviz": ("archviz", ["3ds Max", "Blender"], ["escala real", "PBR 4K", "topologia limpia"]),
    "sci-fi": ("gamedev", ["Unreal", "Unity"], ["modular", "PBR", "LODs"]),
}


class AudienceResearchAgent(BaseAgent):
    name = "AudienceResearchAgent"
    key = "audience_research"

    async def handle(self, task: Task) -> list[Event]:
        if task.type != "profile_audience":
            return []
        events = []
        for opp_id in task.input.get("opportunity_ids", []):
            opp = await self.db.opportunities.find_one({"_id": opp_id})
            if not opp:
                continue
            persona = await self._build_persona(opp)
            await self.db.personas.insert_one(persona.model_dump(by_alias=True))
            await self.db.opportunities.update_one(
                {"_id": opp_id}, {"$set": {"status": "profiled"}})
            events.append(Event(type="personas.ready",
                                data={"opportunity_id": opp_id, "persona_id": persona.id,
                                      "segment": persona.segment}))
        return events

    async def _build_persona(self, opp: dict) -> Persona:
        niche = opp["niche"].lower()
        segment, software, criteria = "gamedev", ["Unity"], ["PBR", "topologia limpia"]
        for hint, (seg, sw, crit) in SEGMENTS_HINTS.items():
            if hint in niche:
                segment, software, criteria = seg, sw, crit
                break
        llm = LLMClient(cheap=True)
        enriched = await llm.complete_json(
            system="Eres investigador de audiencias para marketplaces de modelos 3D.",
            user=(f"Nicho: {opp['niche']}. Precio medio: {opp['market']['avg_price']}. "
                  'Devuelve JSON: {"use_case": str, "price_range": [min,max], '
                  '"aesthetic": [str], "buying_criteria": [str]}'),
            mock_response={"use_case": f"compradores de {opp['niche']}",
                           "price_range": [max(5, opp["market"]["avg_price"] * 0.6),
                                           opp["market"]["avg_price"] * 1.3],
                           "aesthetic": ["estilizado", "coherente"],
                           "buying_criteria": criteria},
        )
        return Persona(
            opportunity_id=opp["_id"], segment=segment,
            use_case=enriched["use_case"], target_software=software,
            price_range=tuple(enriched["price_range"]),
            buying_criteria=enriched["buying_criteria"],
            aesthetic=enriched.get("aesthetic", []),
        )
