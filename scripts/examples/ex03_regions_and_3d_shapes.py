"""Example 03: Region Containment (Torus Volume) & 3D Shape Formation (Trefoil Knot)."""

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
    BLEND_DIR,
    create_host_object,
    create_torus_mesh_object,
    create_trefoil_knot_object,
    reset_scene,
    save_blend,
    setup_camera,
    setup_studio_lighting,
)


def build_ex03_tree(
    groups: dict,
    region_obj: bpy.types.Object,
    target_obj: bpy.types.Object,
    dart_mesh: bpy.types.Mesh,
    flap_col: bpy.types.Collection,
    mat_bird,
    mat_dbg,
) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_03_Regions_And_3D_Shapes", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Kinematics")
    p_flock = b.add_panel("Flocking Forces")
    p_reg = b.add_panel("Region Containment & 3D Shape")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 2000, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 8.5, min_value=0.5, max_value=60.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 4.0, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 9.5, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 42.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.25, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 14.0, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 42, panel=p_spawn)

    b.add_input("Cell Radius", "NodeSocketFloat", 2.8, min_value=0.2, max_value=30.0, panel=p_flock)
    b.add_input("Separation Radius", "NodeSocketFloat", 0.78, min_value=0.05, max_value=15.0, panel=p_flock)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 1.6, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Alignment Weight", "NodeSocketFloat", 3.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Separation Weight", "NodeSocketFloat", 7.2, min_value=0.0, max_value=100.0, panel=p_flock)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.4, min_value=0.0, max_value=50.0, panel=p_flock)

    b.add_input("Region Object", "NodeSocketObject", region_obj, panel=p_reg)
    b.add_input("Region Weight", "NodeSocketFloat", 0.0, min_value=0.0, max_value=2.0, panel=p_reg)
    b.add_input("Region Swirl", "NodeSocketFloat", 6.5, min_value=-30.0, max_value=30.0, panel=p_reg)
    b.add_input("Target Object", "NodeSocketObject", target_obj, panel=p_reg)
    b.add_input("Target Weight", "NodeSocketFloat", 0.0, min_value=0.0, max_value=1.0, panel=p_reg)
    b.add_input("Arrive Gain", "NodeSocketFloat", 22.0, min_value=0.0, max_value=200.0, panel=p_reg)
    b.add_input("Slow Radius", "NodeSocketFloat", 1.8, min_value=0.05, max_value=20.0, panel=p_reg)
    b.add_input("Stagger", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0, panel=p_reg)

    b.add_input("Use Flap Library", "NodeSocketBool", True, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.24, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.24, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Boids & Precompute Target Cloud", "inputs")
    f_flock = b.add_frame("2. Spatial Hash Flocking", "flock")
    f_tgt = b.add_frame("3. Region Containment & 3D Shape Arrive", "targets")
    f_mix = b.add_frame("4. Steering Force Mixer", "mixer")
    f_phys = b.add_frame("5. Integration", "physics")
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
        inputs={
            "Count": (gi, "Count"),
            "Spawn Radius": (gi, "Spawn Radius"),
            "Initial Speed": (gi, "Max Speed"),
            "Seed": (gi, "Seed"),
        },
    )

    reg_info = b.add("GeometryNodeObjectInfo", -1320, -120, frame=f_tgt, props={"transform_space": "RELATIVE"}, inputs={"Object": (gi, "Region Object")})
    tgt_info = b.add("GeometryNodeObjectInfo", -1320, -340, frame=f_tgt, props={"transform_space": "RELATIVE"}, inputs={"Object": (gi, "Target Object")})

    tgt_cloud = b.group(
        groups["BOID_Target_Mesh"],
        -1040,
        -340,
        frame=f_tgt,
        label="Sample & Sort Target Mesh",
        inputs={
            "Target Mesh": (tgt_info, "Geometry"),
            "Target Scale": 1.0,
            "Point Density": 85.0,
            "Sort Scale": 4.0,
            "Seed": (gi, "Seed"),
        },
    )

    sim_in = b.add("GeometryNodeSimulationInput", -820, 120, frame=f_phys, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 1220, 120, frame=f_phys, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    sim_out.state_items.new("BOOLEAN", "was_target_active")
    b.link(init_pts, "Points", sim_in, "Geometry")
    b.connect_or_set(False, sim_in, "was_target_active")

    # One-shot spatial pairing when Target Weight turns active
    tgt_active = b.cmp("FLOAT", "GREATER_THAN", -620, 420, frame=f_tgt, label="TargetActive?", a=(gi, "Target Weight"), b=0.01)
    assign_res = b.group(
        groups["BOID_Assign_Spatial_Targets"],
        -420,
        360,
        frame=f_tgt,
        label="One-Shot Spatial Pairing",
        inputs={
            "Boids": (sim_in, "Geometry"),
            "Target Active": (tgt_active, "Result"),
            "Was Active": (sim_in, "was_target_active"),
            "Sort Scale": 4.0,
        },
    )

    pos_n = b.add("GeometryNodeInputPosition", -420, 100, frame=f_flock, label="Position")
    vel_n = b.add("GeometryNodeInputNamedAttribute", -420, -40, frame=f_flock, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})
    seed_n = b.add("GeometryNodeInputNamedAttribute", -420, -180, frame=f_flock, label="Read seed_phase", props={"data_type": "FLOAT"}, inputs={"Name": "seed_phase"})
    tidx_n = b.add("GeometryNodeInputNamedAttribute", -420, -320, frame=f_flock, label="Read target_idx", props={"data_type": "INT"}, inputs={"Name": "target_idx"})

    # Flocking forces
    hash_id = b.group(
        groups["BOID_SpatialHash_ID"],
        -160,
        360,
        frame=f_flock,
        label="Spatial Hash ID",
        inputs={"Position": (pos_n, "Position"), "Cell Size": (gi, "Cell Radius"), "Use Jitter": True, "Time Seconds": (time_n, "Seconds"), "Seed": (gi, "Seed")},
    )
    flock_h = b.group(
        groups["BOID_Force_Flock_Hash"],
        120,
        360,
        frame=f_flock,
        label="Cohesion + Alignment",
        inputs={"Position": (pos_n, "Position"), "Velocity": (vel_n, "Attribute"), "Cell ID": (hash_id, "Cell ID"), "Cohesion Weight": (gi, "Cohesion Weight"), "Alignment Weight": (gi, "Alignment Weight"), "Max Speed": (gi, "Max Speed")},
    )
    sep_h = b.group(
        groups["BOID_Force_Separation"],
        120,
        100,
        frame=f_flock,
        label="KD-Tree Separation",
        inputs={"Geometry": (assign_res, "Boids"), "Position": (pos_n, "Position"), "Separation Radius": (gi, "Separation Radius"), "Separation Weight": (gi, "Separation Weight"), "Multi Pass": True, "Time Seconds": (time_n, "Seconds")},
    )
    wander = b.group(
        groups["BOID_Force_Wander"],
        120,
        -140,
        frame=f_flock,
        label="Wander Turbulence",
        inputs={"Position": (pos_n, "Position"), "Time Seconds": (time_n, "Seconds"), "Noise Scale": 0.20, "Noise Speed": 0.55, "Wander Weight": (gi, "Wander Weight")},
    )
    bounds = b.group(
        groups["BOID_Force_Bounds"],
        120,
        -320,
        frame=f_flock,
        label="Soft Sphere Bounds",
        inputs={"Position": (pos_n, "Position"), "Bounds Center": (0.0, 0.0, 0.0), "Bounds Radius": (gi, "Bounds Radius"), "Soft Margin": 4.0, "Bounds Weight": 10.0},
    )

    # Region Containment & Target Arrive
    reg_frc = b.group(
        groups["BOID_Force_Region_Contain"],
        -160,
        -520,
        frame=f_tgt,
        label="Region Containment",
        inputs={
            "Position": (pos_n, "Position"),
            "Region Mesh": (reg_info, "Geometry"),
            "Margin": 0.70,
            "Contain Strength": 36.0,
            "Swirl Strength": (gi, "Region Swirl"),
            "Region Weight": (gi, "Region Weight"),
        },
    )
    arr_frc = b.group(
        groups["BOID_Force_Target_Arrive"],
        120,
        -560,
        frame=f_tgt,
        label="3D Shape Arrive",
        inputs={
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Target Points": (tgt_cloud, "Target Points"),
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

    # Mixer: fade cohesion/align/wander down by (1 - 0.9*w_boid) and sep down to 0.35 on formation
    flock_fade = b.math("SUBTRACT", 420, 220, frame=f_mix, label="1 - 0.9*w_boid", a=1.0, b=b.math("MULTIPLY", 320, 220, frame=f_mix, a=0.9, b=(arr_frc, "Boid Target Weight")))
    sep_fade = b.math("SUBTRACT", 420, 40, frame=f_mix, label="1 - 0.72*w_boid", a=1.0, b=b.math("MULTIPLY", 320, 40, frame=f_mix, a=0.72, b=(arr_frc, "Boid Target Weight")))

    ca = b.vmath("ADD", 420, 380, frame=f_mix, label="Coh + Align", a=(flock_h, "Cohesion Force"), b=(flock_h, "Alignment Force"))
    caw = b.vmath("ADD", 560, 340, frame=f_mix, label="+ Wander", a=(ca, "Vector"), b=(wander, "Wander Force"))
    caw_scaled = b.vmath("SCALE", 680, 280, frame=f_mix, label="Scale Flocking", a=(caw, "Vector"), scale=(flock_fade, "Value"))
    sep_scaled = b.vmath("SCALE", 680, 80, frame=f_mix, label="Scale Separation", a=(sep_h, "Separation Force"), scale=(sep_fade, "Value"))

    sum1 = b.vmath("ADD", 800, 180, frame=f_mix, label="Flock + Sep", a=(caw_scaled, "Vector"), b=(sep_scaled, "Vector"))
    sum2 = b.vmath("ADD", 800, -40, frame=f_mix, label="Bounds + Region", a=(bounds, "Bounds Force"), b=(reg_frc, "Region Force"))
    sum3 = b.vmath("ADD", 900, 60, frame=f_mix, label="+ Arrive Force", a=(sum2, "Vector"), b=(arr_frc, "Arrive Force"))
    total_f = b.vmath("ADD", 960, 180, frame=f_mix, label="Total Steering Force", a=(sum1, "Vector"), b=(sum3, "Vector"))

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

    state_vis = b.math("MAXIMUM", 1060, -240, frame=f_vis, label="Shader State Weight", a=(arr_frc, "Boid Target Weight"), b=b.math("MULTIPLY", 960, -240, frame=f_vis, a=(gi, "Region Weight"), b=0.75))
    st_sw_in = b.add("GeometryNodeStoreNamedAttribute", 1140, -100, frame=f_phys, label="Store state_weight", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (integ, "Geometry"), "Name": "boid_state_weight", "Value": (state_vis, "Value")})

    b.link(st_sw_in, "Geometry", sim_out, "Geometry")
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
            "Debug Stride": 8,
        },
    )

    out_sw = b.switch("GEOMETRY", 1840, 120, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_03(save: bool = True):
    reset_scene(frame_start=1, frame_end=180, fps=24)
    setup_studio_lighting()
    setup_camera(location=(0.0, -29.5, 5.0), target=(0.0, 0.0, 0.0), lens=42.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    region_obj = create_torus_mesh_object()
    target_obj = create_trefoil_knot_object()

    tree = build_ex03_tree(groups, region_obj, target_obj, dart_mesh, flap_col, mat_bird, mat_dbg)
    host = create_host_object("Ex03_Regions_And_Shapes")
    mod = host.modifiers.new("Boids_03_Regions_Shapes", "NODES")
    mod.node_group = tree

    # Animate Region Weight & Target Weight across 180 frames
    dp_reg = get_modifier_input_path(mod, "Region Weight")
    dp_tgt = get_modifier_input_path(mod, "Target Weight")

    for f, rw, tw in [
        (1, 0.0, 0.0),
        (42, 0.0, 0.0),
        (56, 1.0, 0.0),
        (102, 1.0, 0.0),
        (114, 0.0, 1.0),
        (158, 0.0, 1.0),
        (168, 0.0, 0.0),
        (180, 0.0, 0.0),
    ]:
        set_modifier_input(mod, "Region Weight", rw)
        host.keyframe_insert(data_path=dp_reg, frame=f)
        set_modifier_input(mod, "Target Weight", tw)
        host.keyframe_insert(data_path=dp_tgt, frame=f)

    set_modifier_input(mod, "Region Weight", 0.0)
    set_modifier_input(mod, "Target Weight", 0.0)

    out_path = BLEND_DIR / "03_regions_and_3d_shapes.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_03(save=True)
