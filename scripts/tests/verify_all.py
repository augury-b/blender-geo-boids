"""Headless numerical verification suite and real Blender 5.2.6 performance benchmarks."""

import json
import math
import sys
import time
from pathlib import Path

import bpy
import mathutils
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.lib.node_layout import set_modifier_input, validate_tree

BLEND_DIR = REPO_ROOT / "blend"
ASSETS_DIR = REPO_ROOT / "assets"
BENCH_OUT = REPO_ROOT / "scripts" / "tests" / "benchmark_results.json"
VERIFY_OUT = REPO_ROOT / "scripts" / "tests" / "verification_report.json"


def _load_image_luma_array(path: Path) -> np.ndarray:
    """Load an image into a (H, W) float32 array in Blender's bottom-up row order (row 0 = v=0)."""
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    rgba = buf.reshape((h, w, 4))
    luma = 0.2126 * rgba[:, :, 0] + 0.7152 * rgba[:, :, 1] + 0.0722 * rgba[:, :, 2]
    return luma


def _find_boids_mod(prefix: str):
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type == "NODES" and mod.node_group and mod.node_group.name.startswith(prefix):
                return obj, mod
    raise RuntimeError(f"Could not find modifier with node_group starting '{prefix}'")


def _eval_points(obj) -> dict:
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    eg = ev.evaluated_geometry()
    pc = eg.pointcloud
    if pc is None or len(pc.points) == 0:
        raise RuntimeError(f"Object '{obj.name}' has no evaluated pointcloud points!")
    n = len(pc.points)
    pos = np.empty(n * 3, dtype=np.float32)
    pc.points.foreach_get("co", pos)
    pos = pos.reshape((n, 3))

    attrs = {}
    for attr_name in ("velocity", "boid_luma", "boid_state_weight"):
        if attr_name in pc.attributes:
            a = pc.attributes[attr_name]
            if a.data_type == "FLOAT_VECTOR":
                arr = np.empty(n * 3, dtype=np.float32)
                a.data.foreach_get("vector", arr)
                attrs[attr_name] = arr.reshape((n, 3))
            elif a.data_type == "FLOAT":
                arr = np.empty(n, dtype=np.float32)
                a.data.foreach_get("value", arr)
                attrs[attr_name] = arr

    assert np.all(np.isfinite(pos)), f"Non-finite positions detected on {obj.name}!"
    if "velocity" in attrs:
        assert np.all(np.isfinite(attrs["velocity"])), f"Non-finite velocity detected on {obj.name}!"
    return {"pos": pos, **attrs}


def _step_range(start: int, end: int, obj, capture_frames: set):
    snapshots = {}
    scene = bpy.context.scene
    if start == 1:
        scene.frame_set(0)
    for f in range(start, end + 1):
        scene.frame_set(f)
        if f in capture_frames:
            snapshots[f] = _eval_points(obj)
    return snapshots


def _check_instances_nonempty(obj, mod, frame: int) -> int:
    set_modifier_input(mod, "Output Instances", True)
    bpy.context.scene.frame_set(frame)
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    eg = ev.evaluated_geometry()
    inst_pc = eg.instances_pointcloud()
    cnt = len(inst_pc.points) if inst_pc is not None else 0
    assert cnt > 0, f"Expected instanced geometry on {obj.name} at frame {frame}"
    return cnt


def _eval_svg_cloud_points(svg_col_name: str, target_size: float, fill_mode: bool) -> np.ndarray:
    """Evaluate BOID_Target_SVG_Curve directly in-memory to compute ground-truth Chamfer error."""
    svg_col = bpy.data.collections[svg_col_name]
    ng = bpy.data.node_groups.new("_TmpSVGCheck", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ci = ng.nodes.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = svg_col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = False
    rl = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.new(ci.outputs["Instances"], rl.inputs["Geometry"])
    grp = ng.nodes.new("GeometryNodeGroup")
    grp.node_tree = bpy.data.node_groups["BOID_Target_SVG_Curve"]
    grp.inputs["Target Size"].default_value = target_size
    grp.inputs["Fill Mode"].default_value = fill_mode
    grp.inputs["Outline Count"].default_value = 2600
    grp.inputs["Fill Density"].default_value = 160.0
    grp.inputs["Z Thickness"].default_value = 0.25
    ng.links.new(rl.outputs["Geometry"], grp.inputs["SVG Geometry"])
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(grp.outputs["Target Points"], go.inputs["Geometry"])

    tmp = bpy.data.objects.new("_TmpSVGObj", bpy.data.meshes.new("_TmpSVGMesh"))
    bpy.context.scene.collection.objects.link(tmp)
    m = tmp.modifiers.new("Tmp", "NODES")
    m.node_group = ng
    res = _eval_points(tmp)["pos"]
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.node_groups.remove(ng)
    return res


def _chamfer_distances(a: np.ndarray, b: np.ndarray):
    kd_b = KDTree(len(b))
    for i, p in enumerate(b):
        kd_b.insert(mathutils.Vector(p), i)
    kd_b.balance()
    d_a2b = np.array([kd_b.find(mathutils.Vector(p))[2] for p in a], dtype=np.float32)

    kd_a = KDTree(len(a))
    for i, p in enumerate(a):
        kd_a.insert(mathutils.Vector(p), i)
    kd_a.balance()
    d_b2a = np.array([kd_a.find(mathutils.Vector(p))[2] for p in b], dtype=np.float32)
    return float(d_a2b.mean()), float(d_b2a.mean())


def _sample_image_luma(img_arr: np.ndarray, pos_xz: np.ndarray, width: float, aspect: float = 1.0):
    h_px, w_px = img_arr.shape
    height = width / aspect
    u = pos_xz[:, 0] / width + 0.5
    v = pos_xz[:, 2] / height + 0.5
    inside = (u >= 0.0) & (u <= 1.0) & (v >= 0.0) & (v <= 1.0)
    ix = np.clip((u * (w_px - 1)).astype(np.int32), 0, w_px - 1)
    # Blender image pixels are bottom-up: row 0 is v=0, row h-1 is v=1
    iy = np.clip((v * (h_px - 1)).astype(np.int32), 0, h_px - 1)
    vals = np.where(inside, img_arr[iy, ix], 0.0)
    return vals


def _downsample_block_mean(img_arr: np.ndarray, bins: int = 16) -> np.ndarray:
    h, w = img_arr.shape
    bh, bw = h // bins, w // bins
    cropped = img_arr[: bh * bins, : bw * bins]
    return cropped.reshape(bins, bh, bins, bw).mean(axis=(1, 3))


def verify_all_trees():
    blends = sorted(BLEND_DIR.glob("*.blend"))
    for blend_path in blends:
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        for ng in bpy.data.node_groups:
            if ng.bl_idname == "GeometryNodeTree":
                validate_tree(ng)
    print(f"[PASS] All {len(blends)} .blend files validated cleanly (0 undefined nodes, 0 invalid links).")


def verify_ex01() -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "01_point_integrator.blend"))
    obj, mod = _find_boids_mod("GN_01")
    set_modifier_input(mod, "Output Instances", False)
    snaps = _step_range(1, 120, obj, {1, 60, 120})
    d120 = snaps[120]
    speeds = np.linalg.norm(d120["velocity"], axis=1)
    radii = np.linalg.norm(d120["pos"], axis=1)
    inside_pct = float(np.mean(radii <= 14.0) * 100.0)
    assert speeds.min() >= 3.85 and speeds.max() <= 9.15, f"Speed out of bounds: {speeds.min()}..{speeds.max()}"
    assert inside_pct >= 95.0, f"Too many out of bounds: {inside_pct}%"
    inst_cnt = _check_instances_nonempty(obj, mod, 120)
    res = {"min_speed": float(speeds.min()), "max_speed": float(speeds.max()), "inside_bounds_pct": inside_pct, "instances": inst_cnt}
    print("[PASS] Ex 01:", res)
    return res


def verify_ex02_and_benchmark() -> tuple:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "02_classic_boids_core.blend"))
    obj, mod = _find_boids_mod("GN_02")
    set_modifier_input(mod, "Output Instances", False)
    snaps = _step_range(1, 120, obj, {1, 60, 100, 120})

    def polarization(vel):
        norms = np.linalg.norm(vel, axis=1, keepdims=True)
        u = vel / np.maximum(norms, 1e-6)
        return float(np.linalg.norm(u.mean(axis=0)))

    def local_alignment(pos, vel, k=6):
        norms = np.linalg.norm(vel, axis=1, keepdims=True)
        u = vel / np.maximum(norms, 1e-6)
        kd = KDTree(len(pos))
        for i, pt in enumerate(pos):
            kd.insert(mathutils.Vector(pt), i)
        kd.balance()
        dots = []
        for i, pt in enumerate(pos):
            nbs = [idx for _l, idx, _d in kd.find_n(mathutils.Vector(pt), k) if idx != i]
            dots.append(float(np.dot(u[i], u[nbs].mean(axis=0))))
        return float(np.mean(dots))

    phi_1 = polarization(snaps[1]["velocity"])
    phi_100 = polarization(snaps[100]["velocity"])
    loc_1 = local_alignment(snaps[1]["pos"], snaps[1]["velocity"])
    loc_100 = local_alignment(snaps[100]["pos"], snaps[100]["velocity"])
    assert phi_100 > phi_1 and loc_100 > 0.70, f"Alignment did not rise cleanly: phi={phi_1:.3f}->{phi_100:.3f}, loc={loc_1:.3f}->{loc_100:.3f}"

    # Verify Exact O(N^2) toggle works cleanly
    set_modifier_input(mod, "Use Exact O(N^2)", True)
    set_modifier_input(mod, "Count", 200)
    snaps_ex = _step_range(1, 20, obj, {20})
    assert len(snaps_ex[20]["pos"]) == 200
    inst_cnt = _check_instances_nonempty(obj, mod, 20)

    # Real timed benchmarks (with Output Instances = True for realistic artist viewport playback!)
    bench = {"blender_version": bpy.app.version_string, "spatial_hash": [], "exact_repeat": []}
    for n in (200, 1000, 5000, 10000):
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "02_classic_boids_core.blend"))
        obj, mod = _find_boids_mod("GN_02")
        set_modifier_input(mod, "Use Exact O(N^2)", False)
        set_modifier_input(mod, "Count", n)
        set_modifier_input(mod, "Output Instances", True)
        deps = bpy.context.evaluated_depsgraph_get()
        for f in range(1, 6):
            bpy.context.scene.frame_set(f)
            obj.evaluated_get(deps).evaluated_geometry()
        t0 = time.perf_counter()
        for f in range(6, 16):
            bpy.context.scene.frame_set(f)
            obj.evaluated_get(deps).evaluated_geometry()
        t1 = time.perf_counter()
        ms = (t1 - t0) * 1000.0 / 10.0
        bench["spatial_hash"].append({"N": n, "ms_per_frame": round(ms, 2), "fps": round(1000.0 / max(ms, 1e-4), 1)})

    for n in (100, 200, 400):
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "02_classic_boids_core.blend"))
        obj, mod = _find_boids_mod("GN_02")
        set_modifier_input(mod, "Use Exact O(N^2)", True)
        set_modifier_input(mod, "Count", n)
        set_modifier_input(mod, "Output Instances", True)
        deps = bpy.context.evaluated_depsgraph_get()
        for f in range(1, 6):
            bpy.context.scene.frame_set(f)
            obj.evaluated_get(deps).evaluated_geometry()
        t0 = time.perf_counter()
        for f in range(6, 16):
            bpy.context.scene.frame_set(f)
            obj.evaluated_get(deps).evaluated_geometry()
        t1 = time.perf_counter()
        ms = (t1 - t0) * 1000.0 / 10.0
        bench["exact_repeat"].append({"N": n, "ms_per_frame": round(ms, 2), "fps": round(1000.0 / max(ms, 1e-4), 1)})

    BENCH_OUT.write_text(json.dumps(bench, indent=2), encoding="utf-8")
    res = {"phi_f1": round(phi_1, 3), "phi_f100": round(phi_100, 3), "loc_f1": round(loc_1, 3), "loc_f100": round(loc_100, 3), "exact_instances": inst_cnt, "bench": bench}
    print("[PASS] Ex 02 & Benchmarks:", json.dumps(res, indent=2))
    return res, bench


def verify_ex03() -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "03_regions_and_3d_shapes.blend"))
    obj, mod = _find_boids_mod("GN_03")
    set_modifier_input(mod, "Output Instances", False)
    snaps = _step_range(1, 180, obj, {95, 150, 180})

    deps = bpy.context.evaluated_depsgraph_get()
    reg_obj = bpy.data.objects["Region_Torus"]
    tgt_obj = bpy.data.objects["Target_Trefoil_Knot"]
    bvh_reg = BVHTree.FromObject(reg_obj, deps)
    bvh_tgt = BVHTree.FromObject(tgt_obj, deps)

    # Check Region containment at frame 95
    inv_reg = reg_obj.matrix_world.inverted()
    inside_or_margin = 0
    for p in snaps[95]["pos"]:
        lp = inv_reg @ mathutils.Vector(p)
        loc, norm, _idx, dist = bvh_reg.find_nearest(lp)
        sdist = (lp - loc).dot(norm)
        if sdist <= 0.65:
            inside_or_margin += 1
    reg_pct = 100.0 * inside_or_margin / len(snaps[95]["pos"])

    # Check 3D Shape convergence at frame 150
    inv_tgt = tgt_obj.matrix_world.inverted()
    dists_shape = []
    for p in snaps[150]["pos"]:
        lp = inv_tgt @ mathutils.Vector(p)
        _loc, _norm, _idx, dist = bvh_tgt.find_nearest(lp)
        dists_shape.append(dist)
    mean_shape_dist = float(np.mean(dists_shape))

    assert reg_pct >= 88.0, f"Region containment too low: {reg_pct:.1f}%"
    assert mean_shape_dist < 0.45, f"Shape convergence error too high: {mean_shape_dist:.3f}"
    inst_cnt = _check_instances_nonempty(obj, mod, 150)
    res = {"region_inside_pct": round(reg_pct, 1), "shape_mean_dist": round(mean_shape_dist, 3), "instances": inst_cnt}
    print("[PASS] Ex 03:", res)
    return res


def verify_ex04() -> dict:
    results = {}
    for label, fill_mode in (("filled", True), ("outline", False)):
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "04_svg_logo_formations.blend"))
        obj, mod = _find_boids_mod("GN_04")
        set_modifier_input(mod, "Fill Mode", fill_mode)
        set_modifier_input(mod, "Output Instances", False)
        snaps = _step_range(1, 160, obj, {118})
        pts = snaps[118]["pos"]
        ref = _eval_svg_cloud_points("SVG_Emblem_Source", 12.0, fill_mode)
        d_b2t, d_t2b = _chamfer_distances(pts, ref)
        span_x = float(pts[:, 0].max() - pts[:, 0].min())
        span_z = float(pts[:, 2].max() - pts[:, 2].min())
        assert d_b2t < 0.35 and d_t2b < 0.65, f"SVG {label} Chamfer error high: b2t={d_b2t:.3f}, t2b={d_t2b:.3f}"
        assert span_x > 8.5 and span_z > 8.5, f"SVG {label} span collapsed: {span_x:.2f} x {span_z:.2f}"
        results[label] = {"mean_b2t": round(d_b2t, 3), "mean_t2b": round(d_t2b, 3), "span_xz": [round(span_x, 2), round(span_z, 2)]}
    print("[PASS] Ex 04:", results)
    return results


def verify_ex05() -> dict:
    # Mode 0: Hard B&W Mask
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "05_image_texture_bw_density.blend"))
    bw_img = _load_image_luma_array(ASSETS_DIR / "sample_mask_bw.png")
    obj, mod = _find_boids_mod("GN_05")
    set_modifier_input(mod, "Image", bpy.data.images["sample_mask_bw.png"])
    set_modifier_input(mod, "Image Mode", 0)
    set_modifier_input(mod, "Output Instances", False)
    sn0 = _step_range(1, 130, obj, {120})
    p0 = sn0[120]["pos"]
    l0 = _sample_image_luma(bw_img, p0, 11.5)
    bw_hit_pct = float(np.mean(l0 > 0.5) * 100.0)
    has_top_star = int(np.sum(p0[:, 2] > 3.2))
    has_low_arcs = int(np.sum(p0[:, 2] < -2.2))
    assert bw_hit_pct >= 94.0, f"B&W mask accuracy too low: {bw_hit_pct:.1f}%"
    assert has_top_star >= 15 and has_low_arcs >= 40, f"Disconnected islands missed: star={has_top_star}, arcs={has_low_arcs}"

    # Mode 1: Continuous Grayscale Halftone
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "05_image_texture_bw_density.blend"))
    gray_img = _load_image_luma_array(ASSETS_DIR / "sample_portrait_gray.png")
    obj, mod = _find_boids_mod("GN_05")
    set_modifier_input(mod, "Image", bpy.data.images["sample_portrait_gray.png"])
    set_modifier_input(mod, "Image Mode", 1)
    set_modifier_input(mod, "Output Instances", False)
    sn1 = _step_range(1, 130, obj, {120})
    p1 = sn1[120]["pos"]
    luma_attr = sn1[120]["boid_luma"]
    assert luma_attr.min() < 0.45 and luma_attr.max() > 0.85, f"boid_luma stuck: {luma_attr.min():.3f}..{luma_attr.max():.3f}"

    bins = 16
    u = np.clip((p1[:, 0] / 11.5 + 0.5) * bins, 0, bins - 1e-4).astype(np.int32)
    v = np.clip((p1[:, 2] / 11.5 + 0.5) * bins, 0, bins - 1e-4).astype(np.int32)
    hist = np.zeros((bins, bins), dtype=np.float32)
    np.add.at(hist, (v, u), 1.0)
    down = _downsample_block_mean(gray_img, bins)
    corr = float(np.corrcoef(hist.ravel(), (down ** 1.45).ravel())[0, 1])
    assert corr > 0.72, f"Grayscale halftone correlation too low: r={corr:.3f}"

    # Mode 2: Live Image-Gradient Swarm
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "05_image_texture_bw_density.blend"))
    gray_img = _load_image_luma_array(ASSETS_DIR / "sample_portrait_gray.png")
    obj, mod = _find_boids_mod("GN_05")
    set_modifier_input(mod, "Image", bpy.data.images["sample_portrait_gray.png"])
    set_modifier_input(mod, "Image Mode", 2)
    set_modifier_input(mod, "Output Instances", False)
    sn2 = _step_range(1, 130, obj, {120})
    p2 = sn2[120]["pos"]
    sp2 = np.linalg.norm(sn2[120]["velocity"], axis=1)
    l2 = _sample_image_luma(gray_img, p2, 11.5)
    canvas_mean = float(gray_img.mean())
    swarm_mean = float(l2.mean())
    assert sp2.mean() > 3.5, f"Live gradient swarm stalled: mean_speed={sp2.mean():.2f}"
    assert swarm_mean > canvas_mean * 1.65, f"Gradient swarm not concentrating in bright zones: {swarm_mean:.3f} vs baseline {canvas_mean:.3f}"

    res = {
        "mode0_bw_hit_pct": round(bw_hit_pct, 1),
        "mode0_island_counts": {"top_star": has_top_star, "low_arcs": has_low_arcs},
        "mode1_pearson_r": round(corr, 3),
        "mode1_boid_luma_range": [round(float(luma_attr.min()), 3), round(float(luma_attr.max()), 3)],
        "mode2_mean_speed": round(float(sp2.mean()), 2),
        "mode2_luma_vs_baseline": [round(swarm_mean, 3), round(canvas_mean, 3)],
    }
    print("[PASS] Ex 05:", res)
    return res


def verify_ex06() -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "06_full_choreography_showcase.blend"))
    gray_img = _load_image_luma_array(ASSETS_DIR / "sample_portrait_gray.png")
    obj, mod = _find_boids_mod("GN_06")
    set_modifier_input(mod, "Output Instances", False)
    snaps = _step_range(1, 240, obj, {35, 90, 150, 210, 240})

    # Act 1: Free Flight
    sp_act1 = float(np.linalg.norm(snaps[35]["velocity"], axis=1).mean())
    assert sp_act1 > 5.0

    # Act 2: Torus Region
    deps = bpy.context.evaluated_depsgraph_get()
    reg_obj = bpy.data.objects["Region_Torus"]
    bvh_reg = BVHTree.FromObject(reg_obj, deps)
    inv_reg = reg_obj.matrix_world.inverted()
    inside = sum(
        1
        for p in snaps[90]["pos"]
        if (lambda lp: (lambda loc, n, _i, _d: (lp - loc).dot(n) <= 0.65)(*bvh_reg.find_nearest(lp)))(inv_reg @ mathutils.Vector(p))
    )
    reg_pct = 100.0 * inside / len(snaps[90]["pos"])
    assert reg_pct >= 85.0, f"Ex06 Act 2 Region containment low: {reg_pct:.1f}%"

    # Act 3: SVG Crest
    ref_svg = _eval_svg_cloud_points("SVG_Emblem_Source", 12.0, True)
    d_b2t, d_t2b = _chamfer_distances(snaps[150]["pos"], ref_svg)
    assert d_b2t < 0.35 and d_t2b < 0.65, f"Ex06 Act 3 SVG dist high: b2t={d_b2t:.3f}, t2b={d_t2b:.3f}"

    # Act 4: Grayscale Halftone
    p4 = snaps[210]["pos"]
    l4 = snaps[210]["boid_luma"]
    bins = 16
    u = np.clip((p4[:, 0] / 11.5 + 0.5) * bins, 0, bins - 1e-4).astype(np.int32)
    v = np.clip((p4[:, 2] / 11.5 + 0.5) * bins, 0, bins - 1e-4).astype(np.int32)
    hist = np.zeros((bins, bins), dtype=np.float32)
    np.add.at(hist, (v, u), 1.0)
    down = _downsample_block_mean(gray_img, bins)
    corr = float(np.corrcoef(hist.ravel(), (down ** 1.45).ravel())[0, 1])
    assert corr > 0.65 and l4.min() < 0.45, f"Ex06 Act 4 Grayscale low: r={corr:.3f}, min_luma={l4.min():.3f}"

    # Act 5: Release
    sp_act5 = float(np.linalg.norm(snaps[240]["velocity"], axis=1).mean())
    assert sp_act5 > 5.0

    inst_cnt = _check_instances_nonempty(obj, mod, 150)
    res = {
        "act1_speed": round(sp_act1, 2),
        "act2_region_pct": round(reg_pct, 1),
        "act3_svg_chamfer": [round(d_b2t, 3), round(d_t2b, 3)],
        "act4_gray_r": round(corr, 3),
        "act5_release_speed": round(sp_act5, 2),
        "instances": inst_cnt,
    }
    print("[PASS] Ex 06:", res)
    return res


def _eval_svg3d_focal_plane(cam_obj) -> np.ndarray:
    """Evaluate BOID_Target_SVG_Camera_3D with Depth Spread=0 to obtain ground-truth focal-plane XY coords."""
    svg_col = bpy.data.collections["SVG_Emblem_Source"]
    ng = bpy.data.node_groups.new("_TmpSVG3DCheck", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ci = ng.nodes.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = svg_col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = False
    rl = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.new(ci.outputs["Instances"], rl.inputs["Geometry"])
    grp = ng.nodes.new("GeometryNodeGroup")
    grp.node_tree = bpy.data.node_groups["BOID_Target_SVG_Camera_3D"]
    grp.inputs["Camera"].default_value = cam_obj
    grp.inputs["Fill Mode"].default_value = True
    grp.inputs["Fill Density"].default_value = 260.0
    grp.inputs["Focus Distance"].default_value = 24.63
    grp.inputs["Frame Fill"].default_value = 0.78
    grp.inputs["Depth Spread"].default_value = 0.0
    grp.inputs["Raw Jitter"].default_value = 0.0
    ng.links.new(rl.outputs["Geometry"], grp.inputs["SVG Geometry"])
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(grp.outputs["Target Points"], go.inputs["Geometry"])

    tmp = bpy.data.objects.new("_TmpSVG3DObj", bpy.data.meshes.new("_TmpSVG3DMesh"))
    bpy.context.scene.collection.objects.link(tmp)
    m = tmp.modifiers.new("Tmp", "NODES")
    m.node_group = ng
    world_pts = _eval_points(tmp)["pos"]
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.node_groups.remove(ng)

    cam_inv = cam_obj.matrix_world.inverted()
    cam_pts = np.array([cam_inv @ mathutils.Vector(p) for p in world_pts], dtype=np.float32)
    return np.column_stack([cam_pts[:, :2], np.zeros(len(cam_pts), dtype=np.float32)])


def verify_ex07() -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / "07_3d_volumetric_and_camera_svg.blend"))
    obj, mod = _find_boids_mod("GN_07")
    set_modifier_input(mod, "Output Instances", False)
    snaps = _step_range(1, 175, obj, {98, 172})

    # Act 2 (f=98): True 3D Solid Volumetric Mesh (Target_Hopf_Link)
    p98 = snaps[98]["pos"]
    span_xyz = [float(p98[:, i].max() - p98[:, i].min()) for i in range(3)]
    assert all(s >= 7.0 for s in span_xyz), f"Ex07 Act 2 3D volume span too small: {span_xyz}"

    deps = bpy.context.evaluated_depsgraph_get()
    mesh_obj = bpy.data.objects["Target_Hopf_Link"]
    bvh_mesh = BVHTree.FromObject(mesh_obj, deps)
    inv_mesh = mesh_obj.matrix_world.inverted()
    sdists = np.array(
        [
            (lambda lp: (lambda loc, n, _i, _d: (lp - loc).dot(n))(*bvh_mesh.find_nearest(lp)))(inv_mesh @ mathutils.Vector(p))
            for p in p98
        ],
        dtype=np.float32,
    )
    inside_pct = float(np.mean(sdists <= 0.35) * 100.0)
    deep_interior_pct = float(np.mean(sdists <= -0.30) * 100.0)
    assert inside_pct >= 90.0, f"Ex07 Act 2 volume containment too low: {inside_pct:.1f}%"
    assert deep_interior_pct >= 35.0, f"Ex07 Act 2 solid interior fill too shallow: {deep_interior_pct:.1f}%"

    # Act 3 (f=172): 3D Camera-Perspective SVG Frustum Cone
    p172 = snaps[172]["pos"]
    cam = bpy.data.objects["Main_Camera"]
    cam_inv = cam.matrix_world.inverted()
    cam_pts = np.array([cam_inv @ mathutils.Vector(p) for p in p172], dtype=np.float32)
    depths = -cam_pts[:, 2]
    assert np.all(depths > 5.0), f"Ex07 Act 3 birds behind/too close to lens: min_depth={depths.min():.2f}"
    depth_span = float(depths.max() - depths.min())
    assert depth_span >= 14.0, f"Ex07 Act 3 3D SVG depth span collapsed to 2D plane: {depth_span:.2f} m"

    # Perspective pinhole projection back onto the Focus Distance (24.63 m) focal plane
    proj_xy = cam_pts[:, :2] * (24.63 / depths[:, None])
    proj_pts = np.column_stack([proj_xy, np.zeros(len(proj_xy), dtype=np.float32)])
    ref_focal = _eval_svg3d_focal_plane(cam)
    proj_b2t, proj_t2b = _chamfer_distances(proj_pts, ref_focal)
    assert proj_b2t < 0.35 and proj_t2b < 0.65, f"Ex07 Act 3 perspective lock error: b2t={proj_b2t:.3f}, t2b={proj_t2b:.3f}"

    inst_cnt = _check_instances_nonempty(obj, mod, 172)
    assert inst_cnt == 2600, f"Expected 2600 instances in Ex07, got {inst_cnt}"
    res = {
        "act2_span_xyz": [round(s, 2) for s in span_xyz],
        "act2_inside_pct": round(inside_pct, 1),
        "act2_deep_interior_pct": round(deep_interior_pct, 1),
        "act3_depth_span": round(depth_span, 2),
        "act3_proj_chamfer": [round(proj_b2t, 3), round(proj_t2b, 3)],
        "instances": inst_cnt,
    }
    print("[PASS] Ex 07:", res)
    return res


def main():
    verify_all_trees()
    r1 = verify_ex01()
    r2, bench = verify_ex02_and_benchmark()
    r3 = verify_ex03()
    r4 = verify_ex04()
    r5 = verify_ex05()
    r6 = verify_ex06()
    r7 = verify_ex07()
    report = {"ex01": r1, "ex02": r2, "ex03": r3, "ex04": r4, "ex05": r5, "ex06": r6, "ex07": r7, "benchmark": bench}
    VERIFY_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("=== ALL VERIFICATION INVARIANTS PASSED! ===")


if __name__ == "__main__":
    main()
