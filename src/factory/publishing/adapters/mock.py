"""Adapter simulado: publica 'en seco' y genera ventas sinteticas plausibles.

Sirve para validar el ciclo completo (publicar -> trackear -> aprender)
sin tocar marketplaces reales.
"""
import hashlib
import random
from datetime import datetime, timezone

from .base import BaseAdapter


class MockAdapter(BaseAdapter):
    def __init__(self, channel: str = "mock"):
        self.channel = channel

    async def publish(self, asset: dict, listing: dict) -> dict:
        ext = f"{self.channel}-{asset['_id'][-8:]}"
        return {"external_id": ext,
                "url": f"https://example.com/{self.channel}/models/{ext}"}

    async def fetch_sales(self, listing: dict) -> list[dict]:
        # Determinista por listing+dia: simula 0-2 ventas diarias
        day = datetime.now(timezone.utc).strftime("%Y%m%d")
        seed = int(hashlib.sha256(f"{listing['_id']}{day}".encode()).hexdigest(), 16)
        rng = random.Random(seed)
        n = rng.choices([0, 1, 2], weights=[0.6, 0.3, 0.1])[0]
        price = listing.get("price", 19.0)
        return [{
            "id": f"sale-{listing['_id'][-6:]}-{day}-{i}",
            "gross": price, "fees": round(price * 0.30, 2),
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        } for i in range(n)]
