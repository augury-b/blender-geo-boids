"""Example 04: Arbitrary SVG Curve Formations — Outline Resampling vs Filled Silhouette."""

import bpy
from ..lib.node_layout import NodeBuilder, get_modifier_input_path, set_modifier_input, validate_tree
from ..lib.groups import build_all_groups
from ..lib.groups.gn_visuals import (
    create_boid_material,
    create_dart_mesh,
    create_debug_arrow_material,
    ensure_bird_flap_collection,
)
from ..lib.scene_setup import (
    ASSETS_DIR,
    BLEND_DIR,
    create_host_object,
    import_svg_collection,
    reset_scene,
    save_blend,
    setup_camera,
    setup_studio_lighting,
)


def build_ex04_tree(
    groups: dict,
    svg_col: bpy.types.Collection,
    dart_mesh: bpy.types.Mesh,
    flap_col: bpy.types.Collection,
    mat_bird,
    mat_dbg,
) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_04_SVG_Logo_Formations", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Kinematics")
    p_flock = b.add_panel("Flocking Forces")
    p_svg = b.add_panel("SVG Vector Target")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 2400, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 8.5, min_value=0.5, max_value=60.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 4.0, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 10.5, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 36.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.25, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 14.0, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 42, panel=p_spawn)

    b.add_input("Cell Radius", "NodeSocketFloat", 2.6, min_value=0.2, max_value=30.0, panel=p_flock)
    b.add_input("Separation Radius", "NodeSocketFloat", 0.65, min_value=0.05, max_value=15.0, panel=p_flock)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 3.0, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Alignment Weight", "NodeSocketFloat", 2.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Separation Weight", "NodeSocketFloat", 8.0, min_value=0.0, max_value=100.0, panel=p_flock)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.2, min_value=0.0, max_value=50.0, panel=p_flock)

    b.add_input("SVG Collection", "NodeSocketCollection", svg_col, panel=p_svg)
    b.add_input("Target Size", "NodeSocketFloat", 12.0, min_value=1.0, max_value=60.0, panel=p_svg)
    b.add_input("Fill Mode", "NodeSocketBool", True, panel=p_svg, description="True = Filled Silhouette, False = Stroke Outline")
    b.add_input("Outline Count", "NodeSocketInt", 2600, min_value=50, max_value=50000, panel=p_svg)
    b.add_input("Fill Density", "NodeSocketFloat", 160.0, min_value=5.0, max_value=2000.0, panel=p_svg)
    b.add_input("Z Thickness", "NodeSocketFloat", 0.25, min_value=0.0, max_value=5.0, panel=p_svg)
    b.add_input("Target Weight", "NodeSocketFloat", 0.0, min_value=0.0, max_value=1.0, panel=p_svg)
    b.add_input("Arrive Gain", "NodeSocketFloat", 24.0, min_value=0.0, max_value=200.0, panel=p_svg)
    b.add_input("Slow Radius", "NodeSocketFloat", 1.8, min_value=0.05, max_value=20.0, panel=p_svg)
    b.add_input("Stagger", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0, panel=p_svg)

    b.add_input("Use Flap Library", "NodeSocketBool", True, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.22, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.22, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Boids & Normalize SVG Target", "inputs")
    f_flock = b.add_frame("2. Spatial Hash Flocking", "flock")
    f_svg = b.add_frame("3. SVG Outline/Fill Sampling & Arrive", "targets")
    f_mix = b.add_frame("4. Steering Mixer", "mixer")
    f_phys = b.add_frame("5. Physics Integration", "physics")
    f_vis = b.add_frame("6. Instancing & Shader State", "visuals")

    gi = b.add("NodeGroupInput", -1650, 0, frame=f_init)
    go = b.add("NodeGroupOutput", 2050, 0, frame=f_vis)
    time_n = b.add("GeometryNodeInputSceneTime", -1650, -420, frame=f_init, label="Scene Time")

    init_pts = b.group(
        groups["BOID_Init_Particles"],
        -1320,
        220,
        frame=f_init,
        label="Spawn Boids",
        inputs={"Count": (gi, "Count"), "Spawn Radius": (gi, "Spawn Radius"), "Initial Speed": (gi, "Max Speed"), "Seed": (gi, "Seed")},
    )

    col_info = b.add("GeometryNodeCollectionInfo", -1380, -240, frame=f_svg, label="SVG Collection", inputs={"Collection": (gi, "SVG Collection"), "Separate Children": True, "Reset Children": False})
    realize_svg = b.add("GeometryNodeRealizeInstances", -1180, -240, frame=f_svg, label="Realize SVG Curves", inputs={"Geometry": (col_info, "Instances")})
    svg_cloud = b.group(
        groups["BOID_Target_SVG_Curve"],
        -980,
        -240,
        frame=f_svg,
        label="Sample SVG Outline / Fill",
        inputs={
            "SVG Geometry": (realize_svg, "Geometry"),
            "Target Size": (gi, "Target Size"),
            "Fill Mode": (gi, "Fill Mode"),
            "Outline Count": (gi, "Outline Count"),
            "Fill Density": (gi, "Fill Density"),
            "Z Thickness": (gi, "Z Thickness"),
            "Sort Scale": 4.0,
            "Seed": (gi, "Seed"),
        },
    )

    sim_in = b.add("GeometryNodeSimulationInput", -760, 120, frame=f_phys, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 1220, 120, frame=f_phys, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    sim_out.state_items.new("BOOLEAN", "was_target_active")
    b.link(init_pts, "Points", sim_in, "Geometry")
    b.connect_or_set(False, sim_in, "was_target_active")

    tgt_active = b.cmp("FLOAT", "GREATER_THAN", -580, 420, frame=f_svg, label="TargetActive?", a=(gi, "Target Weight"), b=0.01)
    assign_res = b.group(
        groups["BOID_Assign_Spatial_Targets"],
        -380,
        360,
        frame=f_svg,
        label="One-Shot Spatial Pairing",
        inputs={"Boids": (sim_in, "Geometry"), "Target Active": (tgt_active, "Result"), "Was Active": (sim_in, "was_target_active"), "Sort Scale": 4.0},
    )

    pos_n = b.add("GeometryNodeInputPosition", -380, 100, frame=f_flock, label="Position")
    vel_n = b.add("GeometryNodeInputNamedAttribute", -380, -40, frame=f_flock, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})
    seed_n = b.add("GeometryNodeInputNamedAttribute", -380, -180, frame=f_flock, label="Read seed_phase", props={"data_type": "FLOAT"}, inputs={"Name": "seed_phase"})
    tidx_n = b.add("GeometryNodeInputNamedAttribute", -380, -320, frame=f_flock, label="Read target_idx", props={"data_type": "INT"}, inputs={"Name": "target_idx"})

    hash_id = b.group(groups["BOID_SpatialHash_ID"], -140, 360, frame=f_flock, label="Spatial Hash ID", inputs={"Position": (pos_n, "Position"), "Cell Size": (gi, "Cell Radius"), "Use Jitter": True, "Time Seconds": (time_n, "Seconds"), "Seed": (gi, "Seed")})
    flock_h = b.group(groups["BOID_Force_Flock_Hash"], 140, 360, frame=f_flock, label="Cohesion + Alignment", inputs={"Position": (pos_n, "Position"), "Velocity": (vel_n, "Attribute"), "Cell ID": (hash_id, "Cell ID"), "Cohesion Weight": (gi, "Cohesion Weight"), "Alignment Weight": (gi, "Alignment Weight"), "Max Speed": (gi, "Max Speed")})
    sep_h = b.group(groups["BOID_Force_Separation"], 140, 100, frame=f_flock, label="KD-Tree Separation", inputs={"Geometry": (assign_res, "Boids"), "Position": (pos_n, "Position"), "Separation Radius": (gi, "Separation Radius"), "Separation Weight": (gi, "Separation Weight"), "Multi Pass": True, "Time Seconds": (time_n, "Seconds")})
    wander = b.group(groups["BOID_Force_Wander"], 140, -140, frame=f_flock, label="Wander Turbulence", inputs={"Position": (pos_n, "Position"), "Time Seconds": (time_n, "Seconds"), "Noise Scale": 0.20, "Noise Speed": 0.55, "Wander Weight": (gi, "Wander Weight")})
    bounds = b.group(groups["BOID_Force_Bounds"], 140, -320, frame=f_flock, label="Soft Sphere Bounds", inputs={"Position": (pos_n, "Position"), "Bounds Center": (0.0, 0.0, 0.0), "Bounds Radius": (gi, "Bounds Radius"), "Soft Margin": 4.0, "Bounds Weight": 10.0})

    arr_frc = b.group(
        groups["BOID_Force_Target_Arrive"],
        140,
        -520,
        frame=f_svg,
        label="SVG Target Arrive",
        inputs={
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Target Points": (svg_cloud, "Target Points"),
            "Target Index": (tidx_n, "Attribute"),
            "Boid Count": (gi, "Count"),
            "Seed Phase": (seed_n, "Attribute"),
            "Target Weight": (gi, "Target Weight"),
            "Stagger": (gi, "Stagger"),
            "Slow Radius": (gi, "Slow Radius"),
            "Max Speed": (gi, "Max Speed"),
            "Arrive Gain": (gi, "Arrive Gain"),
        },
    )

    flock_fade = b.math("SUBTRACT", 420, 220, frame=f_mix, label="1 - 0.92*w", a=1.0, b=b.math("MULTIPLY", 320, 220, frame=f_mix, a=0.92, b=(arr_frc, "Boid Target Weight")))
    sep_fade = b.math("SUBTRACT", 420, 40, frame=f_mix, label="1 - 0.80*w", a=1.0, b=b.math("MULTIPLY", 320, 40, frame=f_mix, a=0.80, b=(arr_frc, "Boid Target Weight")))

    ca = b.vmath("ADD", 420, 380, frame=f_mix, label="Coh + Align", a=(flock_h, "Cohesion Force"), b=(flock_h, "Alignment Force"))
    caw = b.vmath("ADD", 560, 340, frame=f_mix, label="+ Wander", a=(ca, "Vector"), b=(wander, "Wander Force"))
    caw_sc = b.vmath("SCALE", 680, 280, frame=f_mix, label="Fade Flocking", a=(caw, "Vector"), scale=(flock_fade, "Value"))
    sep_sc = b.vmath("SCALE", 680, 80, frame=f_mix, label="Fade Separation", a=(sep_h, "Separation Force"), scale=(sep_fade, "Value"))

    sum1 = b.vmath("ADD", 800, 180, frame=f_mix, label="Flock + Sep", a=(caw_sc, "Vector"), b=(sep_sc, "Vector"))
    sum2 = b.vmath("ADD", 800, -40, frame=f_mix, label="Bounds + Arrive", a=(bounds, "Bounds Force"), b=(arr_frc, "Arrive Force"))
    total_f = b.vmath("ADD", 940, 100, frame=f_mix, label="Total Steering Force", a=(sum1, "Vector"), b=(sum2, "Vector"))

    integ = b.group(
        groups["BOID_Integrate_Motion"],
        1060,
        120,
        frame=f_phys,
        label="Integrate Motion",
        inputs={
            "Geometry": (assign_res, "Boids"),
            "Delta Time": (sim_in, "Delta Time"),
            "Steering Force": (total_f, "Vector"),
            "Max Force": (gi, "Max Force"),
            "Min Speed": (gi, "Min Speed"),
            "Max Speed": (gi, "Max Speed"),
            "Drag": (gi, "Drag"),
            "Arrive Blend": (arr_frc, "Boid Target Weight"),
            "Flap Rate": 12.0,
        },
    )
    st_sw = b.add("GeometryNodeStoreNamedAttribute", 1140, -100, frame=f_phys, label="Store state_weight", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (integ, "Geometry"), "Name": "boid_state_weight", "Value": (arr_frc, "Boid Target Weight")})
    b.link(st_sw, "Geometry", sim_out, "Geometry")
    b.link(assign_res, "Was Active", sim_out, "was_target_active")

    dart_obj = bpy.data.objects.new("BOID_Dart_Template", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    dart_obj.hide_viewport = True
    dart_obj.hide_render = True
    dart_info = b.add("GeometryNodeObjectInfo", 1360, -220, frame=f_vis, label="Dart Template", inputs={"Object": dart_obj})
    attr_sw = b.add("GeometryNodeInputNamedAttribute", 1360, -40, frame=f_vis, label="Read boid_state_weight", props={"data_type": "FLOAT"}, inputs={"Name": "boid_state_weight"})

    inst = b.group(
        groups["BOID_Instance_Birds"],
        1600,
        120,
        frame=f_vis,
        label="Instance Birds",
        inputs={
            "Points": (sim_out, "Geometry"),
            "Dart Mesh": (dart_info, "Geometry"),
            "Flap Collection": flap_col,
            "Use Flap Library": (gi, "Use Flap Library"),
            "Bird Scale": (gi, "Bird Scale"),
            "Bank Strength": (gi, "Bank Strength"),
            "State Weight": (attr_sw, "Attribute"),
            "Material": mat_bird,
            "Show Debug Arrows": (gi, "Show Debug Arrows"),
            "Debug Material": mat_dbg,
            "Debug Stride": 10,
        },
    )
    out_sw = b.switch("GEOMETRY", 1840, 120, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_04(save: bool = True):
    reset_scene(frame_start=1, frame_end=160, fps=24)
    setup_studio_lighting()
    setup_camera(location=(0.0, -24.5, 1.4), target=(0.0, 0.0, 0.0), lens=44.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    svg_col = import_svg_collection(ASSETS_DIR / "sample_logo.svg", "SVG_Emblem_Source")
    tree = build_ex04_tree(groups, svg_col, dart_mesh, flap_col, mat_bird, mat_dbg)

    host = create_host_object("Ex04_SVG_Formations")
    mod = host.modifiers.new("Boids_04_SVG", "NODES")
    mod.node_group = tree

    dp_tgt = get_modifier_input_path(mod, "Target Weight")
    for f, tw in [(1, 0.0), (36, 0.0), (52, 1.0), (125, 1.0), (138, 0.0), (160, 0.0)]:
        set_modifier_input(mod, "Target Weight", tw)
        host.keyframe_insert(data_path=dp_tgt, frame=f)
    set_modifier_input(mod, "Target Weight", 0.0)

    out_path = BLEND_DIR / "04_svg_logo_formations.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_04(save=True)
