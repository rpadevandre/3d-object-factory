"""A partial repair must not bypass the original quality checks."""
import pytest
import trimesh

from factory.agents import quality_control as qc
from factory.models import Task


@pytest.mark.parametrize("remaining, expected", [(1, "qc.rejected"), (0, "qc.approved")])
async def test_repair_rechecks_geometry(db, bus, monkeypatch, tmp_path, remaining, expected):
    path = tmp_path / "mesh.glb"
    trimesh.creation.box().export(path)
    report, _ = qc.validate_mesh(str(path), 100)
    initial = report.model_copy(update={"degenerate_faces": 3})
    repaired = report.model_copy(update={"degenerate_faces": remaining})
    monkeypatch.setattr(qc, "validate_mesh", lambda *_: (initial, []))
    monkeypatch.setattr(qc, "auto_fix_mesh", lambda *_: (repaired, ["remove_degenerate_faces"]))
    await db.assets.insert_one({"_id": "asset", "current_version": "v1", "spec_id": "spec",
                                "paths": {"glb": str(path)}})
    await db.product_specs.insert_one({"_id": "spec", "formats": ["glb"],
                                       "variants": [{"tris_budget": 100}]})
    events = await qc.QualityControlAgent(bus, db).handle(
        Task(type="validate_asset", input={"asset_id": "asset"}))
    assert [event.type for event in events] == [expected]
    saved = await db.qc_reports.find_one({"asset_id": "asset"})
    assert saved["geometry"]["degenerate_faces"] == remaining
    if remaining:
        assert events[0].data["reasons"] == saved["reasons"]
        assert saved["reasons"][0]["check"] == "degenerate_faces"
    else:
        assert saved["reasons"] == []
