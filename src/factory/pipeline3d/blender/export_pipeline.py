"""Script para Blender headless (bpy): post-proceso y export multi-formato.

Uso:  blender -b -P export_pipeline.py -- --in model.glb --out-dir exports \
              --formats fbx,obj,stl --decimate-tris 30000

NOTA: corre DENTRO de Blender, no en el venv del proyecto.
"""
import sys


def main():
    import bpy  # disponible solo dentro de Blender

    argv = sys.argv[sys.argv.index("--") + 1:]
    args = dict(zip(argv[::2], argv[1::2]))
    src = args["--in"]
    out_dir = args["--out-dir"]
    formats = args.get("--formats", "fbx,obj").split(",")
    decimate = int(args.get("--decimate-tris", 0))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)

    for obj in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        bpy.context.view_layer.objects.active = obj
        # Escala real + transformaciones aplicadas
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        if decimate and len(obj.data.polygons) > decimate:
            mod = obj.modifiers.new("decimate", "DECIMATE")
            mod.ratio = decimate / len(obj.data.polygons)
            bpy.ops.object.modifier_apply(modifier=mod.name)
        # UV unwrap si no tiene
        if not obj.data.uv_layers:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=66.0)
            bpy.ops.object.mode_set(mode="OBJECT")

    exporters = {
        "fbx": lambda p: bpy.ops.export_scene.fbx(filepath=p),
        "obj": lambda p: bpy.ops.wm.obj_export(filepath=p),
        "stl": lambda p: bpy.ops.export_mesh.stl(filepath=p),
        "glb": lambda p: bpy.ops.export_scene.gltf(filepath=p, export_format="GLB"),
    }
    for fmt in formats:
        if fmt in exporters:
            exporters[fmt](f"{out_dir}/model.{fmt}")


if __name__ == "__main__":
    main()
