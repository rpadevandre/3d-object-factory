"""Generador procedural de desarrollo: crea geometria REAL con trimesh.

Permite ejecutar toda la fabrica (QC, catalogo, publicacion dry-run) sin
APIs externas ni GPU. Si recibe feedback de QC (ej. exceso de tris),
ajusta la malla -> demuestra el loop corto de correccion.
"""
import random
from pathlib import Path

import numpy as np
import trimesh

from .base import BaseGenerator, GenerationResult


class MockGenerator(BaseGenerator):
    name = "mock"

    async def generate(self, prompt: str, seed: int, formats: list[str],
                       tris_budget: int, out_dir: Path,
                       feedback: list[dict]) -> GenerationResult:
        out_dir.mkdir(parents=True, exist_ok=True)
        rng = random.Random(seed)

        # Composicion simple: union de primitivas (siempre watertight)
        parts = []
        for _ in range(rng.randint(2, 4)):
            kind = rng.choice(["box", "sphere", "cylinder"])
            if kind == "box":
                m = trimesh.creation.box(extents=[rng.uniform(0.2, 1) for _ in range(3)])
            elif kind == "sphere":
                m = trimesh.creation.icosphere(subdivisions=3, radius=rng.uniform(0.2, 0.6))
            else:
                m = trimesh.creation.cylinder(radius=rng.uniform(0.1, 0.4),
                                              height=rng.uniform(0.3, 1.2))
            m.apply_translation(np.array([rng.uniform(-0.5, 0.5) for _ in range(3)]))
            parts.append(m)
        mesh = trimesh.util.concatenate(parts)

        # Si QC reporto exceso de tris, decimar (simula la auto-correccion del pipeline)
        if any(r.get("check") == "tris_budget" for r in feedback):
            mesh = mesh.simplify_quadric_decimation(face_count=int(tris_budget * 0.8))

        result = GenerationResult(cost_usd=0.01)
        for fmt in formats:
            path = out_dir / f"model.{fmt}"
            try:
                mesh.export(path)
                result.files[fmt] = str(path)
            except Exception:
                continue  # formato no soportado por trimesh (ej. fbx) -> ver bpi/Blender
        return result
