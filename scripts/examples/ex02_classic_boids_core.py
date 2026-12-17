"""Example 02: Classic Reynolds Boids Core — O(N) Staggered Spatial Hash vs O(N^2) Repeat Zone."""

import bpy
from ..lib.node_layout import NodeBuilder, validate_tree
from ..lib.groups import build_all_groups
from ..lib.groups.gn_visuals import (
    create_boid_material,
    create_dart_mesh,
    create_debug_arrow_material,
    ensure_bird_flap_collection,
)
from ..lib.scene_setup import (
    BLEND_DIR,
    create_host_object,
    reset_scene,
    save_blend,
    setup_camera,
    setup_studio_lighting,
)


def build_ex02_tree(groups: dict, dart_mesh: bpy.types.Mesh, flap_col: bpy.types.Collection, mat_bird, mat_dbg) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_02_Classic_Boids_Core", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Kinematics")
    p_flock = b.add_panel("Reynolds Flocking Rules")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 1500, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 8.5, min_value=0.5, max_value=60.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 4.0, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 9.5, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 26.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.20, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 13.5, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 42, panel=p_spawn)

    b.add_input("Use Exact O(N^2)", "NodeSocketBool", False, panel=p_flock, description="Compare O(N) Staggered Spatial Hash against O(N^2) Repeat Zone")
    b.add_input("Cell / Neighbor Radius", "NodeSocketFloat", 3.0, min_value=0.2, max_value=30.0, panel=p_flock)
    b.add_input("Separation Radius", "NodeSocketFloat", 1.55, min_value=0.1, max_value=15.0, panel=p_flock)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 2.1, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Alignment Weight", "NodeSocketFloat", 3.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Separation Weight", "NodeSocketFloat", 12.5, min_value=0.0, max_value=100.0, panel=p_flock)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.4, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Use Grid Jitter", "NodeSocketBool", True, panel=p_flock)

    b.add_input("Use Flap Library", "NodeSocketBool", True, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.26, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.24, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Particles", "inputs")
    f_hash = b.add_frame("2A. Fast O(N) Staggered Spatial Hash + KD-Tree Separation", "flock")
    f_exact = b.add_frame("2B. Reference O(N^2) Repeat Zone", "flock")
    f_mix = b.add_frame("3. Steering Mixer", "mixer")
    f_phys = b.add_frame("4. Physics Integration", "physics")
    f_vis = b.add_frame("5. Flapping Birds & Banking", "visuals")

    gi = b.add("NodeGroupInput", -1500, 0, frame=f_init)
    go = b.add("NodeGroupOutput", 1850, 0, frame=f_vis)
    time_n = b.add("GeometryNodeInputSceneTime", -1500, -400, frame=f_init, label="Scene Time")

    init_pts = b.group(
        groups["BOID_Init_Particles"],
        -1180,
        100,
        frame=f_init,
        label="Spawn Boids",
        inputs={
            "Count": (gi, "Count"),
            "Spawn Radius": (gi, "Spawn Radius"),
            "Initial Speed": (gi, "Max Speed"),
            "Seed": (gi, "Seed"),
        },
    )

    sim_in = b.add("GeometryNodeSimulationInput", -860, 100, frame=f_phys, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 1080, 100, frame=f_phys, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    b.link(init_pts, "Points", sim_in, "Geometry")

    pos_n = b.add("GeometryNodeInputPosition", -640, 340, frame=f_init, label="Position")
    vel_n = b.add("GeometryNodeInputNamedAttribute", -640, 180, frame=f_init, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})

    # 2A: Spatial Hash + Accumulate Field + Index of Nearest
    hash_id = b.group(
        groups["BOID_SpatialHash_ID"],
        -380,
        420,
        frame=f_hash,
        label="Staggered Spatial Hash ID",
        inputs={
            "Position": (pos_n, "Position"),
            "Cell Size": (gi, "Cell / Neighbor Radius"),
            "Use Jitter": (gi, "Use Grid Jitter"),
            "Time Seconds": (time_n, "Seconds"),
            "Seed": (gi, "Seed"),
        },
    )
    flock_h = b.group(
        groups["BOID_Force_Flock_Hash"],
        -100,
        420,
        frame=f_hash,
        label="O(N) Cohesion + Alignment",
        inputs={
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Cell ID": (hash_id, "Cell ID"),
            "Cohesion Weight": (gi, "Cohesion Weight"),
            "Alignment Weight": (gi, "Alignment Weight"),
            "Max Speed": (gi, "Max Speed"),
        },
    )
    sep_h = b.group(
        groups["BOID_Force_Separation"],
        -100,
        160,
        frame=f_hash,
        label="O(N log N) KD-Tree Separation",
        inputs={
            "Geometry": (sim_in, "Geometry"),
            "Position": (pos_n, "Position"),
            "Separation Radius": (gi, "Separation Radius"),
            "Separation Weight": (gi, "Separation Weight"),
            "Multi Pass": True,
            "Time Seconds": (time_n, "Seconds"),
        },
    )
    sum_hash_ca = b.vmath("ADD", 180, 360, frame=f_hash, label="Coh + Align (Hash)", a=(flock_h, "Cohesion Force"), b=(flock_h, "Alignment Force"))
    sum_hash = b.vmath("ADD", 180, 180, frame=f_hash, label="+ Sep (Hash)", a=(sum_hash_ca, "Vector"), b=(sep_h, "Separation Force"))

    # 2B: Reference Exact O(N^2) Repeat Zone
    flock_ex = b.group(
        groups["BOID_Force_Flock_Exact"],
        -100,
        -140,
        frame=f_exact,
        label="O(N^2) Exact Repeat Zone",
        inputs={
            "Geometry": (sim_in, "Geometry"),
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Neighbor Radius": (gi, "Cell / Neighbor Radius"),
            "Separation Radius": (gi, "Separation Radius"),
            "Cohesion Weight": (gi, "Cohesion Weight"),
            "Alignment Weight": (gi, "Alignment Weight"),
            "Separation Weight": (gi, "Separation Weight"),
            "Max Speed": (gi, "Max Speed"),
            "Max Checks": 400,
        },
    )
    sum_ex_ca = b.vmath("ADD", 180, -100, frame=f_exact, label="Coh + Align (Exact)", a=(flock_ex, "Cohesion Force"), b=(flock_ex, "Alignment Force"))
    sum_ex = b.vmath("ADD", 180, -240, frame=f_exact, label="+ Sep (Exact)", a=(sum_ex_ca, "Vector"), b=(flock_ex, "Separation Force"))

    flock_force = b.switch("VECTOR", 420, 180, frame=f_mix, label="Hash vs Exact O(N^2)", cond=(gi, "Use Exact O(N^2)"), false_val=(sum_hash, "Vector"), true_val=(sum_ex, "Vector"))

    # Wander + Bounds
    wander = b.group(
        groups["BOID_Force_Wander"],
        180,
        -420,
        frame=f_mix,
        label="Wander Turbulence",
        inputs={
            "Position": (pos_n, "Position"),
            "Time Seconds": (time_n, "Seconds"),
            "Noise Scale": 0.20,
            "Noise Speed": 0.55,
            "Wander Weight": (gi, "Wander Weight"),
        },
    )
    bounds = b.group(
        groups["BOID_Force_Bounds"],
        180,
        -600,
        frame=f_mix,
        label="Soft Sphere Bounds",
        inputs={
            "Position": (pos_n, "Position"),
            "Bounds Center": (0.0, 0.0, 0.0),
            "Bounds Radius": (gi, "Bounds Radius"),
            "Soft Margin": 4.0,
            "Bounds Weight": 10.0,
        },
    )
    wb = b.vmath("ADD", 420, -460, frame=f_mix, label="Wander + Bounds", a=(wander, "Wander Force"), b=(bounds, "Bounds Force"))
    total_f = b.vmath("ADD", 620, 100, frame=f_mix, label="Total Steering Force", a=(flock_force, "Output"), b=(wb, "Vector"))

    integ = b.group(
        groups["BOID_Integrate_Motion"],
        840,
        100,
        frame=f_phys,
        label="Integrate Motion",
        inputs={
            "Geometry": (sim_in, "Geometry"),
            "Delta Time": (sim_in, "Delta Time"),
            "Steering Force": (total_f, "Vector"),
            "Max Force": (gi, "Max Force"),
            "Min Speed": (gi, "Min Speed"),
            "Max Speed": (gi, "Max Speed"),
            "Drag": (gi, "Drag"),
            "Arrive Blend": 0.0,
            "Flap Rate": 12.0,
        },
    )
    b.link(integ, "Geometry", sim_out, "Geometry")

    dart_obj = bpy.data.objects.new("BOID_Dart_Template", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    dart_obj.hide_viewport = True
    dart_obj.hide_render = True
    dart_info = b.add("GeometryNodeObjectInfo", 1080, -200, frame=f_vis, label="Dart Template", inputs={"Object": dart_obj})

    inst = b.group(
        groups["BOID_Instance_Birds"],
        1360,
        100,
        frame=f_vis,
        label="Instance Flapping Birds",
        inputs={
            "Points": (sim_out, "Geometry"),
            "Dart Mesh": (dart_info, "Geometry"),
            "Flap Collection": flap_col,
            "Use Flap Library": (gi, "Use Flap Library"),
            "Bird Scale": (gi, "Bird Scale"),
            "Bank Strength": (gi, "Bank Strength"),
            "State Weight": 0.0,
            "Material": mat_bird,
            "Show Debug Arrows": (gi, "Show Debug Arrows"),
            "Debug Material": mat_dbg,
            "Debug Stride": 8,
        },
    )

    out_sw = b.switch("GEOMETRY", 1620, 100, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_02(save: bool = True):
    reset_scene(frame_start=1, frame_end=120, fps=24)
    setup_studio_lighting()
    setup_camera(location=(0.0, -31.0, 6.0), target=(0.0, 0.0, 0.0), lens=42.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    tree = build_ex02_tree(groups, dart_mesh, flap_col, mat_bird, mat_dbg)
    host = create_host_object("Ex02_Classic_Boids_Core")
    mod = host.modifiers.new("Boids_02_Core", "NODES")
    mod.node_group = tree

    out_path = BLEND_DIR / "02_classic_boids_core.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_02(save=True)
