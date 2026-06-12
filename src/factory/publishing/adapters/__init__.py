"""Adapters de marketplaces (patron Strategy)."""
from .base import BaseAdapter
from .mock import MockAdapter
from .sketchfab import SketchfabAdapter

from factory.settings import get_settings

_REGISTRY = {"sketchfab": SketchfabAdapter}


def get_adapter(channel: str) -> BaseAdapter:
    # En dry_run TODO canal usa el adapter simulado: cero riesgo, mismo contrato
    if get_settings().publish_mode == "dry_run":
        return MockAdapter(channel)
    cls = _REGISTRY.get(channel)
    if cls is None:
        raise ValueError(f"Canal sin adapter: {channel}")
    return cls()
