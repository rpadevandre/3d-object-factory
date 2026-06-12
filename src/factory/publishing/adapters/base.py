from abc import ABC, abstractmethod


class BaseAdapter(ABC):
    channel: str = "base"

    @abstractmethod
    async def publish(self, asset: dict, listing: dict) -> dict:
        """Sube el activo y crea el listing. Devuelve {external_id, url}."""

    @abstractmethod
    async def fetch_sales(self, listing: dict) -> list[dict]:
        """Devuelve ventas nuevas: [{id, gross, fees, occurred_at}]."""
