import trimesh

from factory.pipeline3d.validators.mesh_checks import auto_fix_mesh, validate_mesh


def test_validate_watertight_box(tmp_path):
    path = tmp_path / "box.glb"
    trimesh.creation.box().export(path)
    report, reasons = validate_mesh(str(path), tris_budget=100)
    assert report.watertight and report.tris_ok and reasons == []


def test_tris_budget_violation_and_autofix(tmp_path):
    path = tmp_path / "sphere.glb"
    trimesh.creation.icosphere(subdivisions=4).export(path)  # ~5k tris
    report, reasons = validate_mesh(str(path), tris_budget=500)
    assert not report.tris_ok
    assert any(r["check"] == "tris_budget" for r in reasons)

    fixed, fixes = auto_fix_mesh(str(path), tris_budget=500)
    assert fixed is not None and fixed.tris_ok
    assert any("decimate" in f for f in fixes)
