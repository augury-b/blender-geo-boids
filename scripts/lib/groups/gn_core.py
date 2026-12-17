"""Core kinematics node groups: initialization, clamps, bounds, integration, and banking."""

import bpy
from ..node_layout import NodeBuilder, mark_as_asset, validate_tree


def _get_or_new_tree(name: str) -> bpy.types.NodeTree:
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    return bpy.data.node_groups.new(name, "GeometryNodeTree")


def build_clamp_vector_length(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Clamp_Vector_Length")
    b = NodeBuilder(tree)

    b.add_input("Vector", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Min Length", "NodeSocketFloat", 0.0, min_value=0.0, max_value=100.0)
    b.add_input("Max Length", "NodeSocketFloat", 10.0, min_value=0.0, max_value=500.0)
    b.add_input("Fallback", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_output("Vector", "NodeSocketVector")

    f_in = b.add_frame("Inputs", "inputs")
    f_math = b.add_frame("Length Clamp & Zero Guard", "physics")

    gi = b.add("NodeGroupInput", -500, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 620, 0, frame=f_math)

    v_len = b.vmath("LENGTH", -240, 120, frame=f_math, label="Vector Length", a=(gi, "Vector"))
    is_tiny = b.cmp("FLOAT", "LESS_THAN", -20, 220, frame=f_math, label="Len < 1e-4", a=(v_len, "Value"), b=1e-4)
    v_norm = b.vmath("NORMALIZE", -20, 60, frame=f_math, label="Normalize", a=(gi, "Vector"))
    safe_dir = b.switch(
        "VECTOR",
        200,
        140,
        frame=f_math,
        label="Safe Unit Dir",
        cond=(is_tiny, "Result"),
        false_val=(v_norm, "Vector"),
        true_val=(gi, "Fallback"),
    )
    clamped = b.add(
        "ShaderNodeClamp",
        -20,
        -110,
        frame=f_math,
        label="Clamp [Min, Max]",
        inputs={"Value": (v_len, "Value"), "Min": (gi, "Min Length"), "Max": (gi, "Max Length")},
    )
    scaled = b.vmath("SCALE", 410, 40, frame=f_math, label="Scale Clamped", a=(safe_dir, "Output"), scale=(clamped, "Result"))
    b.link(scaled, "Vector", go, "Vector")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Safely clamp vector magnitude to [Min, Max] with zero-length fallback.", ["boids", "core", "math"])
    return tree


def build_init_particles(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Init_Particles")
    b = NodeBuilder(tree)

    b.add_input("Count", "NodeSocketInt", 1000, min_value=1, max_value=100000)
    b.add_input("Spawn Radius", "NodeSocketFloat", 7.5, min_value=0.1, max_value=200.0)
    b.add_input("Initial Speed", "NodeSocketFloat", 6.0, min_value=0.0, max_value=100.0)
    b.add_input("Seed", "NodeSocketInt", 42)
    b.add_output("Points", "NodeSocketGeometry")

    f_in = b.add_frame("Spawn Parameters", "inputs")
    f_pos = b.add_frame("Uniform Spherical Spawn", "physics")
    f_attr = b.add_frame("Initialize State Attributes", "inputs")

    gi = b.add("NodeGroupInput", -700, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1320, 0, frame=f_attr)

    pts = b.add("GeometryNodePoints", -430, 120, frame=f_pos, label="Create Point Cloud", inputs={"Count": (gi, "Count")})

    # Uniform sphere position: dir * (u^(1/3) * Spawn Radius)
    seed_p = b.imath("ADD", -430, -100, frame=f_pos, label="Seed + 1", a=(gi, "Seed"), b=1)
    r_dir = b.add(
        "FunctionNodeRandomValue",
        -210,
        -60,
        frame=f_pos,
        label="Random Sphere Dir",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Min": (-1.0, -1.0, -1.0), "Max": (1.0, 1.0, 1.0), "Seed": (seed_p, "Value")},
    )
    r_safe = b.vmath("ADD", 0, -60, frame=f_pos, label="Zero Guard", a=(r_dir, "Value"), b=(0.001, 0.002, 0.003))
    p_dir = b.vmath("NORMALIZE", 200, -60, frame=f_pos, label="Unit Dir", a=(r_safe, "Vector"))

    seed_r = b.imath("ADD", -430, -280, frame=f_pos, label="Seed + 2", a=(gi, "Seed"), b=2)
    r_u = b.add(
        "FunctionNodeRandomValue",
        -210,
        -280,
        frame=f_pos,
        label="Random Radius U",
        props={"data_type": "FLOAT"},
        inputs={"Min": 0.02, "Max": 1.0, "Seed": (seed_r, "Value")},
    )
    r_cbrt = b.math("POWER", 0, -280, frame=f_pos, label="U^(1/3)", a=(r_u, "Value"), b=0.333333)
    r_dist = b.math("MULTIPLY", 200, -280, frame=f_pos, label="* Spawn Radius", a=(r_cbrt, "Value"), b=(gi, "Spawn Radius"))
    spawn_pos = b.vmath("SCALE", 400, -140, frame=f_pos, label="Spawn Position", a=(p_dir, "Vector"), scale=(r_dist, "Value"))

    set_pos = b.add(
        "GeometryNodeSetPosition",
        600,
        120,
        frame=f_pos,
        label="Set Initial Positions",
        inputs={"Geometry": (pts, "Points"), "Position": (spawn_pos, "Vector")},
    )

    # Initial Velocity
    seed_v = b.imath("ADD", -430, -520, frame=f_attr, label="Seed + 3", a=(gi, "Seed"), b=3)
    v_rand = b.add(
        "FunctionNodeRandomValue",
        -210,
        -520,
        frame=f_attr,
        label="Random Vel Dir",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Min": (-1.0, -1.0, -1.0), "Max": (1.0, 1.0, 1.0), "Seed": (seed_v, "Value")},
    )
    v_safe = b.vmath("ADD", 0, -520, frame=f_attr, label="Vel Zero Guard", a=(v_rand, "Value"), b=(0.001, 0.01, 0.002))
    v_unit = b.vmath("NORMALIZE", 200, -520, frame=f_attr, label="Unit Vel", a=(v_safe, "Vector"))
    v_init = b.vmath("SCALE", 400, -520, frame=f_attr, label="Initial Velocity", a=(v_unit, "Vector"), scale=(gi, "Initial Speed"))

    # Seed phase & flap phase
    seed_ph = b.imath("ADD", -430, -720, frame=f_attr, label="Seed + 4", a=(gi, "Seed"), b=4)
    rand_phase = b.add(
        "FunctionNodeRandomValue",
        -210,
        -720,
        frame=f_attr,
        label="Seed Phase [0,1]",
        props={"data_type": "FLOAT"},
        inputs={"Min": 0.0, "Max": 1.0, "Seed": (seed_ph, "Value")},
    )
    flap_phase = b.math("MULTIPLY", 0, -720, frame=f_attr, label="Flap Phase [0, 2pi]", a=(rand_phase, "Value"), b=6.283185)

    st_vel = b.add(
        "GeometryNodeStoreNamedAttribute",
        820,
        120,
        frame=f_attr,
        label="Store velocity",
        props={"data_type": "FLOAT_VECTOR", "domain": "POINT"},
        inputs={"Geometry": (set_pos, "Geometry"), "Name": "velocity", "Value": (v_init, "Vector")},
    )
    st_seed = b.add(
        "GeometryNodeStoreNamedAttribute",
        820,
        -80,
        frame=f_attr,
        label="Store seed_phase",
        props={"data_type": "FLOAT", "domain": "POINT"},
        inputs={"Geometry": (st_vel, "Geometry"), "Name": "seed_phase", "Value": (rand_phase, "Value")},
    )
    st_flap = b.add(
        "GeometryNodeStoreNamedAttribute",
        820,
        -280,
        frame=f_attr,
        label="Store flap_phase",
        props={"data_type": "FLOAT", "domain": "POINT"},
        inputs={"Geometry": (st_seed, "Geometry"), "Name": "flap_phase", "Value": (flap_phase, "Value")},
    )
    st_acc = b.add(
        "GeometryNodeStoreNamedAttribute",
        1060,
        120,
        frame=f_attr,
        label="Store accel_smooth",
        props={"data_type": "FLOAT_VECTOR", "domain": "POINT"},
        inputs={"Geometry": (st_flap, "Geometry"), "Name": "accel_smooth", "Value": (0.0, 0.0, 0.0)},
    )
    st_luma = b.add(
        "GeometryNodeStoreNamedAttribute",
        1060,
        -80,
        frame=f_attr,
        label="Store boid_luma",
        props={"data_type": "FLOAT", "domain": "POINT"},
        inputs={"Geometry": (st_acc, "Geometry"), "Name": "boid_luma", "Value": 1.0},
    )
    idx_node = b.add("GeometryNodeInputIndex", 820, -460, frame=f_attr, label="Initial Index")
    st_tidx = b.add(
        "GeometryNodeStoreNamedAttribute",
        1060,
        -280,
        frame=f_attr,
        label="Store target_idx",
        props={"data_type": "INT", "domain": "POINT"},
        inputs={"Geometry": (st_luma, "Geometry"), "Name": "target_idx", "Value": (idx_node, "Index")},
    )

    b.link(st_tidx, "Geometry", go, "Points")
    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Generate initial boid point cloud with spherical scatter and state attributes.", ["boids", "core", "init"])
    return tree


def build_force_bounds(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Force_Bounds")
    b = NodeBuilder(tree)

    b.add_input("Position", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Bounds Center", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Bounds Radius", "NodeSocketFloat", 13.0, min_value=1.0, max_value=200.0)
    b.add_input("Soft Margin", "NodeSocketFloat", 4.0, min_value=0.1, max_value=50.0)
    b.add_input("Bounds Weight", "NodeSocketFloat", 10.0, min_value=0.0, max_value=100.0)
    b.add_output("Bounds Force", "NodeSocketVector")

    f_in = b.add_frame("Inputs", "inputs")
    f_bnd = b.add_frame("Soft Spherical Containment", "flock")

    gi = b.add("NodeGroupInput", -540, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 760, 0, frame=f_bnd)

    to_ctr = b.vmath("SUBTRACT", -300, 140, frame=f_bnd, label="Center - Pos", a=(gi, "Bounds Center"), b=(gi, "Position"))
    dist = b.vmath("LENGTH", -100, 140, frame=f_bnd, label="Dist from Center", a=(to_ctr, "Vector"))
    soft_start = b.math(
        "MAXIMUM",
        -300,
        -120,
        frame=f_bnd,
        label="Soft Start Radius",
        a=0.0,
        b=b.math("SUBTRACT", -500, -160, frame=f_bnd, label="R - Margin", a=(gi, "Bounds Radius"), b=(gi, "Soft Margin")),
    )
    over = b.math("SUBTRACT", -100, -40, frame=f_bnd, label="Dist - SoftStart", a=(dist, "Value"), b=(soft_start, "Value"))
    margin_safe = b.math("MAXIMUM", -100, -200, frame=f_bnd, label="Safe Margin", a=(gi, "Soft Margin"), b=0.05)
    norm_over = b.math("DIVIDE", 110, -80, frame=f_bnd, label="Normalized Excess", a=(over, "Value"), b=(margin_safe, "Value"))
    excess = b.math("MAXIMUM", 110, -240, frame=f_bnd, label="Clamp >= 0", a=(norm_over, "Value"), b=0.0)
    quad = b.math("MULTIPLY", 310, -140, frame=f_bnd, label="Excess^2", a=(excess, "Value"), b=(excess, "Value"))
    mag = b.math("MULTIPLY", 310, -300, frame=f_bnd, label="* Bounds Weight", a=(quad, "Value"), b=(gi, "Bounds Weight"))

    is_ctr = b.cmp("FLOAT", "LESS_THAN", 110, 260, frame=f_bnd, label="Dist < 1e-4", a=(dist, "Value"), b=1e-4)
    inward_dir = b.vmath("NORMALIZE", 110, 100, frame=f_bnd, label="Inward Unit Dir", a=(to_ctr, "Vector"))
    safe_dir = b.switch(
        "VECTOR",
        310,
        140,
        frame=f_bnd,
        label="Safe Inward Dir",
        cond=(is_ctr, "Result"),
        false_val=(inward_dir, "Vector"),
        true_val=(0.0, 0.0, 0.0),
    )
    force = b.vmath("SCALE", 530, 40, frame=f_bnd, label="Bounds Force", a=(safe_dir, "Output"), scale=(mag, "Value"))
    b.link(force, "Vector", go, "Bounds Force")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Quadratic soft spherical containment force.", ["boids", "forces", "bounds"])
    return tree


def build_integrate_motion(clamp_group: bpy.types.NodeTree, mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Integrate_Motion")
    b = NodeBuilder(tree)

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Delta Time", "NodeSocketFloat", 1.0 / 24.0, min_value=0.0, max_value=0.2)
    b.add_input("Steering Force", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Max Force", "NodeSocketFloat", 24.0, min_value=0.1, max_value=500.0)
    b.add_input("Min Speed", "NodeSocketFloat", 3.0, min_value=0.0, max_value=100.0)
    b.add_input("Max Speed", "NodeSocketFloat", 9.0, min_value=0.1, max_value=200.0)
    b.add_input("Drag", "NodeSocketFloat", 0.25, min_value=0.0, max_value=10.0)
    b.add_input("Arrive Blend", "NodeSocketFloat", 0.0, min_value=0.0, max_value=1.0)
    b.add_input("Flap Rate", "NodeSocketFloat", 12.0, min_value=0.0, max_value=60.0)

    b.add_output("Geometry", "NodeSocketGeometry")
    b.add_output("Velocity", "NodeSocketVector")
    b.add_output("Speed", "NodeSocketFloat")

    f_in = b.add_frame("Inputs & State Attributes", "inputs")
    f_kin = b.add_frame("Semi-Implicit Euler Integration", "physics")
    f_store = b.add_frame("Store Next Frame State", "physics")

    gi = b.add("NodeGroupInput", -900, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1320, 0, frame=f_store)

    pos = b.add("GeometryNodeInputPosition", -680, 260, frame=f_in, label="Position")
    attr_vel = b.add(
        "GeometryNodeInputNamedAttribute",
        -680,
        100,
        frame=f_in,
        label="Read velocity",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Name": "velocity"},
    )
    attr_acc = b.add(
        "GeometryNodeInputNamedAttribute",
        -680,
        -60,
        frame=f_in,
        label="Read accel_smooth",
        props={"data_type": "FLOAT_VECTOR"},
        inputs={"Name": "accel_smooth"},
    )
    attr_flap = b.add(
        "GeometryNodeInputNamedAttribute",
        -680,
        -220,
        frame=f_in,
        label="Read flap_phase",
        props={"data_type": "FLOAT"},
        inputs={"Name": "flap_phase"},
    )

    dt_safe = b.math("MINIMUM", -430, 320, frame=f_kin, label="Cap dt <= 0.05", a=(gi, "Delta Time"), b=0.05)

    # Clamp steering acceleration
    a_clamped = b.group(
        clamp_group,
        -430,
        80,
        frame=f_kin,
        label="Clamp Steering Force",
        inputs={
            "Vector": (gi, "Steering Force"),
            "Min Length": 0.0,
            "Max Length": (gi, "Max Force"),
            "Fallback": (0.0, 0.0, 0.0),
        },
    )

    # Apply viscous drag: v * max(0, 1 - drag * dt)
    drag_dt = b.math("MULTIPLY", -430, -140, frame=f_kin, label="Drag * dt", a=(gi, "Drag"), b=(dt_safe, "Value"))
    drag_factor = b.math(
        "MAXIMUM",
        -220,
        -140,
        frame=f_kin,
        label="max(0, 1 - Drag*dt)",
        a=0.0,
        b=b.math("SUBTRACT", -320, -280, frame=f_kin, label="1 - Drag*dt", a=1.0, b=(drag_dt, "Value")),
    )
    v_drag = b.vmath("SCALE", -20, 200, frame=f_kin, label="Damped Velocity", a=(attr_vel, "Attribute"), scale=(drag_factor, "Value"))
    dv = b.vmath("SCALE", -20, 20, frame=f_kin, label="Accel * dt", a=(a_clamped, "Vector"), scale=(dt_safe, "Value"))
    v_raw = b.vmath("ADD", 190, 140, frame=f_kin, label="v_raw = v_drag + a*dt", a=(v_drag, "Vector"), b=(dv, "Vector"))

    # Effective min speed scales down cleanly during Arrive formation
    one_minus_arr = b.math("MAXIMUM", -220, -380, frame=f_kin, label="1 - ArriveBlend", a=0.0, b=b.math("SUBTRACT", -430, -380, frame=f_kin, label="1 - Arrive", a=1.0, b=(gi, "Arrive Blend")))
    eff_min = b.math("MULTIPLY", 0, -380, frame=f_kin, label="Effective Min Speed", a=(gi, "Min Speed"), b=(one_minus_arr, "Value"))

    v_next = b.group(
        clamp_group,
        420,
        80,
        frame=f_kin,
        label="Clamp Speed [EffMin, Max]",
        inputs={
            "Vector": (v_raw, "Vector"),
            "Min Length": (eff_min, "Value"),
            "Max Length": (gi, "Max Speed"),
            "Fallback": (0.0, 1.0, 0.0),
        },
    )

    dp = b.vmath("SCALE", 660, 260, frame=f_kin, label="v_next * dt", a=(v_next, "Vector"), scale=(dt_safe, "Value"))
    p_next = b.vmath("ADD", 860, 260, frame=f_kin, label="p_next = p + v*dt", a=(pos, "Position"), b=(dp, "Vector"))

    # Smooth acceleration EMA for jitter-free banking
    accel_ema = b.mix(
        "VECTOR",
        420,
        -160,
        frame=f_kin,
        label="EMA(accel_smooth, 0.25)",
        factor=0.25,
        a=(attr_acc, "Attribute"),
        b=(a_clamped, "Vector"),
    )

    # Speed & wing flap phase update
    speed = b.vmath("LENGTH", 660, -20, frame=f_kin, label="Speed", a=(v_next, "Vector"))
    max_sp_safe = b.math("MAXIMUM", 660, -180, frame=f_kin, label="Safe MaxSpeed", a=(gi, "Max Speed"), b=0.1)
    speed_norm = b.add(
        "ShaderNodeClamp",
        860,
        -80,
        frame=f_kin,
        label="Speed Norm [0,1]",
        inputs={"Value": b.math("DIVIDE", 760, -100, frame=f_kin, label="Speed / MaxSpeed", a=(speed, "Value"), b=(max_sp_safe, "Value"))},
    )
    flap_mult = b.math("ADD", 660, -340, frame=f_kin, label="0.45 + 0.75*SpeedNorm", a=0.45, b=b.math("MULTIPLY", 520, -340, frame=f_kin, label="0.75*SpeedNorm", a=0.75, b=(speed_norm, "Result")))
    flap_rate_eff = b.math("MULTIPLY", 860, -340, frame=f_kin, label="FlapRate * Mult", a=(gi, "Flap Rate"), b=(flap_mult, "Value"))
    flap_next = b.math("ADD", 1040, -280, frame=f_kin, label="flap_phase + dphi", a=(attr_flap, "Attribute"), b=b.math("MULTIPLY", 960, -220, frame=f_kin, label="dphi", a=(dt_safe, "Value"), b=(flap_rate_eff, "Value")))

    # Store attributes & set position
    set_p = b.add("GeometryNodeSetPosition", 1060, 260, frame=f_store, label="Set Position", inputs={"Geometry": (gi, "Geometry"), "Position": (p_next, "Vector")})
    st_v = b.add("GeometryNodeStoreNamedAttribute", 1060, 80, frame=f_store, label="Store velocity", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (set_p, "Geometry"), "Name": "velocity", "Value": (v_next, "Vector")})
    st_a = b.add("GeometryNodeStoreNamedAttribute", 1060, -100, frame=f_store, label="Store accel_smooth", props={"data_type": "FLOAT_VECTOR", "domain": "POINT"}, inputs={"Geometry": (st_v, "Geometry"), "Name": "accel_smooth", "Value": (accel_ema, "Result")})
    st_sn = b.add("GeometryNodeStoreNamedAttribute", 1200, 120, frame=f_store, label="Store boid_speed_norm", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (st_a, "Geometry"), "Name": "boid_speed_norm", "Value": (speed_norm, "Result")})
    st_fp = b.add("GeometryNodeStoreNamedAttribute", 1200, -80, frame=f_store, label="Store flap_phase", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (st_sn, "Geometry"), "Name": "flap_phase", "Value": (flap_next, "Value")})

    b.link(st_fp, "Geometry", go, "Geometry")
    b.link(v_next, "Vector", go, "Velocity")
    b.link(speed, "Value", go, "Speed")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Semi-implicit Euler velocity/position integrator with drag, speed clamp, EMA accel, and wing flap phase.", ["boids", "core", "physics"])
    return tree


def build_orient_and_bank(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Orient_And_Bank")
    b = NodeBuilder(tree)

    b.add_input("Velocity", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Accel", "NodeSocketVector", (0.0, 0.0, 0.0))
    b.add_input("Bank Strength", "NodeSocketFloat", 0.22, min_value=0.0, max_value=2.0)
    b.add_output("Rotation", "NodeSocketRotation")

    f_in = b.add_frame("Inputs", "inputs")
    f_bank = b.add_frame("Forward +Y & Coordinated Bank +Z", "visuals")

    gi = b.add("NodeGroupInput", -600, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 760, 0, frame=f_bank)

    v_len = b.vmath("LENGTH", -360, 220, frame=f_bank, label="Speed", a=(gi, "Velocity"))
    v_tiny = b.cmp("FLOAT", "LESS_THAN", -140, 260, frame=f_bank, label="Speed < 1e-4", a=(v_len, "Value"), b=1e-4)
    v_norm = b.vmath("NORMALIZE", -140, 100, frame=f_bank, label="Normalize Vel", a=(gi, "Velocity"))
    v_hat = b.switch("VECTOR", 60, 180, frame=f_bank, label="Safe Forward (+Y)", cond=(v_tiny, "Result"), false_val=(v_norm, "Vector"), true_val=(0.0, 1.0, 0.0))

    # Lateral acceleration: a_perp = a - (a . v_hat) * v_hat
    a_dot = b.vmath("DOT_PRODUCT", -140, -100, frame=f_bank, label="a . v_hat", a=(gi, "Accel"), b=(v_hat, "Output"))
    a_proj = b.vmath("SCALE", 60, -100, frame=f_bank, label="Parallel Accel", a=(v_hat, "Output"), scale=(a_dot, "Value"))
    a_lat = b.vmath("SUBTRACT", 250, -100, frame=f_bank, label="Lateral Accel", a=(gi, "Accel"), b=(a_proj, "Vector"))

    # Up target: normalize((0, 0, 1) + BankStrength * a_lat)
    bank_vec = b.vmath("SCALE", 250, -280, frame=f_bank, label="Bank * a_lat", a=(a_lat, "Vector"), scale=(gi, "Bank Strength"))
    up_raw = b.vmath("ADD", 440, -180, frame=f_bank, label="(0,0,1) + BankVec", a=(0.0, 0.0, 1.0), b=(bank_vec, "Vector"))
    up_hat = b.vmath("NORMALIZE", 440, -20, frame=f_bank, label="Target Up (+Z)", a=(up_raw, "Vector"))

    rot1 = b.add(
        "FunctionNodeAlignRotationToVector",
        280,
        160,
        frame=f_bank,
        label="Align +Y to Velocity",
        props={"axis": "Y", "pivot_axis": "AUTO"},
        inputs={"Factor": 1.0, "Vector": (v_hat, "Output")},
    )
    rot2 = b.add(
        "FunctionNodeAlignRotationToVector",
        560,
        120,
        frame=f_bank,
        label="Bank +Z Around +Y",
        props={"axis": "Z", "pivot_axis": "Y"},
        inputs={"Rotation": (rot1, "Rotation"), "Factor": 1.0, "Vector": (up_hat, "Vector")},
    )
    b.link(rot2, "Rotation", go, "Rotation")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Align instance +Y forward to velocity and bank +Z into turns using lateral acceleration.", ["boids", "visuals", "rotation"])
    return tree


def build_core_groups(mark_assets: bool = False) -> dict:
    clamp = build_clamp_vector_length(mark_assets=mark_assets)
    init_pts = build_init_particles(mark_assets=mark_assets)
    bounds = build_force_bounds(mark_assets=mark_assets)
    integrate = build_integrate_motion(clamp, mark_assets=mark_assets)
    orient = build_orient_and_bank(mark_assets=mark_assets)
    return {
        clamp.name: clamp,
        init_pts.name: init_pts,
        bounds.name: bounds,
        integrate.name: integrate,
        orient.name: orient,
    }
