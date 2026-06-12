"""Adapter real de Sketchfab (API v3). https://docs.sketchfab.com/data-api/v3

Requiere SKETCHFAB_API_TOKEN y PUBLISH_MODE=live.
"""
import httpx

from factory.settings import get_settings
from .base import BaseAdapter

API = "https://api.sketchfab.com/v3"


class SketchfabAdapter(BaseAdapter):
    channel = "sketchfab"

    def _headers(self) -> dict:
        token = get_settings().sketchfab_api_token
        if not token:
            raise RuntimeError("SKETCHFAB_API_TOKEN no configurado")
        return {"Authorization": f"Token {token}"}

    async def publish(self, asset: dict, listing: dict) -> dict:
        glb_path = asset.get("paths", {}).get("glb")
        if not glb_path:
            raise RuntimeError("El activo no tiene export GLB para Sketchfab")
        async with httpx.AsyncClient(timeout=300) as http:
            with open(glb_path, "rb") as f:
                resp = await http.post(
                    f"{API}/models", headers=self._headers(),
                    files={"modelFile": f},
                    data={
                        "name": listing["title"],
                        "description": listing["description"],
                        "tags": " ".join(t.replace(" ", "-") for t in listing["tags"][:42]),
                        "isPublished": "true",
                    },
                )
            resp.raise_for_status()
            uid = resp.json()["uid"]
            return {"external_id": uid, "url": f"https://sketchfab.com/3d-models/{uid}"}

    async def fetch_sales(self, listing: dict) -> list[dict]:
        # La API de store/ventas requiere cuenta de seller habilitada.
        # Alternativa: parser de emails de notificacion de venta (Gmail API).
        return []
