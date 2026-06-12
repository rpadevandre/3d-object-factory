"""Adapter para Meshy API (text-to-3D). https://docs.meshy.ai

Flujo real: crear tarea -> poll hasta SUCCEEDED -> descargar GLB ->
post-proceso Blender (retopo/UV/export FBX-OBJ-STL).
"""
import asyncio
from pathlib import Path

import httpx

from factory.settings import get_settings
from .base import BaseGenerator, GenerationResult

API = "https://api.meshy.ai/openapi/v2/text-to-3d"


class MeshyGenerator(BaseGenerator):
    name = "meshy"

    async def generate(self, prompt: str, seed: int, formats: list[str],
                       tris_budget: int, out_dir: Path,
                       feedback: list[dict]) -> GenerationResult:
        key = get_settings().meshy_api_key
        if not key:
            raise RuntimeError("MESHY_API_KEY no configurada (usa GENERATION_PROVIDER=mock)")
        out_dir.mkdir(parents=True, exist_ok=True)
        headers = {"Authorization": f"Bearer {key}"}

        async with httpx.AsyncClient(timeout=60) as http:
            create = await http.post(API, headers=headers, json={
                "mode": "preview", "prompt": prompt, "seed": seed,
                "target_polycount": tris_budget, "topology": "quad",
            })
            create.raise_for_status()
            task_id = create.json()["result"]

            for _ in range(120):  # poll hasta ~10 min
                await asyncio.sleep(5)
                st = await http.get(f"{API}/{task_id}", headers=headers)
                st.raise_for_status()
                data = st.json()
                if data["status"] == "SUCCEEDED":
                    break
                if data["status"] in ("FAILED", "CANCELED"):
                    raise RuntimeError(f"Meshy fallo: {data}")
            else:
                raise TimeoutError("Meshy: timeout de generacion")

            result = GenerationResult(cost_usd=0.30)
            glb_url = data["model_urls"].get("glb")
            if glb_url:
                glb = await http.get(glb_url)
                path = out_dir / "model.glb"
                path.write_bytes(glb.content)
                result.files["glb"] = str(path)
            # FBX/OBJ/STL: convertir desde GLB con Blender headless (pipeline3d/blender)
            return result
