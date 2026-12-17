"""Flocking force node groups: spatial hash, zero-loop O(N) flock, KD-tree separation, O(N^2) exact reference, and wander."""

import bpy
from ..node_layout import NodeBuilder, mark_as_asset, validate_tree


def _get_or_new_tree(name: str) -> bpy.types.NodeTree:
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    return bpy.data.node_groups.new(name, "GeometryNodeTree")


def build_spatial_hash_id(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_SpatialHash_ID")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Cell Size", "NodeSocketFloat", 2.8, min_value=0.1, max_value=100.0)
    b.add_input("Use Jitter", "NodeSocketBool", True)
    b.add_input("Time Seconds", "NodeSocketFloat", 0.0)
    b.add_input("Seed", "NodeSocketInt", 7)
    b.add_output("Cell ID", "NodeSocketInt")

    f_in = b.add_frame("Inputs", "inputs")
    f_jit = b.add_frame("Per-Frame Uniform Grid Jitter", "flock")
    f_pack = b.add_frame("Quantize & Pack 3D Cell Key", "flock")

    gi = b.add("NodeGroupInput", -760, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 980, 0, frame=f_pack)

    # Frame-consistent random offset in [0, Cell Size)^3 (ID=0 ensures every boid shares same shift!)
    frame_tick = b.math("ROUND", -520, -180, frame=f_jit, label="Frame Tick", a=b.math("MULTIPLY", -640, -180, frame=f_jit, label="t * 120", a=(gi, "Time Seconds"), b=120.0))
    frame_seed = b.math("ADD", -360, -180, frame=f_jit, label="Seed + Tick", a=(frame_tick, "Value"), b=(gi, "Seed"))
    rand_u = b.add(
        "FunctionNodeRandomValue",
        -180,
        -180,
        frame=f_jit,
        label="Shared Grid Offset [0,1)^3",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Min": (0.0, 0.0, 0.0), "Max": (1.0, 1.0, 1.0), "ID": 0, "Seed": (frame_seed, "Value")},
    )
    jit_vec = b.vmath("SCALE", 20, -180, frame=f_jit, label="Offset * CellSize", a=(rand_u, "Value"), scale=(gi, "Cell Size"))
    jit_active = b.switch("VECTOR", 210, -140, frame=f_jit, label="Apply Jitter?", cond=(gi, "Use Jitter"), false_val=(0.0, 0.0, 0.0), true_val=(jit_vec, "Vector"))

    p_shift = b.vmath("ADD", 390, 40, frame=f_pack, label="p + Jitter", a=(gi, "Position"), b=(jit_active, "Output"))
    safe_cell = b.math("MAXIMUM", -360, 140, frame=f_pack, label="Safe CellSize", a=(gi, "Cell Size"), b=0.05)
    inv_cell = b.math("DIVIDE", -180, 140, frame=f_pack, label="1 / CellSize", a=1.0, b=(safe_cell, "Value"))
    grid_pos = b.vmath("SCALE", 560, 40, frame=f_pack, label="p / CellSize", a=(p_shift, "Vector"), scale=(inv_cell, "Value"))
    g_floor = b.vmath("FLOOR", 560, -120, frame=f_pack, label="Floor Cell Coords", a=(grid_pos, "Vector"))
    sep = b.add("ShaderNodeSeparateXYZ", 560, -280, frame=f_pack, label="Separate g_xyz", inputs={"Vector": (g_floor, "Vector")})

    # Clamp each axis to [-128, 127] and bias +128 -> [0, 255]
    cx = b.math("ADD", 740, 200, frame=f_pack, label="gx + 128", a=b.add("ShaderNodeClamp", 650, 200, frame=f_pack, label="Clamp X", inputs={"Value": (sep, "X"), "Min": -128.0, "Max": 127.0}), b=128.0)
    cy = b.math("ADD", 740, 0, frame=f_pack, label="gy + 128", a=b.add("ShaderNodeClamp", 650, 0, frame=f_pack, label="Clamp Y", inputs={"Value": (sep, "Y"), "Min": -128.0, "Max": 127.0}), b=128.0)
    cz = b.math("ADD", 740, -200, frame=f_pack, label="gz + 128", a=b.add("ShaderNodeClamp", 650, -200, frame=f_pack, label="Clamp Z", inputs={"Value": (sep, "Z"), "Min": -128.0, "Max": 127.0}), b=128.0)

    term_y = b.imath("MULTIPLY", 830, 0, frame=f_pack, label="256 * gy", a=(cy, "Value"), b=256)
    term_z = b.imath("MULTIPLY", 830, -200, frame=f_pack, label="65536 * gz", a=(cz, "Value"), b=65536)
    xy = b.imath("ADD", 880, 100, frame=f_pack, label="gx + 256*gy", a=(cx, "Value"), b=(term_y, "Value"))
    cell_id = b.imath("ADD", 920, -40, frame=f_pack, label="Pack Cell ID", a=(xy, "Value"), b=(term_z, "Value"))

    b.link(cell_id, "Value", go, "Cell ID")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Quantize 3D position into a collision-free staggered spatial hash Cell ID.", ["boids", "spatial-hash", "flocking"])
    return tree


def build_force_flock_hash(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Flock_Hash")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Velocity", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Cell ID", "NodeSocketInt", 0)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 3.0, min_value=0.0, max_value=100.0)
    b.add_input("Alignment Weight", "NodeSocketFloat", 2.5, min_value=0.0, max_value=100.0)
    b.add_input("Max Speed", "NodeSocketFloat", 9.0, min_value=0.1, max_value=200.0)

    b.add_output("Cohesion Force", "NodeSocketVector")
    b.add_output("Alignment Force", "NodeSocketVector")
    b.add_output("Neighbor Count", "NodeSocketInt")

    f_in = b.add_frame("Inputs", "inputs")
    f_acc = b.add_frame("O(N) Cell Accumulation", "flock")
    f_steer = b.add_frame("Cohesion & Alignment Steering", "flock")

    gi = b.add("NodeGroupInput", -780, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1040, 0, frame=f_steer)

    acc_pos = b.add(
        "GeometryNodeAccumulateField",
        -480,
        240,
        frame=f_acc,
        label="Sum Cell Positions",
        props={"data_type": "FLOAT_VECTOR", "domain": "POINT"},
        inputs={"Value": (gi, "Position"), "Group ID": (gi, "Cell ID")},
    )
    acc_vel = b.add(
        "GeometryNodeAccumulateField",
        -480,
        0,
        frame=f_acc,
        label="Sum Cell Velocities",
        props={"data_type": "FLOAT_VECTOR", "domain": "POINT"},
        inputs={"Value": (gi, "Velocity"), "Group ID": (gi, "Cell ID")},
    )
    acc_cnt = b.add(
        "GeometryNodeAccumulateField",
        -480,
        -240,
        frame=f_acc,
        label="Count Cell Members",
        props={"data_type": "INT", "domain": "POINT"},
        inputs={"Value": 1, "Group ID": (gi, "Cell ID")},
    )

    k = b.imath("SUBTRACT", -220, -240, frame=f_acc, label="k = Count - 1", a=(acc_cnt, "Total"), b=1)
    has_nb = b.cmp("INT", "GREATER_THAN", -20, -360, frame=f_acc, label="k > 0", a=(k, "Value"), b=0)
    k_safe = b.imath("MAXIMUM", -20, -200, frame=f_acc, label="max(k, 1)", a=(k, "Value"), b=1)
    inv_k = b.math("DIVIDE", 180, -200, frame=f_acc, label="1 / k_safe", a=1.0, b=(k_safe, "Value"))

    # Cohesion: avg_pos - self
    sum_other_pos = b.vmath("SUBTRACT", -220, 240, frame=f_steer, label="SumPos - Self", a=(acc_pos, "Total"), b=(gi, "Position"))
    avg_pos = b.vmath("SCALE", 180, 240, frame=f_steer, label="Avg Neighbor Pos", a=(sum_other_pos, "Vector"), scale=(inv_k, "Value"))
    to_center = b.vmath("SUBTRACT", 380, 240, frame=f_steer, label="To Cell Center", a=(avg_pos, "Vector"), b=(gi, "Position"))
    coh_len = b.vmath("LENGTH", 380, 80, frame=f_steer, label="|ToCenter|", a=(to_center, "Vector"))
    coh_nz = b.bmath("AND", 560, 80, frame=f_steer, label="Valid Cohesion", a=(has_nb, "Result"), b=b.cmp("FLOAT", "GREATER_THAN", 460, 40, frame=f_steer, label="Dist > 1e-4", a=(coh_len, "Value"), b=1e-4))
    coh_des = b.vmath("SCALE", 560, 240, frame=f_steer, label="Desired Cohesion Vel", a=b.vmath("NORMALIZE", 470, 240, frame=f_steer, label="Dir To Center", a=(to_center, "Vector")), scale=(gi, "Max Speed"))
    coh_raw = b.vmath("SCALE", 740, 240, frame=f_steer, label="Cohesion Steer", a=b.vmath("SUBTRACT", 650, 240, frame=f_steer, label="Des - Vel", a=(coh_des, "Vector"), b=(gi, "Velocity")), scale=(gi, "Cohesion Weight"))
    coh_out = b.switch("VECTOR", 880, 200, frame=f_steer, label="Cohesion Gate", cond=(coh_nz, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(coh_raw, "Vector"))

    # Alignment: avg_vel
    sum_other_vel = b.vmath("SUBTRACT", -220, 0, frame=f_steer, label="SumVel - Self", a=(acc_vel, "Total"), b=(gi, "Velocity"))
    avg_vel = b.vmath("SCALE", 180, 0, frame=f_steer, label="Avg Neighbor Vel", a=(sum_other_vel, "Vector"), scale=(inv_k, "Value"))
    ali_len = b.vmath("LENGTH", 380, -100, frame=f_steer, label="|AvgVel|", a=(avg_vel, "Vector"))
    ali_nz = b.bmath("AND", 560, -160, frame=f_steer, label="Valid Align", a=(has_nb, "Result"), b=b.cmp("FLOAT", "GREATER_THAN", 460, -180, frame=f_steer, label="|AvgVel| > 1e-4", a=(ali_len, "Value"), b=1e-4))
    ali_des = b.vmath("SCALE", 560, 0, frame=f_steer, label="Desired Align Vel", a=b.vmath("NORMALIZE", 470, 0, frame=f_steer, label="Dir AvgVel", a=(avg_vel, "Vector")), scale=(gi, "Max Speed"))
    ali_raw = b.vmath("SCALE", 740, 0, frame=f_steer, label="Alignment Steer", a=b.vmath("SUBTRACT", 650, 0, frame=f_steer, label="Des - Vel", a=(ali_des, "Vector"), b=(gi, "Velocity")), scale=(gi, "Alignment Weight"))
    ali_out = b.switch("VECTOR", 880, -40, frame=f_steer, label="Alignment Gate", cond=(ali_nz, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(ali_raw, "Vector"))

    b.link(coh_out, "Output", go, "Cohesion Force")
    b.link(ali_out, "Output", go, "Alignment Force")
    b.link(k, "Value", go, "Neighbor Count")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Zero-loop O(N) Cohesion and Alignment using Accumulate Field grouped by Cell ID.", ["boids", "spatial-hash", "flocking"])
    return tree


def _add_single_sep_pass(b: NodeBuilder, frame, x0: float, y0: float, geo_sock, pos_sock, group_id_sock, sep_rad_sock, sep_w_sock):
    ion = b.add("GeometryNodeIndexOfNearest", x0, y0, frame=frame, label="Index of Nearest", inputs={"Position": pos_sock, "Group ID": group_id_sock})
    samp = b.add(
        "GeometryNodeSampleIndex",
        x0 + 210,
        y0,
        frame=frame,
        label="Nearest Position",
        props={"data_type": "FLOAT_VECTOR", "domain": "POINT"},
        inputs={"Geometry": geo_sock, "Value": pos_sock, "Index": (ion, "Index")},
    )
    diff = b.vmath("SUBTRACT", x0 + 410, y0, frame=frame, label="Self - Nearest", a=pos_sock, b=(samp, "Value"))
    dist = b.vmath("LENGTH", x0 + 600, y0 - 120, frame=frame, label="Distance d", a=(diff, "Vector"))

    within = b.bmath(
        "AND",
        x0 + 790,
        y0 + 120,
        frame=frame,
        label="HasNeighbor & d < R",
        a=(ion, "Has Neighbor"),
        b=b.cmp("FLOAT", "LESS_THAN", x0 + 700, y0 + 120, frame=frame, label="d < SepRadius", a=(dist, "Value"), b=sep_rad_sock),
    )

    safe_rad = b.math("MAXIMUM", x0 + 600, y0 - 260, frame=frame, label="Safe R_sep", a=sep_rad_sock, b=0.05)
    ratio = b.add("ShaderNodeClamp", x0 + 780, y0 - 220, frame=frame, label="clamp(d/R,0,1)", inputs={"Value": b.math("DIVIDE", x0 + 700, y0 - 220, frame=frame, label="d / R_sep", a=(dist, "Value"), b=(safe_rad, "Value"))})
    one_m = b.math("SUBTRACT", x0 + 940, y0 - 220, frame=frame, label="1 - d/R", a=1.0, b=(ratio, "Result"))
    falloff = b.math("MULTIPLY", x0 + 1110, y0 - 220, frame=frame, label="(1 - d/R)^2", a=(one_m, "Value"), b=(one_m, "Value"))
    strength = b.math("MULTIPLY", x0 + 1270, y0 - 220, frame=frame, label="Falloff * Weight", a=(falloff, "Value"), b=sep_w_sock)

    # Zero-distance guard so overlapping points push apart cleanly
    is_coinc = b.cmp("FLOAT", "LESS_THAN", x0 + 790, y0 - 30, frame=frame, label="d < 1e-4", a=(dist, "Value"), b=1e-4)
    push_unit = b.switch(
        "VECTOR",
        x0 + 980,
        y0,
        frame=frame,
        label="Safe Away Dir",
        cond=(is_coinc, "Result"),
        false_val=b.vmath("NORMALIZE", x0 + 790, y0 - 90, frame=frame, label="Normalize Diff", a=(diff, "Vector")),
        true_val=(0.0, 0.0, 1.0),
    )
    force_raw = b.vmath("SCALE", x0 + 1180, y0, frame=frame, label="Force Raw", a=(push_unit, "Output"), scale=(strength, "Value"))
    force_gated = b.switch("VECTOR", x0 + 1370, y0 + 40, frame=frame, label="Separation Gate", cond=(within, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(force_raw, "Vector"))
    return force_gated, dist, ion


def build_force_separation(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Separation")
    b = NodeBuilder(tree)

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Separation Radius", "NodeSocketFloat", 1.35, min_value=0.05, max_value=50.0)
    b.add_input("Separation Weight", "NodeSocketFloat", 8.5, min_value=0.0, max_value=200.0)
    b.add_input("Multi Pass", "NodeSocketBool", True)
    b.add_input("Time Seconds", "NodeSocketFloat", 0.0)

    b.add_output("Separation Force", "NodeSocketVector")
    b.add_output("Nearest Distance", "NodeSocketFloat")

    f_in = b.add_frame("Inputs", "inputs")
    f_p0 = b.add_frame("Pass 0: Global KD-Tree Nearest", "flock")
    f_p1 = b.add_frame("Pass 1: Parity Subgroup Nearest (No Double Count)", "flock")

    gi = b.add("NodeGroupInput", -900, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1180, 0, frame=f_p0)

    f0, d0, ion0 = _add_single_sep_pass(
        b, f_p0, -600, 220,
        (gi, "Geometry"), (gi, "Position"), 0, (gi, "Separation Radius"), (gi, "Separation Weight")
    )

    # Pass 1: random 2-way parity split using frame-varying seed
    tick = b.math("ROUND", -820, -340, frame=f_p1, label="Frame Tick", a=b.math("MULTIPLY", -920, -340, frame=f_p1, label="t * 60", a=(gi, "Time Seconds"), b=60.0))
    parity = b.add(
        "FunctionNodeRandomValue",
        -660,
        -340,
        frame=f_p1,
        label="Parity Group [0,1]",
        props={"data_type": "INT"},
        inputs={"Min": 0, "Max": 1, "Seed": (tick, "Value")},
    )
    f1, _d1, ion1 = _add_single_sep_pass(
        b, f_p1, -460, -260,
        (gi, "Geometry"), (gi, "Position"), (parity, "Value"), (gi, "Separation Radius"), (gi, "Separation Weight")
    )
    diff_nb = b.cmp("INT", "NOT_EQUAL", 920, -140, frame=f_p1, label="idx1 != idx0", a=(ion1, "Index"), b=(ion0, "Index"))
    use_p1 = b.bmath("AND", 1000, -60, frame=f_p1, label="Apply Pass 1?", a=(gi, "Multi Pass"), b=(diff_nb, "Result"))
    f1_scaled = b.vmath("SCALE", 920, -260, frame=f_p1, label="0.65 * Pass1", a=(f1, "Output"), scale=0.65)
    f1_gated = b.switch("VECTOR", 1050, -140, frame=f_p1, label="Pass 1 Gate", cond=(use_p1, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(f1_scaled, "Vector"))

    f_total = b.vmath("ADD", 1120, 80, frame=f_p0, label="Total Separation", a=(f0, "Output"), b=(f1_gated, "Output"))
    b.link(f_total, "Vector", go, "Separation Force")
    b.link(d0, "Value", go, "Nearest Distance")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "O(N log N) inverse-quadratic separation using Index of Nearest + optional parity multi-pass.", ["boids", "separation", "kd-tree"])
    return tree


def build_force_flock_exact(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Flock_Exact")
    b = NodeBuilder(tree)

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Velocity", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Neighbor Radius", "NodeSocketFloat", 2.8, min_value=0.1, max_value=100.0)
    b.add_input("Separation Radius", "NodeSocketFloat", 1.35, min_value=0.05, max_value=50.0)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 3.0, min_value=0.0, max_value=100.0)
    b.add_input("Alignment Weight", "NodeSocketFloat", 2.5, min_value=0.0, max_value=100.0)
    b.add_input("Separation Weight", "NodeSocketFloat", 8.5, min_value=0.0, max_value=200.0)
    b.add_input("Max Speed", "NodeSocketFloat", 9.0, min_value=0.1, max_value=200.0)
    b.add_input("Max Checks", "NodeSocketInt", 400, min_value=1, max_value=2000)

    b.add_output("Cohesion Force", "NodeSocketVector")
    b.add_output("Alignment Force", "NodeSocketVector")
    b.add_output("Separation Force", "NodeSocketVector")
    b.add_output("Neighbor Count", "NodeSocketInt")

    f_in = b.add_frame("Inputs & Loop Bounds", "inputs")
    f_loop = b.add_frame("O(N^2) Repeat Zone Exact Neighbor Loop", "flock")
    f_out = b.add_frame("Resolve Exact Steering Forces", "flock")

    gi = b.add("NodeGroupInput", -1100, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1600, 0, frame=f_out)

    dom = b.add("GeometryNodeAttributeDomainSize", -860, 220, frame=f_in, label="Point Count", props={"component": "POINTCLOUD"}, inputs={"Geometry": (gi, "Geometry")})
    iters = b.imath("MINIMUM", -660, 220, frame=f_in, label="min(N, MaxChecks)", a=(dom, "Point Count"), b=(gi, "Max Checks"))

    # Initialize temporary accumulators on Geometry
    s0 = b.add("GeometryNodeStoreNamedAttribute", -660, 40, frame=f_in, label="Init _ex_pos", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (gi, "Geometry"), "Name": "_ex_pos", "Value": (0.0, 0.0, 0.0)})
    s1 = b.add("GeometryNodeStoreNamedAttribute", -470, 40, frame=f_in, label="Init _ex_vel", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (s0, "Geometry"), "Name": "_ex_vel", "Value": (0.0, 0.0, 0.0)})
    s2 = b.add("GeometryNodeStoreNamedAttribute", -280, 40, frame=f_in, label="Init _ex_sep", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (s1, "Geometry"), "Name": "_ex_sep", "Value": (0.0, 0.0, 0.0)})
    s3 = b.add("GeometryNodeStoreNamedAttribute", -90, 40, frame=f_in, label="Init _ex_cnt", props={"data_type": "INT", "domain": "POINT"}, inputs={"Geometry": (s2, "Geometry"), "Name": "_ex_cnt", "Value": 0})

    rep_in = b.add("GeometryNodeRepeatInput", 120, 40, frame=f_loop, label="Repeat Input")
    rep_out = b.add("GeometryNodeRepeatOutput", 1120, 40, frame=f_loop, label="Repeat Output")
    rep_in.pair_with_output(rep_out)

    b.link(s3, "Geometry", rep_in, "Geometry")
    b.link(iters, "Value", rep_in, "Iterations")

    idx_self = b.add("GeometryNodeInputIndex", 260, 320, frame=f_loop, label="Self Index")
    not_self = b.cmp("INT", "NOT_EQUAL", 440, 320, frame=f_loop, label="i != j", a=(idx_self, "Index"), b=(rep_in, "Iteration"))

    other_p = b.add("GeometryNodeSampleIndex", 260, 140, frame=f_loop, label="Sample Pos[j]", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_in, "Geometry"), "Value": (gi, "Position"), "Index": (rep_in, "Iteration")})
    other_v = b.add("GeometryNodeSampleIndex", 260, -40, frame=f_loop, label="Sample Vel[j]", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_in, "Geometry"), "Value": (gi, "Velocity"), "Index": (rep_in, "Iteration")})

    diff = b.vmath("SUBTRACT", 440, 120, frame=f_loop, label="p_i - p_j", a=(gi, "Position"), b=(other_p, "Value"))
    dist = b.vmath("LENGTH", 440, -40, frame=frame if False else f_loop, label="d_ij", a=(diff, "Vector"))

    in_nb = b.bmath("AND", 620, 260, frame=f_loop, label="Valid Neighbor", a=(not_self, "Result"), b=b.cmp("FLOAT", "LESS_THAN", 530, 260, frame=f_loop, label="d < R_nb", a=(dist, "Value"), b=(gi, "Neighbor Radius")))
    in_sep = b.bmath("AND", 620, -140, frame=f_loop, label="Valid Sep", a=(not_self, "Result"), b=b.cmp("FLOAT", "LESS_THAN", 530, -140, frame=f_loop, label="d < R_sep", a=(dist, "Value"), b=(gi, "Separation Radius")))

    # Read running accumulators
    r_pos = b.add("GeometryNodeInputNamedAttribute", 260, -240, frame=f_loop, label="Read _ex_pos", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_pos"})
    r_vel = b.add("GeometryNodeInputNamedAttribute", 260, -360, frame=f_loop, label="Read _ex_vel", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_vel"})
    r_sep = b.add("GeometryNodeInputNamedAttribute", 260, -480, frame=f_loop, label="Read _ex_sep", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_sep"})
    r_cnt = b.add("GeometryNodeInputNamedAttribute", 260, -600, frame=f_loop, label="Read _ex_cnt", props={"data_type": "INT"}, inputs={"Name": "_ex_cnt"})

    add_p = b.vmath("ADD", 680, 100, frame=f_loop, label="+ Pos[j]", a=(r_pos, "Attribute"), b=b.switch("VECTOR", 580, 100, frame=f_loop, label="Mask Pos[j]", cond=(in_nb, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(other_p, "Value")))
    add_v = b.vmath("ADD", 680, -40, frame=f_loop, label="+ Vel[j]", a=(r_vel, "Attribute"), b=b.switch("VECTOR", 580, -40, frame=f_loop, label="Mask Vel[j]", cond=(in_nb, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(other_v, "Value")))
    add_c = b.imath("ADD", 680, -420, frame=f_loop, label="+ 1", a=(r_cnt, "Attribute"), b=b.switch("INT", 580, -420, frame=f_loop, label="Mask +1", cond=(in_nb, "Boolean"), false_val=0, true_val=1))

    # Separation contribution
    safe_rsep = b.math("MAXIMUM", 530, -280, frame=f_loop, label="Safe R_sep", a=(gi, "Separation Radius"), b=0.05)
    t_sep = b.add("ShaderNodeClamp", 630, -280, frame=f_loop, label="d / R_sep", inputs={"Value": b.math("DIVIDE", 580, -280, frame=f_loop, label="d/R", a=(dist, "Value"), b=(safe_rsep, "Value"))})
    one_m_t = b.math("SUBTRACT", 710, -280, frame=f_loop, label="1 - d/R", a=1.0, b=(t_sep, "Result"))
    fall_sep = b.math("MULTIPLY", 790, -280, frame=f_loop, label="(1-d/R)^2", a=(one_m_t, "Value"), b=(one_m_t, "Value"))
    sep_vec = b.vmath("SCALE", 790, -160, frame=f_loop, label="Sep Term", a=b.vmath("NORMALIZE", 690, -160, frame=f_loop, label="Away Dir", a=(diff, "Vector")), scale=(fall_sep, "Value"))
    add_s = b.vmath("ADD", 890, -180, frame=f_loop, label="+ Sep", a=(r_sep, "Attribute"), b=b.switch("VECTOR", 840, -180, frame=f_loop, label="Mask Sep", cond=(in_sep, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(sep_vec, "Vector")))

    w0 = b.add("GeometryNodeStoreNamedAttribute", 940, 120, frame=f_loop, label="Write _ex_pos", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_in, "Geometry"), "Name": "_ex_pos", "Value": (add_p, "Vector")})
    w1 = b.add("GeometryNodeStoreNamedAttribute", 990, 40, frame=f_loop, label="Write _ex_vel", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (w0, "Geometry"), "Name": "_ex_vel", "Value": (add_v, "Vector")})
    w2 = b.add("GeometryNodeStoreNamedAttribute", 1040, -40, frame=f_loop, label="Write _ex_sep", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (w1, "Geometry"), "Name": "_ex_sep", "Value": (add_s, "Vector")})
    w3 = b.add("GeometryNodeStoreNamedAttribute", 1080, -120, frame=f_loop, label="Write _ex_cnt", props={"data_type": "INT", "domain": "POINT"}, inputs={"Geometry": (w2, "Geometry"), "Name": "_ex_cnt", "Value": (add_c, "Value")})
    b.link(w3, "Geometry", rep_out, "Geometry")

    # Resolve outputs safely via SampleIndex on rep_out.Geometry so caller never needs _ex_* attrs!
    idx_out = b.add("GeometryNodeInputIndex", 1180, -340, frame=f_out, label="Caller Index")
    res_pos = b.add("GeometryNodeSampleIndex", 1240, 220, frame=f_out, label="Read Total Pos", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_out, "Geometry"), "Value": b.add("GeometryNodeInputNamedAttribute", 1150, 220, frame=f_out, props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_pos"}), "Index": (idx_out, "Index")})
    res_vel = b.add("GeometryNodeSampleIndex", 1240, 40, frame=f_out, label="Read Total Vel", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_out, "Geometry"), "Value": b.add("GeometryNodeInputNamedAttribute", 1150, 40, frame=f_out, props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_vel"}), "Index": (idx_out, "Index")})
    res_sep = b.add("GeometryNodeSampleIndex", 1240, -140, frame=f_out, label="Read Total Sep", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (rep_out, "Geometry"), "Value": b.add("GeometryNodeInputNamedAttribute", 1150, -140, frame=f_out, props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "_ex_sep"}), "Index": (idx_out, "Index")})
    res_cnt = b.add("GeometryNodeSampleIndex", 1240, -320, frame=f_out, label="Read Count", props={"data_type": "INT", "domain": "POINT"}, inputs={"Geometry": (rep_out, "Geometry"), "Value": b.add("GeometryNodeInputNamedAttribute", 1150, -320, frame=f_out, props={"data_type": "INT"}, inputs={"Name": "_ex_cnt"}), "Index": (idx_out, "Index")})

    has_any = b.cmp("INT", "GREATER_THAN", 1360, -280, frame=f_out, label="Count > 0", a=(res_cnt, "Value"), b=0)
    inv_cnt = b.math("DIVIDE", 1360, -160, frame=f_out, label="1 / max(cnt,1)", a=1.0, b=b.imath("MAXIMUM", 1320, -220, frame=f_out, label="max(cnt,1)", a=(res_cnt, "Value"), b=1))

    avg_p = b.vmath("SCALE", 1360, 220, frame=f_out, label="Avg Pos", a=(res_pos, "Value"), scale=(inv_cnt, "Value"))
    to_c = b.vmath("SUBTRACT", 1420, 220, frame=f_out, label="To Center", a=(avg_p, "Vector"), b=(gi, "Position"))
    c_des = b.vmath("SCALE", 1470, 220, frame=f_out, label="Desired Coh", a=b.vmath("NORMALIZE", 1440, 280, frame=f_out, a=(to_c, "Vector")), scale=(gi, "Max Speed"))
    c_frc = b.switch("VECTOR", 1520, 220, frame=f_out, label="Cohesion Gate", cond=(has_any, "Result"), false_val=(0.0, 0.0, 0.0), true_val=b.vmath("SCALE", 1490, 150, frame=f_out, a=b.vmath("SUBTRACT", 1460, 150, frame=f_out, a=(c_des, "Vector"), b=(gi, "Velocity")), scale=(gi, "Cohesion Weight")))

    avg_v = b.vmath("SCALE", 1360, 40, frame=f_out, label="Avg Vel", a=(res_vel, "Value"), scale=(inv_cnt, "Value"))
    a_des = b.vmath("SCALE", 1440, 40, frame=f_out, label="Desired Align", a=b.vmath("NORMALIZE", 1400, 40, frame=f_out, a=(avg_v, "Vector")), scale=(gi, "Max Speed"))
    a_frc = b.switch("VECTOR", 1520, 40, frame=f_out, label="Align Gate", cond=(has_any, "Result"), false_val=(0.0, 0.0, 0.0), true_val=b.vmath("SCALE", 1490, -20, frame=f_out, a=b.vmath("SUBTRACT", 1460, -20, frame=f_out, a=(a_des, "Vector"), b=(gi, "Velocity")), scale=(gi, "Alignment Weight")))

    s_frc = b.vmath("SCALE", 1520, -140, frame=f_out, label="Separation Force", a=(res_sep, "Value"), scale=(gi, "Separation Weight"))

    b.link(c_frc, "Output", go, "Cohesion Force")
    b.link(a_frc, "Output", go, "Alignment Force")
    b.link(s_frc, "Vector", go, "Separation Force")
    b.link(res_cnt, "Value", go, "Neighbor Count")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Reference O(N^2) Repeat Zone exact neighbor boids solver for accuracy/performance comparisons.", ["boids", "flocking", "repeat-zone"])
    return tree


def build_force_wander(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Wander")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Time Seconds", "NodeSocketFloat", 0.0)
    b.add_input("Noise Scale", "NodeSocketFloat", 0.22, min_value=0.01, max_value=10.0)
    b.add_input("Noise Speed", "NodeSocketFloat", 0.55, min_value=0.0, max_value=10.0)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.8, min_value=0.0, max_value=100.0)
    b.add_output("Wander Force", "NodeSocketVector")

    f_in = b.add_frame("Inputs", "inputs")
    f_w = b.add_frame("4D Curl-Like Turbulence", "flock")

    gi = b.add("NodeGroupInput", -540, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 620, 0, frame=f_w)

    p_scaled = b.vmath("SCALE", -300, 120, frame=f_w, label="p * Scale", a=(gi, "Position"), scale=(gi, "Noise Scale"))
    w_time = b.math("MULTIPLY", -300, -80, frame=f_w, label="t * Speed", a=(gi, "Time Seconds"), b=(gi, "Noise Speed"))
    noise = b.add(
        "ShaderNodeTexNoise",
        -80,
        40,
        frame=f_w,
        label="4D Noise",
        props={"noise_dimensions": "4D"},
        inputs={"Vector": (p_scaled, "Vector"), "W": (w_time, "Value"), "Scale": 1.0, "Detail": 1.5},
    )
    centered = b.vmath("SUBTRACT", 140, 40, frame=f_w, label="Noise - 0.5", a=(noise, "Color"), b=(0.5, 0.5, 0.5))
    remap = b.vmath("SCALE", 310, 40, frame=f_w, label="* 2.0 [-1, 1]", a=(centered, "Vector"), scale=2.0)
    out = b.vmath("SCALE", 460, 40, frame=f_w, label="* Wander Weight", a=(remap, "Vector"), scale=(gi, "Wander Weight"))
    b.link(out, "Vector", go, "Wander Force")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "4D procedural noise turbulence steering force.", ["boids", "forces", "noise"])
    return tree


def build_flocking_groups(groups: dict, mark_assets: bool = False) -> dict:
    sh = build_spatial_hash_id(mark_assets=mark_assets)
    fh = build_force_flock_hash(mark_assets=mark_assets)
    sep = build_force_separation(mark_assets=mark_assets)
    ex = build_force_flock_exact(mark_assets=mark_assets)
    wnd = build_force_wander(mark_assets=mark_assets)
    return {sh.name: sh, fh.name: fh, sep.name: sep, ex.name: ex, wnd.name: wnd}
