"""AssetLibrarianAgent: cataloga, versiona y organiza los activos aprobados.

Estructura: assets/{categoria}/{nicho-slug}/{YYYY}/{MM}/{slug}-{id8}/exports/vNNN/
"""
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from slugify import slugify

from factory.agents.base import BaseAgent
from factory.models import Event, Task
from factory.settings import get_settings


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


class AssetLibrarianAgent(BaseAgent):
    name = "AssetLibrarianAgent"
    key = "asset_librarian"

    async def handle(self, task: Task) -> list[Event]:
        if task.type != "catalog_asset":
            return []
        asset = await self.db.assets.find_one({"_id": task.input["asset_id"]})
        spec = asset and await self.db.product_specs.find_one({"_id": asset["spec_id"]})
        opp = spec and await self.db.opportunities.find_one({"_id": spec["opportunity_id"]})
        if not (asset and spec and opp):
            return []

        now = datetime.now(timezone.utc)
        root = (get_settings().assets_root / "assets" / "3d-assets"
                / slugify(opp["niche"])[:50] / f"{now:%Y}" / f"{now:%m}"
                / f"{asset['slug']}-{asset['_id'][-8:]}")
        version = asset["current_version"]
        exports = root / "exports" / version
        exports.mkdir(parents=True, exist_ok=True)

        checksums, files_meta = {}, []
        for fmt, src in asset["paths"].items():
            if fmt == "work" or not Path(src).is_file():
                continue
            dst = exports / Path(src).name
            shutil.copy2(src, dst)
            checksums[fmt] = sha256_file(dst)
            files_meta.append({"format": fmt, "path": str(dst),
                               "sha256": checksums[fmt], "bytes": dst.stat().st_size})

        # Metadatos completos junto al activo (spec, prompt, costos)
        (root / "spec").mkdir(exist_ok=True)
        (root / "spec" / "pdd.json").write_text(
            json.dumps(spec, default=str, indent=2), encoding="utf-8")
        (root / "meta.json").write_text(json.dumps({
            "asset_id": asset["_id"], "version": version,
            "generation": asset["generation"], "checksums": checksums,
            "cataloged_at": now.isoformat(),
        }, default=str, indent=2), encoding="utf-8")

        await self.db.asset_versions.insert_one({
            "_id": f"{asset['_id']}-{version}", "asset_id": asset["_id"],
            "version": version, "files": files_meta, "created_at": now,
        })
        await self.db.assets.update_one(
            {"_id": asset["_id"]},
            {"$set": {"status": "cataloged", "checksums": checksums,
                      "paths.root": str(root), "paths.exports": str(exports)}})
        return [Event(type="asset.cataloged", data={"asset_id": asset["_id"],
                                                    "root": str(root)})]
