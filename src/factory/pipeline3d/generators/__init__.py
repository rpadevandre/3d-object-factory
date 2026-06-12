"""Generadores 3D intercambiables (patron Strategy)."""
from .base import GenerationResult, BaseGenerator
from .mock import MockGenerator
from .meshy import MeshyGenerator

_REGISTRY = {"mock": MockGenerator, "meshy": MeshyGenerator}


def get_generator(name: str) -> BaseGenerator:
    cls = _REGISTRY.get(name)
    if cls is None:
        raise ValueError(f"Generador no soportado: {name}. Disponibles: {list(_REGISTRY)}")
    return cls()
