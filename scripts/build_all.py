"""One-command reproducible builder for all 6 example .blend files, boids_library.blend, and socket docs."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bpy
from scripts.lib.groups import build_all_groups
from scripts.lib.groups.gn_visuals import (
    create_boid_material,
    create_dart_mesh,
    create_debug_arrow_material,
    ensure_bird_flap_collection,
)
from scripts.lib.node_layout import mark_as_asset
from scripts.lib.scene_setup import BLEND_DIR, reset_scene, save_blend
from scripts.examples.ex01_point_integrator import build_example_01
from scripts.examples.ex02_classic_boids_core import build_example_02
from scripts.examples.ex03_regions_and_3d_shapes import build_example_03
from scripts.examples.ex04_svg_logo_formations import build_example_04
from scripts.examples.ex05_image_texture_bw_density import build_example_05
from scripts.examples.ex06_full_choreography_showcase import build_example_06
from scripts.examples.ex07_3d_volumetric_and_camera_svg import build_example_07
from scripts.tools.export_docs_ref import export_reference_docs


def build_asset_library() -> Path:
    reset_scene(frame_start=1, frame_end=120, fps=24)
    groups = build_all_groups(mark_assets=True)
    for g in groups.values():
        g.use_fake_user = True

    mat_bird = create_boid_material()
    mat_bird.use_fake_user = True
    mark_as_asset(mat_bird, "Stylized velocity & target-luma responsive shader for instanced boids.", ["boids", "material", "cycles"])

    mat_dbg = create_debug_arrow_material()
    mat_dbg.use_fake_user = True
    mark_as_asset(mat_dbg, "High-visibility green emissive shader for velocity debug arrows.", ["boids", "material", "debug"])

    dart_mesh = create_dart_mesh(material=mat_bird)
    dart_obj = bpy.data.objects.new("BOID_Dart_Asset", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    mark_as_asset(dart_obj, "Sleek low-poly aerodynamic dart mesh (+Y forward, +Z up).", ["boids", "mesh", "asset"])

    flap_col = ensure_bird_flap_collection(material=mat_bird)
    flap_col.use_fake_user = True
    mark_as_asset(flap_col, "12-pose animated stylized bird wingbeat collection for GPU instancing.", ["boids", "collection", "bird"])

    # Export docs reference directly from the Asset Library's clean BOID_* trees
    export_reference_docs()

    out_path = BLEND_DIR / "boids_library.blend"
    save_blend(out_path)
    return out_path


def main() -> None:
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Building BOID Asset Library ===")
    lib_path = build_asset_library()
    print(f"Saved: {lib_path}")

    builders = [
        ("01", build_example_01),
        ("02", build_example_02),
        ("03", build_example_03),
        ("04", build_example_04),
        ("05", build_example_05),
        ("06", build_example_06),
        ("07", build_example_07),
    ]
    for tag, fn in builders:
        print(f"=== Building Example {tag} ===")
        _host, _mod, out_path = fn(save=True)
        print(f"Saved: {out_path}")

    print("=== All 8 .blend files built successfully! ===")


if __name__ == "__main__":
    main()
