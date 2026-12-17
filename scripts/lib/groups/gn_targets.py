"""Spatial target generators, region containment, image gradient field, spatial pairing, and Arrive steering."""

import math
import bpy
from ..node_layout import NodeBuilder, mark_as_asset, validate_tree


def _get_or_new_tree(name: str) -> bpy.types.NodeTree:
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    return bpy.data.node_groups.new(name, "GeometryNodeTree")


def _build_spatial_sort_key(b: NodeBuilder, frame, x: float, y: float, pos_sock, scale_sock):
    """Quantize 3D position into a single scalar sort weight (X-major, Z-minor, Y-depth)."""
    p_scaled = b.vmath("SCALE", x, y, frame=frame, label="Pos * SortScale", a=pos_sock, scale=scale_sock)
    g = b.vmath("FLOOR", x + 180, y, frame=frame, label="Quantize Grid", a=(p_scaled, "Vector"))
    sep = b.add("ShaderNodeSeparateXYZ", x + 360, y, frame=frame, label="SeparateXYZ", inputs={"Vector": (g, "Vector")})
    kx = b.math("MULTIPLY", x + 540, y + 100, frame=frame, label="2048 * qx", a=(sep, "X"), b=2048.0)
    kz = b.math("MULTIPLY", x + 540, y - 40, frame=frame, label="32 * qz", a=(sep, "Z"), b=32.0)
    kxz = b.math("ADD", x + 710, y + 40, frame=frame, label="kx + kz", a=(kx, "Value"), b=(kz, "Value"))
    kxyz = b.math("ADD", x + 880, y - 20, frame=frame, label="Spatial Sort Key", a=(kxz, "Value"), b=(sep, "Y"))
    return kxyz


def build_pair_targets_spatial(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Pair_Targets_Spatial")
    b = NodeBuilder(tree)

    b.add_input("Target Points", "NodeSocketGeometry")
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_output("Sorted Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_sort = b.add_frame("Spatial Quantization & Sort Elements", "targets")

    gi = b.add("NodeGroupInput", -600, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 720, 0, frame=f_sort)

    pos = b.add("GeometryNodeInputPosition", -600, -180, frame=f_in, label="Point Position")
    key = _build_spatial_sort_key(b, f_sort, -360, -180, (pos, "Position"), (gi, "Sort Scale"))
    sort_n = b.add(
        "GeometryNodeSortElements",
        520,
        40,
        frame=f_sort,
        label="Sort Target Points",
        props={"domain": "POINT"},
        inputs={"Geometry": (gi, "Target Points"), "Sort Weight": (key, "Value")},
    )
    b.link(sort_n, "Geometry", go, "Sorted Points")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Sort a target point cloud along a quantized 3D spatial key to minimize crossing.", ["boids", "targets", "sort"])
    return tree


def build_assign_spatial_targets(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Assign_Spatial_Targets")
    b = NodeBuilder(tree)

    b.add_input("Boids", "NodeSocketGeometry")
    b.add_input("Target Active", "NodeSocketBool", False)
    b.add_input("Was Active", "NodeSocketBool", False)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)

    b.add_output("Boids", "NodeSocketGeometry")
    b.add_output("Was Active", "NodeSocketBool")

    f_in = b.add_frame("Inputs", "inputs")
    f_trig = b.add_frame("One-Shot Spatial Index Assignment on Transition", "mixer")

    gi = b.add("NodeGroupInput", -620, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1120, 0, frame=f_trig)

    not_was = b.bmath("NOT", -380, -160, frame=f_trig, label="NOT WasActive", a=(gi, "Was Active"))
    entering = b.bmath("AND", -180, -120, frame=f_trig, label="Entering Target?", a=(gi, "Target Active"), b=(not_was, "Boolean"))

    pos = b.add("GeometryNodeInputPosition", -620, 220, frame=f_in, label="Boid Position")
    key = _build_spatial_sort_key(b, f_trig, -380, 220, (pos, "Position"), (gi, "Sort Scale"))
    sorted_boids = b.add(
        "GeometryNodeSortElements",
        520,
        200,
        frame=f_trig,
        label="Sort Boids Spatially",
        props={"domain": "POINT"},
        inputs={"Geometry": (gi, "Boids"), "Sort Weight": (key, "Value")},
    )
    idx = b.add("GeometryNodeInputIndex", 520, 40, frame=f_trig, label="Sorted Index")
    stored = b.add(
        "GeometryNodeStoreNamedAttribute",
        720,
        160,
        frame=f_trig,
        label="Assign target_idx",
        props={"data_type": "INT", "domain": "POINT"},
        inputs={"Geometry": (sorted_boids, "Geometry"), "Name": "target_idx", "Value": (idx, "Index")},
    )
    out_geo = b.switch(
        "GEOMETRY",
        920,
        60,
        frame=f_trig,
        label="Only Sort on Entry Frame",
        cond=(entering, "Boolean"),
        false_val=(gi, "Boids"),
        true_val=(stored, "Geometry"),
    )

    b.link(out_geo, "Output", go, "Boids")
    b.link(gi, "Target Active", go, "Was Active")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Assign persistent spatially sorted target_idx on entry into target formation.", ["boids", "targets", "pairing"])
    return tree


def build_force_region_contain(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Region_Contain")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Region Mesh", "NodeSocketGeometry")
    b.add_input("Margin", "NodeSocketFloat", 0.55, min_value=0.0, max_value=10.0)
    b.add_input("Contain Strength", "NodeSocketFloat", 20.0, min_value=0.0, max_value=200.0)
    b.add_input("Swirl Strength", "NodeSocketFloat", 4.5, min_value=-50.0, max_value=50.0)
    b.add_input("Region Weight", "NodeSocketFloat", 1.0, min_value=0.0, max_value=10.0)

    b.add_output("Region Force", "NodeSocketVector")
    b.add_output("Signed Distance", "NodeSocketFloat")
    b.add_output("Is Inside", "NodeSocketBool")

    f_in = b.add_frame("Inputs", "inputs")
    f_sdf = b.add_frame("Signed Surface Proximity", "targets")
    f_frc = b.add_frame("Restoring Wall + Interior Swirl", "targets")

    gi = b.add("NodeGroupInput", -820, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1220, 0, frame=f_frc)

    prox = b.add(
        "GeometryNodeProximity",
        -560,
        180,
        frame=f_sdf,
        label="Nearest Surface Point",
        props={"target_element": "FACES"},
        inputs={"Geometry": (gi, "Region Mesh"), "Sample Position": (gi, "Position")},
    )
    in_n = b.add("GeometryNodeInputNormal", -780, -140, frame=f_sdf, label="Mesh Normal")
    surf_n = b.add(
        "GeometryNodeSampleNearestSurface",
        -560,
        -80,
        frame=f_sdf,
        label="Sample Surface Normal",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Mesh": (gi, "Region Mesh"), "Value": (in_n, "Normal"), "Sample Position": (gi, "Position")},
    )
    n_unit = b.vmath("NORMALIZE", -340, -80, frame=f_sdf, label="Unit Normal", a=(surf_n, "Value"))

    diff = b.vmath("SUBTRACT", -340, 180, frame=f_sdf, label="Pos - Closest", a=(gi, "Position"), b=(prox, "Position"))
    sdist = b.vmath("DOT_PRODUCT", -140, 100, frame=f_sdf, label="Signed Distance", a=(diff, "Vector"), b=(n_unit, "Vector"))
    is_inside = b.cmp("FLOAT", "LESS_THAN", 60, 220, frame=f_sdf, label="SignedDist < 0", a=(sdist, "Value"), b=0.0)

    # Penetration depth >= 0 when outside or within Margin inside
    pen_raw = b.math("ADD", 60, 20, frame=f_frc, label="SignedDist + Margin", a=(sdist, "Value"), b=(gi, "Margin"))
    pen = b.math("MAXIMUM", 240, 20, frame=f_frc, label="Penetration >= 0", a=(pen_raw, "Value"), b=0.0)
    max_pull = b.math("MULTIPLY", 240, -140, frame=f_frc, label="Max Pull Cap", a=(gi, "Contain Strength"), b=3.5)
    pull_mag = b.math("MINIMUM", 440, -20, frame=f_frc, label="Clamped Pull", a=b.math("MULTIPLY", 340, 20, frame=f_frc, label="Pen * Contain", a=(pen, "Value"), b=(gi, "Contain Strength")), b=(max_pull, "Value"))

    # If outside (sdist > 0), pull directly toward closest_pos; if near wall inside, push along -n_unit
    to_wall = b.vmath("NORMALIZE", 60, 360, frame=f_frc, label="Dir to Closest", a=b.vmath("SUBTRACT", -140, 360, frame=f_frc, label="Closest - Pos", a=(prox, "Position"), b=(gi, "Position")))
    neg_n = b.vmath("SCALE", 60, -220, frame=f_frc, label="-Normal", a=(n_unit, "Vector"), scale=-1.0)
    is_outside = b.cmp("FLOAT", "GREATER_THAN", 240, 340, frame=f_frc, label="Outside?", a=(sdist, "Value"), b=0.0)
    inward_dir = b.switch("VECTOR", 440, 220, frame=f_frc, label="Inward Direction", cond=(is_outside, "Result"), false_val=(neg_n, "Vector"), true_val=(to_wall, "Vector"))
    pull_vec = b.vmath("SCALE", 640, 140, frame=f_frc, label="Restoring Force", a=(inward_dir, "Output"), scale=(pull_mag, "Value"))

    # Swirl force around Z axis when near/inside region
    tan_raw = b.vmath("CROSS_PRODUCT", 60, -380, frame=f_frc, label="N x (0,0,1)", a=(n_unit, "Vector"), b=(0.0, 0.0, 1.0))
    tan_len = b.vmath("LENGTH", 240, -380, frame=f_frc, label="|Tangent|", a=(tan_raw, "Vector"))
    tan_safe = b.switch("VECTOR", 440, -380, frame=f_frc, label="Safe Tangent", cond=b.cmp("FLOAT", "LESS_THAN", 340, -480, frame=f_frc, a=(tan_len, "Value"), b=1e-4), false_val=b.vmath("NORMALIZE", 340, -320, frame=f_frc, a=(tan_raw, "Vector")), true_val=(1.0, 0.0, 0.0))
    near_reg = b.cmp("FLOAT", "LESS_THAN", 440, -240, frame=f_frc, label="Inside / Near Region", a=(sdist, "Value"), b=b.math("MULTIPLY", 240, -260, frame=f_frc, a=(gi, "Margin"), b=2.0))
    swirl_vec = b.switch("VECTOR", 640, -240, frame=f_frc, label="Swirl Force", cond=(near_reg, "Result"), false_val=(0.0, 0.0, 0.0), true_val=b.vmath("SCALE", 540, -340, frame=f_frc, a=(tan_safe, "Output"), scale=(gi, "Swirl Strength")))

    comb = b.vmath("ADD", 840, 40, frame=f_frc, label="Pull + Swirl", a=(pull_vec, "Vector"), b=(swirl_vec, "Output"))
    w_valid = b.math("MULTIPLY", 840, -140, frame=f_frc, label="Weight * Valid", a=(gi, "Region Weight"), b=(prox, "Is Valid"))
    final_f = b.vmath("SCALE", 1020, 40, frame=f_frc, label="Region Force", a=(comb, "Vector"), scale=(w_valid, "Value"))

    b.link(final_f, "Vector", go, "Region Force")
    b.link(sdist, "Value", go, "Signed Distance")
    b.link(is_inside, "Result", go, "Is Inside")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Keep boids flocking inside an arbitrary 3D mesh volume via signed distance + swirl.", ["boids", "targets", "region"])
    return tree


def build_target_mesh(sort_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Target_Mesh")
    b = NodeBuilder(tree)

    b.add_input("Target Mesh", "NodeSocketGeometry")
    b.add_input("Target Scale", "NodeSocketFloat", 1.0, min_value=0.05, max_value=50.0)
    b.add_input("Point Density", "NodeSocketFloat", 140.0, min_value=1.0, max_value=5000.0)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Seed", "NodeSocketInt", 11)
    b.add_output("Target Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_dist = b.add_frame("Mesh Surface Sampling & Spatial Sort", "targets")

    gi = b.add("NodeGroupInput", -600, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 680, 0, frame=f_dist)

    sc_vec = b.add("ShaderNodeCombineXYZ", -360, -140, frame=f_dist, label="Uniform Scale", inputs={"X": (gi, "Target Scale"), "Y": (gi, "Target Scale"), "Z": (gi, "Target Scale")})
    xform = b.add("GeometryNodeTransform", -160, 80, frame=f_dist, label="Scale Target Mesh", inputs={"Geometry": (gi, "Target Mesh"), "Scale": (sc_vec, "Vector")})
    dist = b.add("GeometryNodeDistributePointsOnFaces", 80, 80, frame=f_dist, label="Distribute Surface Points", props={"distribute_method": "RANDOM"}, inputs={"Mesh": (xform, "Geometry"), "Density": (gi, "Point Density"), "Seed": (gi, "Seed")})
    st_luma = b.add("GeometryNodeStoreNamedAttribute", 280, 80, frame=f_dist, label="Store target_luma=1", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (dist, "Points"), "Name": "target_luma", "Value": 1.0})
    sorted_pts = b.group(sort_group, 480, 80, frame=f_dist, label="Sort Targets", inputs={"Target Points": (st_luma, "Geometry"), "Sort Scale": (gi, "Sort Scale")})
    b.link(sorted_pts, "Sorted Points", go, "Target Points")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Sample and spatially sort target points across any 3D mesh surface.", ["boids", "targets", "mesh"])
    return tree


def build_target_svg_curve(sort_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Target_SVG_Curve")
    b = NodeBuilder(tree)

    b.add_input("SVG Geometry", "NodeSocketGeometry")
    b.add_input("Target Size", "NodeSocketFloat", 10.0, min_value=0.5, max_value=100.0)
    b.add_input("Fill Mode", "NodeSocketBool", True, description="True = Filled Silhouette, False = Stroke Outline")
    b.add_input("Outline Count", "NodeSocketInt", 2600, min_value=10, max_value=50000)
    b.add_input("Fill Density", "NodeSocketFloat", 260.0, min_value=1.0, max_value=5000.0)
    b.add_input("Z Thickness", "NodeSocketFloat", 0.25, min_value=0.0, max_value=10.0)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Seed", "NodeSocketInt", 21)
    b.add_output("Target Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_norm = b.add_frame("Auto-Center & Normalize SVG in XY", "targets")
    f_mode = b.add_frame("Outline Mode vs Filled Silhouette Mode", "targets")
    f_pose = b.add_frame("Depth Thickness, Stand Upright XZ & Sort", "targets")

    gi = b.add("NodeGroupInput", -1040, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1360, 0, frame=f_pose)

    bb = b.add("GeometryNodeBoundBox", -780, 180, frame=f_norm, label="SVG Bounding Box", inputs={"Geometry": (gi, "SVG Geometry"), "Use Radius": False})
    ctr = b.vmath("SCALE", -560, 220, frame=f_norm, label="Center = 0.5*(Min+Max)", a=b.vmath("ADD", -660, 220, frame=f_norm, a=(bb, "Min"), b=(bb, "Max")), scale=0.5)
    neg_ctr = b.vmath("SCALE", -380, 220, frame=f_norm, label="-Center", a=(ctr, "Vector"), scale=-1.0)
    ext = b.vmath("SUBTRACT", -560, 40, frame=f_norm, label="Extents = Max - Min", a=(bb, "Max"), b=(bb, "Min"))
    sep_e = b.add("ShaderNodeSeparateXYZ", -380, 40, frame=f_norm, label="Separate Extents", inputs={"Vector": (ext, "Vector")})
    max_dim = b.math("MAXIMUM", -200, 40, frame=f_norm, label="Max(W, H, 1e-4)", a=b.math("MAXIMUM", -290, 80, frame=f_norm, a=(sep_e, "X"), b=(sep_e, "Y")), b=1e-4)
    sc = b.math("DIVIDE", -20, 40, frame=f_norm, label="TargetSize / MaxDim", a=(gi, "Target Size"), b=(max_dim, "Value"))
    sc_vec = b.add("ShaderNodeCombineXYZ", 140, 40, frame=f_norm, label="Uniform Scale", inputs={"X": (sc, "Value"), "Y": (sc, "Value"), "Z": (sc, "Value")})

    xf_center = b.add("GeometryNodeTransform", -200, 220, frame=f_norm, label="Center SVG at Origin", inputs={"Geometry": (gi, "SVG Geometry"), "Translation": (neg_ctr, "Vector")})
    xf_norm = b.add("GeometryNodeTransform", 280, 200, frame=f_norm, label="Normalize XY Scale", inputs={"Geometry": (xf_center, "Geometry"), "Scale": (sc_vec, "Vector")})

    # Branch A: Outline Mode (Uniform arc-length resample across all splines -> Curve to Points)
    clen = b.add("GeometryNodeCurveLength", 300, 420, frame=f_mode, label="Total Arc Length", inputs={"Curve": (xf_norm, "Geometry")})
    safe_cnt = b.math("MAXIMUM", 300, 320, frame=f_mode, label="max(Count, 1)", a=(gi, "Outline Count"), b=1.0)
    step_len = b.math("MAXIMUM", 430, 380, frame=f_mode, label="Step = Len / Count", a=b.math("DIVIDE", 380, 420, frame=f_mode, a=(clen, "Length"), b=(safe_cnt, "Value")), b=0.004)
    resamp = b.add(
        "GeometryNodeResampleCurve",
        540,
        300,
        frame=f_mode,
        label="Uniform Arc-Length Resample",
        inputs={"Curve": (xf_norm, "Geometry"), "Mode": "Length", "Length": (step_len, "Value")},
    )
    c2p = b.add("GeometryNodeCurveToPoints", 720, 300, frame=f_mode, label="Outline Points", props={"mode": "EVALUATED"}, inputs={"Curve": (resamp, "Curve")})

    # Branch B: Filled Silhouette Mode (MUST run while SVG is still in XY plane!)
    fill_c = b.add(
        "GeometryNodeFillCurve",
        500,
        60,
        frame=f_mode,
        label="Fill SVG Curve (XY)",
        inputs={"Curve": (xf_norm, "Geometry"), "Mode": "Triangles", "Fill Rule": "Even-Odd"},
    )
    dist_f = b.add(
        "GeometryNodeDistributePointsOnFaces",
        700,
        60,
        frame=f_mode,
        label="Area-Weighted Fill Points",
        props={"distribute_method": "RANDOM"},
        inputs={"Mesh": (fill_c, "Mesh"), "Density": (gi, "Fill Density"), "Seed": (gi, "Seed")},
    )

    sw_pts = b.switch("GEOMETRY", 880, 180, frame=f_mode, label="Outline vs Fill", cond=(gi, "Fill Mode"), false_val=(c2p, "Points"), true_val=(dist_f, "Points"))

    # Add Z scatter before rotating +90 deg X into upright XZ
    rz = b.add(
        "FunctionNodeRandomValue",
        700,
        -160,
        frame=f_pose,
        label="Random Depth Offset",
        props={"data_type": "FLOAT"},
        inputs={"Min": -0.5, "Max": 0.5, "Seed": (gi, "Seed")},
    )
    dz = b.math("MULTIPLY", 880, -160, frame=f_pose, label="* Z Thickness", a=(rz, "Value"), b=(gi, "Z Thickness"))
    off_z = b.add("ShaderNodeCombineXYZ", 1040, -160, frame=f_pose, label="Depth Offset", inputs={"Z": (dz, "Value")})
    set_d = b.add("GeometryNodeSetPosition", 1040, 120, frame=f_pose, label="Apply Depth", inputs={"Geometry": (sw_pts, "Output"), "Offset": (off_z, "Vector")})

    stand_xz = b.add(
        "GeometryNodeTransform",
        1180,
        120,
        frame=f_pose,
        label="Rotate +90X (Upright XZ)",
        inputs={"Geometry": (set_d, "Geometry"), "Rotation": (math.pi * 0.5, 0.0, 0.0)},
    )
    st_luma = b.add("GeometryNodeStoreNamedAttribute", 1180, -60, frame=f_pose, label="Store target_luma=1", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (stand_xz, "Geometry"), "Name": "target_luma", "Value": 1.0})
    sorted_pts = b.group(sort_group, 1280, 40, frame=f_pose, label="Sort SVG Targets", inputs={"Target Points": (st_luma, "Geometry"), "Sort Scale": (gi, "Sort Scale")})

    b.link(sorted_pts, "Sorted Points", go, "Target Points")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Normalize any SVG curve geometry and sample points in Outline or Filled Silhouette mode.", ["boids", "targets", "svg"])
    return tree


def _build_luma_tap(b: NodeBuilder, frame, x: float, y: float, img_sock, uv_sock, invert_sock, label_prefix: str):
    tex = b.add(
        "GeometryNodeImageTexture",
        x,
        y,
        frame=frame,
        label=f"{label_prefix} Sample",
        props={"extension": "CLIP", "interpolation": "Linear"},
        inputs={"Image": img_sock, "Vector": uv_sock},
    )
    sep = b.add("FunctionNodeSeparateColor", x + 190, y, frame=frame, label=f"{label_prefix} RGB", inputs={"Color": (tex, "Color")})
    l_r = b.math("MULTIPLY", x + 360, y + 60, frame=frame, label="0.2126*R", a=(sep, "Red"), b=0.2126)
    l_g = b.math("MULTIPLY", x + 360, y - 40, frame=frame, label="0.7152*G", a=(sep, "Green"), b=0.7152)
    l_b = b.math("MULTIPLY", x + 360, y - 140, frame=frame, label="0.0722*B", a=(sep, "Blue"), b=0.0722)
    l_rg = b.math("ADD", x + 520, y + 20, frame=frame, label="R + G", a=(l_r, "Value"), b=(l_g, "Value"))
    l_raw = b.math("ADD", x + 660, y - 40, frame=frame, label="Luma Raw", a=(l_rg, "Value"), b=(l_b, "Value"))
    l_inv = b.math("SUBTRACT", x + 660, -180 + y if False else y - 160, frame=frame, label="1 - Luma", a=1.0, b=(l_raw, "Value"))
    l_out = b.switch("FLOAT", x + 820, y - 80, frame=frame, label=f"{label_prefix} Luma", cond=invert_sock, false_val=(l_raw, "Value"), true_val=(l_inv, "Value"))
    return l_out


def build_target_image_bw(sort_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Target_Image_BW")
    b = NodeBuilder(tree)

    b.add_input("Image", "NodeSocketImage")
    b.add_input("Width", "NodeSocketFloat", 10.0, min_value=0.5, max_value=100.0)
    b.add_input("Aspect Ratio", "NodeSocketFloat", 1.0, min_value=0.1, max_value=10.0)
    b.add_input("Candidate Count", "NodeSocketInt", 28000, min_value=100, max_value=300000)
    b.add_input("Halftone Mode", "NodeSocketBool", True, description="False = Hard B&W Threshold, True = Grayscale Halftone Density")
    b.add_input("Threshold", "NodeSocketFloat", 0.45, min_value=0.0, max_value=1.0)
    b.add_input("Gamma", "NodeSocketFloat", 1.45, min_value=0.2, max_value=5.0)
    b.add_input("Invert", "NodeSocketBool", False)
    b.add_input("Z Thickness", "NodeSocketFloat", 0.22, min_value=0.0, max_value=10.0)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Seed", "NodeSocketInt", 31)
    b.add_output("Target Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_uv = b.add_frame("Uniform UV Candidate Pool", "targets")
    f_rej = b.add_frame("Luminance Rejection Sampling (Hard B&W vs Halftone)", "targets")
    f_map = b.add_frame("Map UV to Upright XZ & Spatial Sort", "targets")

    gi = b.add("NodeGroupInput", -1100, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1420, 0, frame=f_map)

    pts = b.add("GeometryNodePoints", -860, 220, frame=f_uv, label="Candidate Points", inputs={"Count": (gi, "Candidate Count")})
    u = b.add("FunctionNodeRandomValue", -860, 40, frame=f_uv, label="Random U [0,1]", props={"data_type": "FLOAT"}, inputs={"Min": 0.0, "Max": 1.0, "Seed": (gi, "Seed")})
    v = b.add("FunctionNodeRandomValue", -860, -140, frame=f_uv, label="Random V [0,1]", props={"data_type": "FLOAT"}, inputs={"Min": 0.0, "Max": 1.0, "Seed": b.imath("ADD", -980, -140, frame=f_uv, a=(gi, "Seed"), b=1)})
    uv_vec = b.add("ShaderNodeCombineXYZ", -640, -40, frame=f_uv, label="UV Coord", inputs={"X": (u, "Value"), "Y": (v, "Value"), "Z": 0.0})

    luma = _build_luma_tap(b, f_rej, -420, -40, (gi, "Image"), (uv_vec, "Vector"), (gi, "Invert"), "Mask")

    # Mode 0: Hard B&W Threshold
    keep_bw = b.cmp("FLOAT", "GREATER_THAN", 520, -240, frame=f_rej, label="Luma > Threshold", a=(luma, "Output"), b=(gi, "Threshold"))

    # Mode 1: Continuous Grayscale Halftone (luma > 0.03 and rand < luma^Gamma)
    luma_clamp = b.add("ShaderNodeClamp", 520, -420, frame=f_rej, label="Clamp Luma", inputs={"Value": (luma, "Output"), "Min": 0.0, "Max": 1.0})
    prob = b.math("POWER", 690, -420, frame=f_rej, label="Luma^Gamma", a=(luma_clamp, "Result"), b=(gi, "Gamma"))
    r_gate = b.add("FunctionNodeRandomValue", 520, -580, frame=f_rej, label="Rejection Rand [0,1]", props={"data_type": "FLOAT"}, inputs={"Min": 0.0, "Max": 1.0, "Seed": b.imath("ADD", 360, -580, frame=f_rej, a=(gi, "Seed"), b=2)})
    keep_ht = b.bmath(
        "AND",
        860,
        -460,
        frame=f_rej,
        label="Halftone Accept",
        a=b.cmp("FLOAT", "GREATER_THAN", 690, -280, frame=f_rej, label="Luma > 0.03", a=(luma, "Output"), b=0.03),
        b=b.cmp("FLOAT", "LESS_THAN", 860, -580, frame=f_rej, label="Rand < Prob", a=(r_gate, "Value"), b=(prob, "Value")),
    )
    keep = b.switch("BOOLEAN", 1040, -340, frame=f_rej, label="B&W vs Halftone", cond=(gi, "Halftone Mode"), false_val=(keep_bw, "Result"), true_val=(keep_ht, "Boolean"))
    reject = b.bmath("NOT", 1040, -180, frame=f_rej, label="Reject Selection", a=(keep, "Output"))

    # Map UV to XZ canvas centered at origin
    px = b.math("MULTIPLY", 520, 260, frame=f_map, label="(u - 0.5) * Width", a=b.math("SUBTRACT", 340, 260, frame=f_map, a=(u, "Value"), b=0.5), b=(gi, "Width"))
    height = b.math("DIVIDE", 340, 120, frame=f_map, label="Width / Aspect", a=(gi, "Width"), b=b.math("MAXIMUM", 180, 120, frame=f_map, a=(gi, "Aspect Ratio"), b=0.05))
    pz = b.math("MULTIPLY", 520, 120, frame=f_map, label="(v - 0.5) * Height", a=b.math("SUBTRACT", 340, 120, frame=f_map, a=(v, "Value"), b=0.5), b=(height, "Value"))
    py = b.math("MULTIPLY", 520, -20, frame=f_map, label="Z Thickness Offset", a=b.add("FunctionNodeRandomValue", 340, -20, frame=f_map, props={"data_type": "FLOAT"}, inputs={"Min": -0.5, "Max": 0.5, "Seed": b.imath("ADD", 180, -20, frame=f_map, a=(gi, "Seed"), b=3)}), b=(gi, "Z Thickness"))
    world_p = b.add("ShaderNodeCombineXYZ", 720, 180, frame=f_map, label="Canvas Pos (X,Y,Z)", inputs={"X": (px, "Value"), "Y": (py, "Value"), "Z": (pz, "Value")})

    set_p = b.add("GeometryNodeSetPosition", 900, 180, frame=f_map, label="Place Candidates", inputs={"Geometry": (pts, "Points"), "Position": (world_p, "Vector")})
    st_luma = b.add("GeometryNodeStoreNamedAttribute", 1040, 180, frame=f_map, label="Store target_luma", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (set_p, "Geometry"), "Name": "target_luma", "Value": (luma, "Output")})
    del_rej = b.add("GeometryNodeDeleteGeometry", 1180, 80, frame=f_map, label="Delete Rejected Pixels", props={"domain": "POINT"}, inputs={"Geometry": (st_luma, "Geometry"), "Selection": (reject, "Boolean")})
    sorted_pts = b.group(sort_group, 1300, 40, frame=f_map, label="Sort Surviving Points", inputs={"Target Points": (del_rej, "Geometry"), "Sort Scale": (gi, "Sort Scale")})

    b.link(sorted_pts, "Sorted Points", go, "Target Points")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Monte Carlo rejection sampler for B&W masks and continuous grayscale halftone density.", ["boids", "targets", "image-texture"])
    return tree


def build_force_image_gradient(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Image_Gradient")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Image", "NodeSocketImage")
    b.add_input("Width", "NodeSocketFloat", 10.0, min_value=0.5, max_value=100.0)
    b.add_input("Aspect Ratio", "NodeSocketFloat", 1.0, min_value=0.1, max_value=10.0)
    b.add_input("Threshold", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0)
    b.add_input("Gradient Gain", "NodeSocketFloat", 40.0, min_value=0.0, max_value=300.0)
    b.add_input("Plane Y Stiffness", "NodeSocketFloat", 7.0, min_value=0.0, max_value=100.0)
    b.add_input("Invert", "NodeSocketBool", False)

    b.add_output("Gradient Force", "NodeSocketVector")
    b.add_output("Sampled Luma", "NodeSocketFloat")

    f_in = b.add_frame("Inputs & XZ -> UV Projection", "inputs")
    f_tap = b.add_frame("Multi-Scale Finite-Difference Image Gradient", "targets")
    f_frc = b.add_frame("Uphill Dark Escape + Canvas Containment", "targets")

    gi = b.add("NodeGroupInput", -1180, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1480, 0, frame=f_frc)

    sep_p = b.add("ShaderNodeSeparateXYZ", -940, 120, frame=f_in, label="Separate Position", inputs={"Vector": (gi, "Position")})
    w_safe = b.math("MAXIMUM", -940, -60, frame=f_in, label="Safe Width", a=(gi, "Width"), b=0.2)
    h_safe = b.math("DIVIDE", -760, -60, frame=f_in, label="Height = W / Aspect", a=(w_safe, "Value"), b=b.math("MAXIMUM", -940, -200, frame=f_in, a=(gi, "Aspect Ratio"), b=0.05))
    u = b.math("ADD", -560, 180, frame=f_in, label="u = x/W + 0.5", a=b.math("DIVIDE", -740, 180, frame=f_in, a=(sep_p, "X"), b=(w_safe, "Value")), b=0.5)
    v = b.math("ADD", -560, 20, frame=f_in, label="v = z/H + 0.5", a=b.math("DIVIDE", -740, 20, frame=f_in, a=(sep_p, "Z"), b=(h_safe, "Value")), b=0.5)
    uv_c = b.add("ShaderNodeCombineXYZ", -380, 100, frame=f_in, label="Center UV", inputs={"X": (u, "Value"), "Y": (v, "Value"), "Z": 0.0})

    # Center luma
    l_c = _build_luma_tap(b, f_tap, -180, 420, (gi, "Image"), (uv_c, "Vector"), (gi, "Invert"), "Center")

    def grad_pair(du: float, y_base: float, tag: str):
        uv_xp = b.add("ShaderNodeCombineXYZ", -380, y_base, frame=f_tap, label=f"u+{du}", inputs={"X": b.math("ADD", -480, y_base, frame=f_tap, a=(u, "Value"), b=du), "Y": (v, "Value")})
        uv_xm = b.add("ShaderNodeCombineXYZ", -380, y_base - 180, frame=f_tap, label=f"u-{du}", inputs={"X": b.math("SUBTRACT", -480, y_base - 180, frame=f_tap, a=(u, "Value"), b=du), "Y": (v, "Value")})
        uv_vp = b.add("ShaderNodeCombineXYZ", -380, y_base - 360, frame=f_tap, label=f"v+{du}", inputs={"X": (u, "Value"), "Y": b.math("ADD", -480, y_base - 360, frame=f_tap, a=(v, "Value"), b=du)})
        uv_vm = b.add("ShaderNodeCombineXYZ", -380, y_base - 540, frame=f_tap, label=f"v-{du}", inputs={"X": (u, "Value"), "Y": b.math("SUBTRACT", -480, y_base - 540, frame=f_tap, a=(v, "Value"), b=du)})

        l_xp = _build_luma_tap(b, f_tap, -180, y_base, (gi, "Image"), (uv_xp, "Vector"), (gi, "Invert"), f"{tag}+u")
        l_xm = _build_luma_tap(b, f_tap, -180, y_base - 180, (gi, "Image"), (uv_xm, "Vector"), (gi, "Invert"), f"{tag}-u")
        l_vp = _build_luma_tap(b, f_tap, -180, y_base - 360, (gi, "Image"), (uv_vp, "Vector"), (gi, "Invert"), f"{tag}+v")
        l_vm = _build_luma_tap(b, f_tap, -180, y_base - 540, (gi, "Image"), (uv_vm, "Vector"), (gi, "Invert"), f"{tag}-v")

        inv_2d = 0.5 / du
        gx = b.math("MULTIPLY", 740, y_base - 60, frame=f_tap, label=f"dL/du ({tag})", a=b.math("SUBTRACT", 660, y_base - 60, frame=f_tap, a=(l_xp, "Output"), b=(l_xm, "Output")), b=inv_2d)
        gz = b.math("MULTIPLY", 740, y_base - 420, frame=f_tap, label=f"dL/dv ({tag})", a=b.math("SUBTRACT", 660, y_base - 420, frame=f_tap, a=(l_vp, "Output"), b=(l_vm, "Output")), b=inv_2d)
        return gx, gz

    gx1, gz1 = grad_pair(0.015, 160, "Fine")
    gx2, gz2 = grad_pair(0.055, -620, "Wide")

    gx = b.math("ADD", 920, -100, frame=f_frc, label="Blend dL/du", a=b.math("MULTIPLY", 830, -40, frame=f_frc, a=(gx1, "Value"), b=0.65), b=b.math("MULTIPLY", 830, -160, frame=f_frc, a=(gx2, "Value"), b=0.35))
    gz = b.math("ADD", 920, -340, frame=f_frc, label="Blend dL/dv", a=b.math("MULTIPLY", 830, -280, frame=f_frc, a=(gz1, "Value"), b=0.65), b=b.math("MULTIPLY", 830, -400, frame=f_frc, a=(gz2, "Value"), b=0.35))

    # Plane Y centering force + UV boundary pull toward (0.5, 0.5) if outside [0.06, 0.94]
    fy = b.math("MULTIPLY", 920, -560, frame=f_frc, label="-Y * Stiffness", a=b.math("MULTIPLY", 830, -560, frame=f_frc, a=(sep_p, "Y"), b=-1.0), b=(gi, "Plane Y Stiffness"))

    # Inside bright mask: 0.25 * Gain so birds soar inside bright shapes; outside: 1.0 * Gain
    in_bright = b.cmp("FLOAT", "GREATER_THAN", 920, 120, frame=f_frc, label="Inside Bright?", a=(l_c, "Output"), b=(gi, "Threshold"))
    gain_eff = b.switch("FLOAT", 1060, 120, frame=f_frc, label="Bright vs Dark Gain", cond=(in_bright, "Result"), false_val=(gi, "Gradient Gain"), true_val=b.math("MULTIPLY", 980, 220, frame=f_frc, a=(gi, "Gradient Gain"), b=0.28))

    # Soft UV border pull if outside [0.05, 0.95]
    out_u = b.bmath("OR", 920, 320, frame=f_frc, label="Out of U?", a=b.cmp("FLOAT", "LESS_THAN", 820, 360, frame=f_frc, a=(u, "Value"), b=0.05), b=b.cmp("FLOAT", "GREATER_THAN", 820, 260, frame=f_frc, a=(u, "Value"), b=0.95))
    out_v = b.bmath("OR", 920, 460, frame=f_frc, label="Out of V?", a=b.cmp("FLOAT", "LESS_THAN", 820, 500, frame=f_frc, a=(v, "Value"), b=0.05), b=b.cmp("FLOAT", "GREATER_THAN", 820, 400, frame=f_frc, a=(v, "Value"), b=0.95))
    out_uv = b.bmath("OR", 1060, 380, frame=f_frc, label="Outside Canvas?", a=(out_u, "Boolean"), b=(out_v, "Boolean"))
    to_canvas = b.vmath("SCALE", 1060, 240, frame=f_frc, label="Canvas Inward Pull", a=b.vmath("NORMALIZE", 980, 240, frame=f_frc, a=b.add("ShaderNodeCombineXYZ", 900, 240, frame=f_frc, inputs={"X": b.math("SUBTRACT", 820, 240, frame=f_frc, a=0.5, b=(u, "Value")), "Y": 0.0, "Z": b.math("SUBTRACT", 820, 180, frame=f_frc, a=0.5, b=(v, "Value"))})), scale=22.0)

    grad_xz = b.vmath("SCALE", 1120, -180, frame=f_frc, label="Gain * Grad", a=b.add("ShaderNodeCombineXYZ", 1020, -180, frame=f_frc, inputs={"X": (gx, "Value"), "Y": 0.0, "Z": (gz, "Value")}), scale=(gain_eff, "Output"))
    grad_plus_border = b.vmath("ADD", 1240, -40, frame=f_frc, label="+ Border Pull", a=(grad_xz, "Vector"), b=b.switch("VECTOR", 1180, 260, frame=f_frc, label="Border Gate", cond=(out_uv, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(to_canvas, "Vector")))
    total_f = b.vmath("ADD", 1360, -120, frame=f_frc, label="Total Image Field Force", a=(grad_plus_border, "Vector"), b=b.add("ShaderNodeCombineXYZ", 1240, -320, frame=f_frc, inputs={"X": 0.0, "Y": (fy, "Value"), "Z": 0.0}))

    b.link(total_f, "Vector", go, "Gradient Force")
    b.link(l_c, "Output", go, "Sampled Luma")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Live 2D image luminance gradient field keeping boids dynamically flying inside bright zones.", ["boids", "targets", "image-field"])
    return tree


def build_force_target_arrive(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Target_Arrive")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Velocity", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Target Points", "NodeSocketGeometry")
    b.add_input("Target Index", "NodeSocketInt", 0)
    b.add_input("Boid Count", "NodeSocketInt", 0, min_value=0, max_value=1000000, description="If > 0, strides Target Index proportionally across full target cloud")
    b.add_input("Seed Phase", "NodeSocketFloat", 0.5)
    b.add_input("Target Weight", "NodeSocketFloat", 1.0, min_value=0.0, max_value=1.0)
    b.add_input("Stagger", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0)
    b.add_input("Slow Radius", "NodeSocketFloat", 1.6, min_value=0.05, max_value=20.0)
    b.add_input("Max Speed", "NodeSocketFloat", 9.0, min_value=0.1, max_value=200.0)
    b.add_input("Arrive Gain", "NodeSocketFloat", 20.0, min_value=0.0, max_value=200.0)

    b.add_output("Arrive Force", "NodeSocketVector")
    b.add_output("Boid Target Weight", "NodeSocketFloat")
    b.add_output("Target Distance", "NodeSocketFloat")
    b.add_output("Target Luma", "NodeSocketFloat")

    f_in = b.add_frame("Inputs", "inputs")
    f_samp = b.add_frame("Sample Assigned Target Slot & Stagger Wave", "mixer")
    f_arr = b.add_frame("Reynolds Arrive Steering", "mixer")

    gi = b.add("NodeGroupInput", -960, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1180, 0, frame=f_arr)

    dom = b.add("GeometryNodeAttributeDomainSize", -720, 260, frame=f_samp, label="Target Point Count", props={"component": "POINTCLOUD"}, inputs={"Geometry": (gi, "Target Points")})
    n_safe = b.imath("MAXIMUM", -520, 260, frame=f_samp, label="max(N, 1)", a=(dom, "Point Count"), b=1)
    has_bc = b.cmp("INT", "GREATER_THAN", -720, 420, frame=f_samp, label="BoidCount > 0?", a=(gi, "Boid Count"), b=0)
    bc_safe = b.imath("MAXIMUM", -720, 560, frame=f_samp, label="max(BoidCount, 1)", a=(gi, "Boid Count"), b=1)
    u_frac = b.math("DIVIDE", -540, 520, frame=f_samp, label="idx / BoidCount", a=(gi, "Target Index"), b=(bc_safe, "Value"))
    stride_f = b.math("MULTIPLY", -400, 480, frame=f_samp, label="* N_targets", a=(u_frac, "Value"), b=(n_safe, "Value"))
    stride_i = b.math("FLOOR", -300, 480, frame=f_samp, label="Proportional Index", a=(stride_f, "Value"))
    eff_idx = b.switch("INT", -240, 340, frame=f_samp, label="Direct vs Stride Index", cond=(has_bc, "Result"), false_val=(gi, "Target Index"), true_val=(stride_i, "Value"))
    idx_mod = b.imath("FLOORED_MODULO", -140, 240, frame=f_samp, label="TargetIdx % N", a=(eff_idx, "Output"), b=(n_safe, "Value"))

    pos_n = b.add("GeometryNodeInputPosition", -520, 80, frame=f_samp, label="Target Pos Field")
    t_pos = b.add("GeometryNodeSampleIndex", -100, 200, frame=f_samp, label="Sample Target Pos", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (gi, "Target Points"), "Value": (pos_n, "Position"), "Index": (idx_mod, "Value")})

    luma_attr = b.add("GeometryNodeInputNamedAttribute", -520, -60, frame=f_samp, label="target_luma", props={"data_type": "FLOAT"}, inputs={"Name": "target_luma"})
    luma_safe = b.switch("FLOAT", -310, -40, frame=f_samp, label="Fallback Luma=1 on Target", cond=(luma_attr, "Exists"), false_val=1.0, true_val=(luma_attr, "Attribute"))
    t_luma = b.add("GeometryNodeSampleIndex", -100, -40, frame=f_samp, label="Sample Target Luma", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (gi, "Target Points"), "Value": (luma_safe, "Output"), "Index": (idx_mod, "Value")})

    # Staggered smoothstep wave: smoothstep(0, 1, TargetWeight*(1+Stagger) - SeedPhase*Stagger)
    w_scale = b.math("MULTIPLY", -520, -280, frame=f_samp, label="W * (1 + Stagger)", a=(gi, "Target Weight"), b=b.math("ADD", -720, -280, frame=f_samp, a=1.0, b=(gi, "Stagger")))
    w_shift = b.math("MULTIPLY", -520, -420, frame=f_samp, label="Seed * Stagger", a=(gi, "Seed Phase"), b=(gi, "Stagger"))
    w_raw = b.math("SUBTRACT", -320, -340, frame=f_samp, label="Wave Raw", a=(w_scale, "Value"), b=(w_shift, "Value"))
    w_boid = b.add("ShaderNodeMapRange", -100, -340, frame=f_samp, label="Smoothstep Wave Weight", props={"clamp": True, "interpolation_type": "SMOOTHSTEP"}, inputs={"Value": (w_raw, "Value"), "From Min": 0.0, "From Max": 1.0, "To Min": 0.0, "To Max": 1.0})

    # Arrive steering: desired_speed = MaxSpeed * clamp(dist / SlowRadius, 0, 1)
    to_t = b.vmath("SUBTRACT", 140, 220, frame=f_arr, label="Target - Pos", a=(t_pos, "Value"), b=(gi, "Position"))
    dist = b.vmath("LENGTH", 340, 220, frame=f_arr, label="Distance d", a=(to_t, "Vector"))
    slow_safe = b.math("MAXIMUM", 140, 40, frame=f_arr, label="Safe SlowRadius", a=(gi, "Slow Radius"), b=0.05)
    t_slow = b.add("ShaderNodeClamp", 520, 100, frame=f_arr, label="clamp(d/Rslow)", inputs={"Value": b.math("DIVIDE", 380, 80, frame=f_arr, label="d / Rslow", a=(dist, "Value"), b=(slow_safe, "Value")), "Min": 0.0, "Max": 1.0})
    des_speed = b.math("MULTIPLY", 700, 100, frame=f_arr, label="Desired Speed", a=(gi, "Max Speed"), b=(t_slow, "Result"))

    is_at = b.cmp("FLOAT", "LESS_THAN", 520, 280, frame=f_arr, label="d < 1e-4", a=(dist, "Value"), b=1e-4)
    dir_safe = b.switch("VECTOR", 700, 260, frame=f_arr, label="Safe Dir to Target", cond=(is_at, "Result"), false_val=b.vmath("NORMALIZE", 520, 380, frame=f_arr, a=(to_t, "Vector")), true_val=(0.0, 0.0, 0.0))
    des_vel = b.vmath("SCALE", 880, 200, frame=f_arr, label="Desired Arrive Vel", a=(dir_safe, "Output"), scale=(des_speed, "Value"))
    steer = b.vmath("SUBTRACT", 880, 20, frame=f_arr, label="DesVel - Vel", a=(des_vel, "Vector"), b=(gi, "Velocity"))
    eff_gain = b.math("MULTIPLY", 700, -160, frame=f_arr, label="ArriveGain * w_boid", a=(gi, "Arrive Gain"), b=(w_boid, "Result"))
    arr_force = b.vmath("SCALE", 1040, 20, frame=f_arr, label="Arrive Force", a=(steer, "Vector"), scale=(eff_gain, "Value"))

    b.link(arr_force, "Vector", go, "Arrive Force")
    b.link(w_boid, "Result", go, "Boid Target Weight")
    b.link(dist, "Value", go, "Target Distance")
    b.link(t_luma, "Value", go, "Target Luma")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Reynolds Arrive steering toward spatially matched target cloud with staggered wave blending.", ["boids", "targets", "arrive"])
    return tree


def build_target_mesh_volume(sort_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    """Sample true 3D solid interior points inside any closed mesh via Mesh to Volume + Distribute Points in Volume."""
    tree = _get_or_new_tree("BOID_Target_Mesh_Volume")
    b = NodeBuilder(tree)

    b.add_input("Target Mesh", "NodeSocketGeometry")
    b.add_input("Target Scale", "NodeSocketFloat", 1.0, min_value=0.05, max_value=50.0)
    b.add_input("Voxel Amount", "NodeSocketFloat", 56.0, min_value=8.0, max_value=256.0)
    b.add_input("Volume Density", "NodeSocketFloat", 14.0, min_value=0.1, max_value=1000.0)
    b.add_input("Interior Band Width", "NodeSocketFloat", 0.2, min_value=0.0, max_value=20.0)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Seed", "NodeSocketInt", 17)
    b.add_output("Target Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_vol = b.add_frame("Solid 3D Volume Sampling & Spatial Sort", "targets")

    gi = b.add("NodeGroupInput", -920, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 860, 0, frame=f_vol)

    sc_vec = b.add(
        "ShaderNodeCombineXYZ",
        -680,
        -140,
        frame=f_vol,
        label="Uniform Scale",
        inputs={"X": (gi, "Target Scale"), "Y": (gi, "Target Scale"), "Z": (gi, "Target Scale")},
    )
    xform = b.add(
        "GeometryNodeTransform",
        -480,
        80,
        frame=f_vol,
        label="Scale Target Mesh",
        inputs={"Geometry": (gi, "Target Mesh"), "Scale": (sc_vec, "Vector")},
    )
    m2v = b.add(
        "GeometryNodeMeshToVolume",
        -240,
        120,
        frame=f_vol,
        label="Mesh to Fog Volume",
        inputs={
            "Mesh": (xform, "Geometry"),
            "Density": 1.0,
            "Resolution Mode": "Amount",
            "Voxel Amount": (gi, "Voxel Amount"),
            "Interior Band Width": (gi, "Interior Band Width"),
        },
    )
    dpv = b.add(
        "GeometryNodeDistributePointsInVolume",
        0,
        120,
        frame=f_vol,
        label="Distribute Points in 3D Volume",
        inputs={
            "Volume": (m2v, "Volume"),
            "Mode": "Random",
            "Density": (gi, "Volume Density"),
            "Seed": (gi, "Seed"),
        },
    )
    prox = b.add(
        "GeometryNodeProximity",
        0,
        -140,
        frame=f_vol,
        label="Interior Depth to Shell",
        props={"target_element": "FACES"},
        inputs={"Geometry": (xform, "Geometry")},
    )
    luma_map = b.add(
        "ShaderNodeMapRange",
        240,
        -100,
        frame=f_vol,
        label="Depth -> target_luma",
        props={"clamp": True},
        inputs={"Value": (prox, "Distance"), "From Min": 0.0, "From Max": 1.45, "To Min": 0.52, "To Max": 1.0},
    )
    st_luma = b.add(
        "GeometryNodeStoreNamedAttribute",
        440,
        60,
        frame=f_vol,
        label="Store Interior target_luma",
        props={"data_type": "FLOAT", "domain": "POINT"},
        inputs={"Geometry": (dpv, "Points"), "Name": "target_luma", "Value": (luma_map, "Result")},
    )
    sorted_pts = b.group(
        sort_group,
        660,
        60,
        frame=f_vol,
        label="Sort Volume Targets",
        inputs={"Target Points": (st_luma, "Geometry"), "Sort Scale": (gi, "Sort Scale")},
    )

    b.link(sorted_pts, "Sorted Points", go, "Target Points")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Fill any closed 3D mesh interior with volumetric target points via Mesh to Volume.", ["boids", "targets", "volume", "3d"])
    return tree


def build_target_svg_camera_3d(sort_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    """Project any SVG curve through a 3D camera frustum with continuous depth parallax and perspective lock."""
    tree = _get_or_new_tree("BOID_Target_SVG_Camera_3D")
    b = NodeBuilder(tree)

    b.add_input("SVG Geometry", "NodeSocketGeometry")
    b.add_input("Camera", "NodeSocketObject")
    b.add_input("Fill Mode", "NodeSocketBool", True, description="True = Filled Silhouette, False = Stroke Outline")
    b.add_input("Outline Count", "NodeSocketInt", 2600, min_value=10, max_value=50000)
    b.add_input("Fill Density", "NodeSocketFloat", 260.0, min_value=1.0, max_value=5000.0)
    b.add_input("Focus Distance", "NodeSocketFloat", 24.6, min_value=1.0, max_value=200.0)
    b.add_input("Frame Fill", "NodeSocketFloat", 0.78, min_value=0.05, max_value=2.0)
    b.add_input("Depth Spread", "NodeSocketFloat", 0.40, min_value=0.0, max_value=0.75)
    b.add_input("Depth Noise Mix", "NodeSocketFloat", 0.55, min_value=0.0, max_value=1.0)
    b.add_input("Raw Jitter", "NodeSocketFloat", 0.05, min_value=0.0, max_value=1.0)
    b.add_input("Sort Scale", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Seed", "NodeSocketInt", 31)
    b.add_output("Target Points", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_samp = b.add_frame("1. Normalize SVG (Size=10) & Sample XY", "targets")
    f_ray = b.add_frame("2. Camera Frustum & Anamorphic Ray Depth", "targets")
    f_xform = b.add_frame("3. Camera -> World Space & Depth Luma", "targets")

    gi = b.add("NodeGroupInput", -1500, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1680, 0, frame=f_xform)

    # Frame 1: Normalize SVG in XY to uniform Target Size = 10.0 (coordinates in [-5, +5])
    bb = b.add("GeometryNodeBoundBox", -1240, 200, frame=f_samp, label="SVG BoundBox", inputs={"Geometry": (gi, "SVG Geometry"), "Use Radius": False})
    ctr = b.vmath("SCALE", -1040, 240, frame=f_samp, label="Center = 0.5*(Min+Max)", a=b.vmath("ADD", -1140, 240, frame=f_samp, a=(bb, "Min"), b=(bb, "Max")), scale=0.5)
    neg_ctr = b.vmath("SCALE", -880, 240, frame=f_samp, label="-Center", a=(ctr, "Vector"), scale=-1.0)
    ext = b.vmath("SUBTRACT", -1040, 60, frame=f_samp, label="Max - Min", a=(bb, "Max"), b=(bb, "Min"))
    sep_e = b.add("ShaderNodeSeparateXYZ", -880, 60, frame=f_samp, label="Sep Extents", inputs={"Vector": (ext, "Vector")})
    max_dim = b.math("MAXIMUM", -720, 60, frame=f_samp, label="Max(W, H, 1e-4)", a=b.math("MAXIMUM", -800, 100, frame=f_samp, a=(sep_e, "X"), b=(sep_e, "Y")), b=1e-4)
    sc = b.math("DIVIDE", -560, 60, frame=f_samp, label="10.0 / MaxDim", a=10.0, b=(max_dim, "Value"))
    sc_vec = b.add("ShaderNodeCombineXYZ", -420, 60, frame=f_samp, label="Norm Scale", inputs={"X": (sc, "Value"), "Y": (sc, "Value"), "Z": (sc, "Value")})

    xf_c = b.add("GeometryNodeTransform", -680, 240, frame=f_samp, label="Center SVG", inputs={"Geometry": (gi, "SVG Geometry"), "Translation": (neg_ctr, "Vector")})
    xf_n = b.add("GeometryNodeTransform", -260, 220, frame=f_samp, label="Normalize Size 10", inputs={"Geometry": (xf_c, "Geometry"), "Scale": (sc_vec, "Vector")})

    clen = b.add("GeometryNodeCurveLength", -240, 440, frame=f_samp, label="Arc Length", inputs={"Curve": (xf_n, "Geometry")})
    safe_cnt = b.math("MAXIMUM", -240, 340, frame=f_samp, label="max(Count, 1)", a=(gi, "Outline Count"), b=1.0)
    step_l = b.math("MAXIMUM", -100, 400, frame=f_samp, label="Step = L/N", a=b.math("DIVIDE", -160, 440, frame=f_samp, a=(clen, "Length"), b=(safe_cnt, "Value")), b=0.004)
    resamp = b.add("GeometryNodeResampleCurve", 60, 340, frame=f_samp, label="Uniform Outline", inputs={"Curve": (xf_n, "Geometry"), "Mode": "Length", "Length": (step_l, "Value")})
    c2p = b.add("GeometryNodeCurveToPoints", 220, 340, frame=f_samp, label="Outline Points", props={"mode": "EVALUATED"}, inputs={"Curve": (resamp, "Curve")})

    fill_c = b.add("GeometryNodeFillCurve", 20, 120, frame=f_samp, label="Fill SVG (XY)", inputs={"Curve": (xf_n, "Geometry"), "Mode": "Triangles", "Fill Rule": "Even-Odd"})
    dist_f = b.add("GeometryNodeDistributePointsOnFaces", 200, 120, frame=f_samp, label="Fill Points", props={"distribute_method": "RANDOM"}, inputs={"Mesh": (fill_c, "Mesh"), "Density": (gi, "Fill Density"), "Seed": (gi, "Seed")})
    sw_pts = b.switch("GEOMETRY", 380, 220, frame=f_samp, label="Outline vs Fill", cond=(gi, "Fill Mode"), false_val=(c2p, "Points"), true_val=(dist_f, "Points"))

    # Frame 2: Camera Frustum & Perspective-Invariant Ray Scaling
    cam_info = b.add("GeometryNodeCameraInfo", -260, -240, frame=f_ray, label="Camera Info", inputs={"Camera": (gi, "Camera")})
    f_safe = b.math("MAXIMUM", -60, -140, frame=f_ray, label="max(Focal, 1.0)", a=(cam_info, "Focal Length"), b=1.0)
    sep_s = b.add("ShaderNodeSeparateXYZ", -60, -280, frame=f_ray, label="Sep Sensor", inputs={"Vector": (cam_info, "Sensor")})
    min_s = b.math("MAXIMUM", 100, -280, frame=f_ray, label="min(Sx, Sy)", a=b.math("MINIMUM", 20, -280, frame=f_ray, a=(sep_s, "X"), b=(sep_s, "Y")), b=1.0)
    num_hs = b.math("MULTIPLY", 260, -240, frame=f_ray, label="D * Fill * min_s", a=b.math("MULTIPLY", 180, -180, frame=f_ray, a=(gi, "Focus Distance"), b=(gi, "Frame Fill")), b=(min_s, "Value"))
    half_span = b.math("DIVIDE", 400, -220, frame=f_ray, label="half_span", a=(num_hs, "Value"), b=b.math("MULTIPLY", 260, -120, frame=f_ray, a=(f_safe, "Value"), b=2.0))
    span_scale = b.math("DIVIDE", 540, -220, frame=f_ray, label="half_span / 5.0", a=(half_span, "Value"), b=5.0)

    pos_n = b.add("GeometryNodeInputPosition", 220, -20, frame=f_ray, label="Sampled XY Pos")
    sep_p = b.add("ShaderNodeSeparateXYZ", 380, -20, frame=f_ray, label="Sep Sample XY", inputs={"Vector": (pos_n, "Position")})
    x_fp = b.math("MULTIPLY", 680, 40, frame=f_ray, label="x_focal", a=(sep_p, "X"), b=(span_scale, "Value"))
    y_fp = b.math("MULTIPLY", 680, -80, frame=f_ray, label="y_focal", a=(sep_p, "Y"), b=(span_scale, "Value"))
    z_fp = b.math("MULTIPLY", 680, -200, frame=f_ray, label="-Focus Distance", a=(gi, "Focus Distance"), b=-1.0)
    p_focal = b.add("ShaderNodeCombineXYZ", 840, -40, frame=f_ray, label="Focal Plane Vec", inputs={"X": (x_fp, "Value"), "Y": (y_fp, "Value"), "Z": (z_fp, "Value")})

    # Per-point depth factor depth_t in [-1, 1] mixing random scatter & organic 3D noise
    rnd_d = b.add("FunctionNodeRandomValue", 380, -420, frame=f_ray, label="Random Depth", props={"data_type": "FLOAT"}, inputs={"Min": -1.0, "Max": 1.0, "Seed": (gi, "Seed")})
    noise_d = b.add("ShaderNodeTexNoise", 220, -560, frame=f_ray, label="3D Depth Noise", inputs={"Vector": (pos_n, "Position"), "Scale": 0.28})
    noise_rem = b.add("ShaderNodeMapRange", 380, -560, frame=f_ray, label="Noise -> [-1,1]", props={"clamp": True}, inputs={"Value": (noise_d, "Factor"), "From Min": 0.25, "From Max": 0.75, "To Min": -1.0, "To Max": 1.0})
    depth_t = b.mix("FLOAT", 560, -480, frame=f_ray, label="Mix Depth Factor", factor=(gi, "Depth Noise Mix"), a=(rnd_d, "Value"), b=(noise_rem, "Result"))
    lam = b.math("ADD", 740, -480, frame=f_ray, label="lambda = 1 + t*Spread", a=1.0, b=b.math("MULTIPLY", 650, -420, frame=f_ray, a=(depth_t, "Result"), b=(gi, "Depth Spread")))
    p_cam = b.vmath("SCALE", 980, -140, frame=f_ray, label="Ray Depth Scale", a=(p_focal, "Vector"), scale=(lam, "Value"))

    # Raw optical jitter proportional to depth lam so break-up feels organic
    rnd_jit = b.add("FunctionNodeRandomValue", 740, -640, frame=f_ray, label="Lateral Raw Jitter", props={"data_type": "FLOAT_VECTOR"}, inputs={"Min": (-1.0, -1.0, 0.0), "Max": (1.0, 1.0, 0.0), "Seed": b.imath("ADD", 560, -640, frame=f_ray, a=(gi, "Seed"), b=99)})
    jit_mag = b.math("MULTIPLY", 880, -560, frame=f_ray, label="Jitter * lambda", a=(gi, "Raw Jitter"), b=(lam, "Value"))
    jit_vec = b.vmath("SCALE", 980, -560, frame=f_ray, label="Scaled Raw Offset", a=(rnd_jit, "Value"), scale=(jit_mag, "Value"))
    p_cam_raw = b.vmath("ADD", 1120, -240, frame=f_ray, label="Camera-Space 3D Point", a=(p_cam, "Vector"), b=(jit_vec, "Vector"))

    # Frame 3: Transform Camera Space -> World Space + Depth Luma + Spatial Sort
    cam_obj = b.add("GeometryNodeObjectInfo", 980, 180, frame=f_xform, label="Camera Transform", props={"transform_space": "RELATIVE"}, inputs={"Object": (gi, "Camera")})
    p_world = b.add("FunctionNodeTransformPoint", 1180, 60, frame=f_xform, label="Camera -> World", inputs={"Vector": (p_cam_raw, "Vector"), "Transform": (cam_obj, "Transform")})
    set_p = b.add("GeometryNodeSetPosition", 1240, 220, frame=f_xform, label="Place 3D Cone Points", inputs={"Geometry": (sw_pts, "Output"), "Position": (p_world, "Vector")})

    luma_d = b.add("ShaderNodeMapRange", 1180, -140, frame=f_xform, label="Near Bright / Far Soft", props={"clamp": True}, inputs={"Value": (depth_t, "Result"), "From Min": -1.0, "From Max": 1.0, "To Min": 1.0, "To Max": 0.36})
    st_luma = b.add("GeometryNodeStoreNamedAttribute", 1380, 120, frame=f_xform, label="Store Depth target_luma", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (set_p, "Geometry"), "Name": "target_luma", "Value": (luma_d, "Result")})
    sorted_pts = b.group(sort_group, 1520, 60, frame=f_xform, label="Sort 3D SVG Targets", inputs={"Target Points": (st_luma, "Geometry"), "Sort Scale": (gi, "Sort Scale")})

    b.link(sorted_pts, "Sorted Points", go, "Target Points")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Project an arbitrary SVG through a 3D camera frustum with continuous depth spread and perspective lock.", ["boids", "targets", "svg", "3d", "camera"])
    return tree


def build_target_groups(groups: dict, mark_assets: bool = False) -> dict:
    pair_sort = build_pair_targets_spatial(mark_assets=mark_assets)
    assign_idx = build_assign_spatial_targets(mark_assets=mark_assets)
    reg_contain = build_force_region_contain(mark_assets=mark_assets)
    t_mesh = build_target_mesh(pair_sort, mark_assets=mark_assets)
    t_vol = build_target_mesh_volume(pair_sort, mark_assets=mark_assets)
    t_svg = build_target_svg_curve(pair_sort, mark_assets=mark_assets)
    t_svg3d = build_target_svg_camera_3d(pair_sort, mark_assets=mark_assets)
    t_img = build_target_image_bw(pair_sort, mark_assets=mark_assets)
    f_img = build_force_image_gradient(mark_assets=mark_assets)
    f_arr = build_force_target_arrive(mark_assets=mark_assets)
    return {
        pair_sort.name: pair_sort,
        assign_idx.name: assign_idx,
        reg_contain.name: reg_contain,
        t_mesh.name: t_mesh,
        t_vol.name: t_vol,
        t_svg.name: t_svg,
        t_svg3d.name: t_svg3d,
        t_img.name: t_img,
        f_img.name: f_img,
        f_arr.name: f_arr,
    }
