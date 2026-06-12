"""QualityControlAgent: valida geometria, escala y presupuesto del activo."""
import time

from factory.agents.base import BaseAgent
from factory.models import AssetStatus, Event, QCReport, QCResult, Task
from factory.pipeline3d.validators.mesh_checks import auto_fix_mesh, validate_mesh
from factory.settings import get_ops_config


class QualityControlAgent(BaseAgent):
    name = "QualityControlAgent"
    key = "quality_control"

    async def handle(self, task: Task) -> list[Event]:
        if task.type != "validate_asset":
            return []
        asset = await self.db.assets.find_one({"_id": task.input["asset_id"]})
        spec = asset and await self.db.product_specs.find_one({"_id": asset["spec_id"]})
        if not (asset and spec):
            return []

        cfg = get_ops_config().get("qc", {})
        max_attempts = get_ops_config().get("production", {}).get("max_qc_attempts", 3)
        tris_budget = max(v["tris_budget"] for v in spec["variants"])
        mesh_path = asset["paths"].get("glb") or asset["paths"].get("obj") \
            or asset["paths"].get("stl")

        t0 = time.monotonic()
        geometry, reasons = validate_mesh(mesh_path, tris_budget)
        fixes: list[str] = []

        needs_watertight = "stl" in spec["formats"] and cfg.get("require_watertight_for_stl", True)
        failed = (not geometry.tris_ok
                  or geometry.degenerate_faces > 0
                  or (needs_watertight and not geometry.watertight))

        if failed:
            # Intento de auto-correccion antes de rechazar
            fixed_geometry, fixes = auto_fix_mesh(mesh_path, tris_budget)
            if fixed_geometry is not None:
                geometry, reasons = fixed_geometry, []
                failed = (not geometry.tris_ok
                          or (needs_watertight and not geometry.watertight))

        result = QCResult.APPROVED if not failed else QCResult.REJECTED
        report = QCReport(
            asset_id=asset["_id"], version=asset["current_version"], result=result,
            geometry=geometry, reasons=reasons, fixes_applied=fixes,
            aesthetic_score=85.0,  # punto de extension: eval visual con LLM multimodal
            duration_s=round(time.monotonic() - t0, 2),
        )
        await self.db.qc_reports.insert_one(report.model_dump(by_alias=True))

        attempts = asset.get("qc_attempts", 0) + 1
        if result is QCResult.APPROVED:
            await self.db.assets.update_one(
                {"_id": asset["_id"]},
                {"$set": {"status": AssetStatus.CATALOGED, "qc_attempts": attempts,
                          "qc_score": report.aesthetic_score}})
            return [Event(type="qc.approved", data={"asset_id": asset["_id"]})]

        if attempts >= max_attempts:
            await self.db.assets.update_one(
                {"_id": asset["_id"]},
                {"$set": {"status": AssetStatus.REJECTED, "qc_attempts": attempts}})
            return [Event(type="qc.failed_final",
                          data={"asset_id": asset["_id"], "reasons": reasons})]

        await self.db.assets.update_one(
            {"_id": asset["_id"]},
            {"$set": {"status": AssetStatus.QC_FIXING, "qc_attempts": attempts}})
        return [Event(type="qc.rejected",
                      data={"asset_id": asset["_id"], "attempt": attempts,
                            "reasons": reasons})]
