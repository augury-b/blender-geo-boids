"""Example 01: Minimal Particle Integrator, Bounds & Aerodynamic Banking."""

import bpy
from ..lib.node_layout import NodeBuilder, set_modifier_input, validate_tree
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


def build_ex01_tree(groups: dict, dart_mesh: bpy.types.Mesh, flap_col: bpy.types.Collection, mat_bird, mat_dbg) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_01_Point_Integrator", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Kinematics")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 600, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 7.0, min_value=0.5, max_value=50.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 4.0, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 9.0, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 20.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.18, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 12.0, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Wander Weight", "NodeSocketFloat", 5.5, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 42, panel=p_spawn)

    b.add_input("Use Flap Library", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.32, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.28, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Particles & State", "inputs")
    f_sim_f = b.add_frame("2. Steering Forces (Wander + Bounds)", "flock")
    f_sim_p = b.add_frame("3. Semi-Implicit Euler Integration", "physics")
    f_vis = b.add_frame("4. Velocity Alignment, Banking & Instancing", "visuals")

    gi = b.add("NodeGroupInput", -1150, 0, frame=f_init)
    go = b.add("NodeGroupOutput", 1400, 0, frame=f_vis)
    time_n = b.add("GeometryNodeInputSceneTime", -1150, -340, frame=f_init, label="Scene Time")

    init_pts = b.group(
        groups["BOID_Init_Particles"],
        -820,
        100,
        frame=f_init,
        label="Spawn Points + Velocity",
        inputs={
            "Count": (gi, "Count"),
            "Spawn Radius": (gi, "Spawn Radius"),
            "Initial Speed": (gi, "Max Speed"),
            "Seed": (gi, "Seed"),
        },
    )

    sim_in = b.add("GeometryNodeSimulationInput", -480, 100, frame=f_sim_p, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 620, 100, frame=f_sim_p, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    b.link(init_pts, "Points", sim_in, "Geometry")

    pos_n = b.add("GeometryNodeInputPosition", -260, 260, frame=f_sim_f, label="Position")
    wander = b.group(
        groups["BOID_Force_Wander"],
        -20,
        240,
        frame=f_sim_f,
        label="4D Curl Wander",
        inputs={
            "Position": (pos_n, "Position"),
            "Time Seconds": (time_n, "Seconds"),
            "Noise Scale": 0.18,
            "Noise Speed": 0.55,
            "Wander Weight": (gi, "Wander Weight"),
        },
    )
    bounds = b.group(
        groups["BOID_Force_Bounds"],
        -20,
        -20,
        frame=f_sim_f,
        label="Soft Sphere Bounds",
        inputs={
            "Position": (pos_n, "Position"),
            "Bounds Center": (0.0, 0.0, 0.0),
            "Bounds Radius": (gi, "Bounds Radius"),
            "Soft Margin": 4.0,
            "Bounds Weight": 10.0,
        },
    )
    total_f = b.vmath("ADD", 220, 100, frame=f_sim_f, label="Sum Forces", a=(wander, "Wander Force"), b=(bounds, "Bounds Force"))

    integ = b.group(
        groups["BOID_Integrate_Motion"],
        400,
        100,
        frame=f_sim_p,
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
            "Flap Rate": 11.0,
        },
    )
    b.link(integ, "Geometry", sim_out, "Geometry")

    # Convert Dart mesh datablock to geometry inside modifier via Object Info?
    # Simpler: create a Mesh Cone / Dart or reference a hidden Dart template object!
    dart_obj = bpy.data.objects.new("BOID_Dart_Template", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    dart_obj.hide_viewport = True
    dart_obj.hide_render = True
    dart_info = b.add("GeometryNodeObjectInfo", 620, -200, frame=f_vis, label="Dart Template", inputs={"Object": dart_obj})

    inst = b.group(
        groups["BOID_Instance_Birds"],
        920,
        100,
        frame=f_vis,
        label="Orient, Bank & Instance",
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
            "Debug Stride": 6,
        },
    )

    out_sw = b.switch("GEOMETRY", 1180, 100, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_01(save: bool = True):
    reset_scene(frame_start=1, frame_end=120, fps=24)
    setup_studio_lighting()
    setup_camera(location=(0.0, -25.0, 5.5), target=(0.0, 0.0, 0.0), lens=40.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    tree = build_ex01_tree(groups, dart_mesh, flap_col, mat_bird, mat_dbg)
    host = create_host_object("Ex01_Point_Integrator")
    mod = host.modifiers.new("Boids_01_Integrator", "NODES")
    mod.node_group = tree

    out_path = BLEND_DIR / "01_point_integrator.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_01(save=True)
