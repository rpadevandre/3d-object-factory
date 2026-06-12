"""Base de conocimiento vectorial (Qdrant).

Colecciones:
- kb_market_listings   : descripciones de competidores
- kb_winning_prompts   : prompts 3D con metricas como payload
- kb_personas          : buyer personas
- kb_failure_patterns  : rechazos de QC y motivos
"""
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from factory.settings import get_settings

EMBED_DIM = 1536  # ajustar al modelo de embeddings elegido

COLLECTIONS = ["kb_market_listings", "kb_winning_prompts", "kb_personas", "kb_failure_patterns"]


class VectorStore:
    def __init__(self):
        self.client = AsyncQdrantClient(url=get_settings().qdrant_url)

    async def ensure_collections(self) -> None:
        existing = {c.name for c in (await self.client.get_collections()).collections}
        for name in COLLECTIONS:
            if name not in existing:
                await self.client.create_collection(
                    name, vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE)
                )

    async def upsert(self, collection: str, point_id: int, vector: list[float],
                     payload: dict[str, Any]) -> None:
        await self.client.upsert(
            collection, points=[PointStruct(id=point_id, vector=vector, payload=payload)]
        )

    async def search(self, collection: str, vector: list[float], limit: int = 5) -> list[dict]:
        hits = await self.client.search(collection, query_vector=vector, limit=limit)
        return [{"score": h.score, **(h.payload or {})} for h in hits]
