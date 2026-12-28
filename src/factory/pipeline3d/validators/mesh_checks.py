"""Validacion y auto-reparacion de mallas con trimesh."""
from pathlib import Path

import numpy as np
import trimesh

from factory.models import GeometryReport


def _load(path: str) -> trimesh.Trimesh:
    mesh = trimesh.load(path, force="mesh")
    if isinstance(mesh, trimesh.Scene):
        mesh = trimesh.util.concatenate(list(mesh.geometry.values()))
    return mesh


def validate_mesh(path: str, tris_budget: int) -> tuple[GeometryReport, list[dict]]:
    mesh = _load(path)
    unique_count = len(trimesh.grouping.unique_rows(mesh.vertices)[0])
    report = GeometryReport(
        tris=int(len(mesh.faces)),
        watertight=bool(mesh.is_watertight),
        winding_consistent=bool(mesh.is_winding_consistent),
        degenerate_faces=int(np.sum(mesh.area_faces < 1e-12)),
        duplicate_vertices=int(len(mesh.vertices) - unique_count),
        bbox_meters=[round(float(x), 4) for x in mesh.extents],
    )
    report.tris_ok = report.tris <= tris_budget

    return report, mesh_reasons(report, tris_budget)


def mesh_reasons(report: GeometryReport, tris_budget: int) -> list[dict]:
    reasons = []
    if not report.tris_ok:
        reasons.append({"check": "tris_budget",
                        "detail": f"{report.tris} > {tris_budget}"})
    if not report.watertight:
        reasons.append({"check": "watertight", "detail": "malla con huecos/boundary edges"})
    if report.degenerate_faces:
        reasons.append({"check": "degenerate_faces",
                        "detail": f"{report.degenerate_faces} caras degeneradas"})
    if not report.winding_consistent:
        reasons.append({"check": "normals", "detail": "winding inconsistente"})
    return reasons


def auto_fix_mesh(path: str, tris_budget: int) -> tuple[GeometryReport | None, list[str]]:
    """Intenta reparaciones automaticas in-place. Devuelve (reporte nuevo, fixes)."""
    mesh = _load(path)
    fixes: list[str] = []
    try:
        before = len(mesh.faces)
        mesh.update_faces(mesh.nondegenerate_faces())
        if len(mesh.faces) != before:
            fixes.append("remove_degenerate_faces")
        if not mesh.is_winding_consistent:
            trimesh.repair.fix_normals(mesh)
            fixes.append("fix_normals")
        if not mesh.is_watertight:
            trimesh.repair.fill_holes(mesh)
            fixes.append("fill_holes")
        if len(mesh.faces) > tris_budget:
            mesh = mesh.simplify_quadric_decimation(face_count=int(tris_budget * 0.95))
            fixes.append(f"decimate_to_{tris_budget}")
        mesh.export(path)
    except Exception:
        return None, fixes
    report, _ = validate_mesh(path, tris_budget)
    return report, fixes
