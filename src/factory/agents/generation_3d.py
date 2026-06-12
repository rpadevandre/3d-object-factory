"""Generation3DAgent: produce el activo 3D segun el spec.

Pipeline: generador (mock/Meshy/Tripo) -> post-proceso (Blender bpy, opcional)
-> export multi-formato. El esqueleto usa el generador procedural mock, que
crea geometria real (trimesh) para que QC y catalogo funcionen end-to-end.
"""
import random

from slugify import slugify

from factory.agents.base import BaseAgent
from factory.models import Asset, AssetStatus, Event, GenerationInfo, Task
from factory.pipeline3d.generators import get_generator
from factory.settings import get_settings


class Generation3DAgent(BaseAgent):
    name = "Generation3DAgent"
    key = "generation_3d"

    async def handle(self, task: Task) -> list[Event]:
        if task.type == "generate_asset":
            return await self._generate(task.input["spec_id"])
        if task.type == "regenerate_with_feedback":
            return await self._regenerate(task.input)
        return []

    async def _generate(self, spec_id: str, feedback: list[dict] | None = None) -> list[Event]:
        spec = await self.db.product_specs.find_one({"_id": spec_id})
        if not spec:
            return []
        seed = random.randint(0, 2**31)
        provider = get_generator(get_settings().generation_provider)

        asset = Asset(
            spec_id=spec_id,
            slug=slugify(spec["name"])[:40],
            status=AssetStatus.QC_PENDING,
            generation=GenerationInfo(provider=provider.name, prompt=spec["base_prompt"],
                                      seed=seed),
        )
        out_dir = get_settings().assets_root / "tmp" / asset.id
        result = await provider.generate(
            prompt=spec["base_prompt"], seed=seed,
            formats=spec["formats"],
            tris_budget=max(v["tris_budget"] for v in spec["variants"]),
            out_dir=out_dir, feedback=feedback or [],
        )
        asset.paths = {"work": str(out_dir), **result.files}
        asset.generation.cost_usd = result.cost_usd
        await self.db.assets.insert_one(asset.model_dump(by_alias=True))
        await self.record_cost("gen_api", result.cost_usd, ref_id=asset.id,
                               detail=f"provider={provider.name}")
        return [Event(type="asset.generated", data={"asset_id": asset.id, "spec_id": spec_id})]

    async def _regenerate(self, data: dict) -> list[Event]:
        asset = await self.db.assets.find_one({"_id": data["asset_id"]})
        if not asset:
            return []
        # El feedback de QC viaja al generador (cierre del loop corto)
        return await self._generate(asset["spec_id"], feedback=data.get("reasons", []))
