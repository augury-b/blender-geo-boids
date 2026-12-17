"""Headless Cycles CPU renderer for milestone proof frames across Examples 01-06."""

import sys
from pathlib import Path
import bpy

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.lib.node_layout import set_modifier_input

BLEND_DIR = REPO_ROOT / "blend"
RAW_DIR = Path("/tmp/boids_render_proofs")


def _find_boids_mod(prefix: str):
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type == "NODES" and mod.node_group and mod.node_group.name.startswith(prefix):
                return obj, mod
    raise RuntimeError(f"Modifier starting '{prefix}' not found")


def _prep_cycles(res_x: int = 960, res_y: int = 540, samples: int = 20):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"


def _render_frames(blend_name: str, mod_prefix: str, target_frames: dict, setup_fn=None):
    """Step sequentially through timeline and render specified {frame: out_filename} frames."""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / blend_name))
    _prep_cycles()
    obj, mod = _find_boids_mod(mod_prefix)
    set_modifier_input(mod, "Output Instances", True)
    if setup_fn is not None:
        setup_fn(obj, mod)

    sc = bpy.context.scene
    max_f = max(target_frames.keys())
    sc.frame_set(0)
    for f in range(1, max_f + 1):
        sc.frame_set(f)
        if f in target_frames:
            out_path = RAW_DIR / target_frames[f]
            sc.render.filepath = str(out_path)
            bpy.ops.render.render(write_still=True)
            print(f"Rendered {out_path}")


def _render_multicam_frames(blend_name: str, mod_prefix: str, frame_cam_map: dict, setup_fn=None):
    """Step once through timeline and render multiple cameras at target frames."""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / blend_name))
    _prep_cycles()
    obj, mod = _find_boids_mod(mod_prefix)
    set_modifier_input(mod, "Output Instances", True)
    if setup_fn is not None:
        setup_fn(obj, mod)

    sc = bpy.context.scene
    max_f = max(frame_cam_map.keys())
    sc.frame_set(0)
    for f in range(1, max_f + 1):
        sc.frame_set(f)
        if f in frame_cam_map:
            for cam_name, out_fn in frame_cam_map[f]:
                sc.camera = bpy.data.objects[cam_name]
                out_path = RAW_DIR / out_fn
                sc.render.filepath = str(out_path)
                bpy.ops.render.render(write_still=True)
                print(f"Rendered {out_path} ({cam_name})")


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    selected = set(args) if args else {"01", "02", "03", "04", "05", "06", "07"}

    if "01" in selected:
        _render_frames("01_point_integrator.blend", "GN_01", {10: "ex01_f010.png", 60: "ex01_f060.png", 120: "ex01_f120.png"})
        _render_frames(
            "01_point_integrator.blend",
            "GN_01",
            {120: "ex01_f120_debug.png"},
            setup_fn=lambda _o, m: set_modifier_input(m, "Show Debug Arrows", True),
        )

    if "02" in selected:
        _render_frames("02_classic_boids_core.blend", "GN_02", {1: "ex02_f001.png", 50: "ex02_f050.png", 110: "ex02_f110.png"})

    if "03" in selected:
        _render_frames("03_regions_and_3d_shapes.blend", "GN_03", {30: "ex03_f030.png", 95: "ex03_f095.png", 150: "ex03_f150.png"})

    if "04" in selected:
        _render_frames("04_svg_logo_formations.blend", "GN_04", {46: "ex04_f046.png", 118: "ex04_fill_f118.png"})
        _render_frames(
            "04_svg_logo_formations.blend",
            "GN_04",
            {118: "ex04_outline_f118.png"},
            setup_fn=lambda _o, m: set_modifier_input(m, "Fill Mode", False),
        )

    if "05" in selected:
        _render_frames(
            "05_image_texture_bw_density.blend",
            "GN_05",
            {120: "ex05_mode0_bw.png"},
            setup_fn=lambda _o, m: (
                set_modifier_input(m, "Image", bpy.data.images["sample_mask_bw.png"]),
                set_modifier_input(m, "Image Mode", 0),
            ),
        )
        _render_frames(
            "05_image_texture_bw_density.blend",
            "GN_05",
            {120: "ex05_mode1_gray.png"},
            setup_fn=lambda _o, m: (
                set_modifier_input(m, "Image", bpy.data.images["sample_portrait_gray.png"]),
                set_modifier_input(m, "Image Mode", 1),
            ),
        )
        _render_frames(
            "05_image_texture_bw_density.blend",
            "GN_05",
            {120: "ex05_mode2_grad.png"},
            setup_fn=lambda _o, m: (
                set_modifier_input(m, "Image", bpy.data.images["sample_portrait_gray.png"]),
                set_modifier_input(m, "Image Mode", 2),
            ),
        )

    if "06" in selected:
        _render_frames(
            "06_full_choreography_showcase.blend",
            "GN_06",
            {
                35: "ex06_act1_free.png",
                90: "ex06_act2_region.png",
                150: "ex06_act3_svg.png",
                210: "ex06_act4_gray.png",
            },
        )

    if "07" in selected:
        _render_multicam_frames(
            "07_3d_volumetric_and_camera_svg.blend",
            "GN_07",
            {
                98: [
                    ("Main_Camera", "ex07_vol_hero.png"),
                    ("Side_3Q_Camera", "ex07_vol_side3q.png"),
                    ("Top_Camera", "ex07_vol_top.png"),
                ],
                172: [
                    ("Main_Camera", "ex07_svg3d_hero.png"),
                    ("Side_3Q_Camera", "ex07_svg3d_side3q.png"),
                    ("Top_Camera", "ex07_svg3d_top.png"),
                ],
            },
        )

    print("All proof frames rendered into", RAW_DIR)


if __name__ == "__main__":
    main()
