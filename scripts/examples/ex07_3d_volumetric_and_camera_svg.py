"""Example 07: True 3D Solid Volumetric Sampling (Hopf Link) & Camera-Perspective 3D SVG Projection."""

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
    add_camera,
    create_hopf_link_object,
    create_host_object,
    import_svg_collection,
    reset_scene,
    save_blend,
    setup_camera,
    setup_studio_lighting,
)


def build_ex07_tree(
    groups: dict,
    mesh_obj: bpy.types.Object,
    svg_col: bpy.types.Collection,
    hero_cam: bpy.types.Object,
    dart_mesh: bpy.types.Mesh,
    flap_col: bpy.types.Collection,
    mat_bird,
    mat_dbg,
) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_07_3D_Volumetric_And_Camera_SVG", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Bundled Kinematics")
    p_flock = b.add_panel("Flocking Forces")
    p_mode = b.add_panel("3D Modes & Camera Projection")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 2600, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 10.0, min_value=0.5, max_value=60.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 4.0, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 14.0, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 52.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.25, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 22.0, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 77, panel=p_spawn)

    b.add_input("Cell Radius", "NodeSocketFloat", 2.8, min_value=0.2, max_value=30.0, panel=p_flock)
    b.add_input("Separation Radius", "NodeSocketFloat", 0.76, min_value=0.05, max_value=15.0, panel=p_flock)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 1.6, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Alignment Weight", "NodeSocketFloat", 3.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Separation Weight", "NodeSocketFloat", 7.2, min_value=0.0, max_value=100.0, panel=p_flock)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.4, min_value=0.0, max_value=50.0, panel=p_flock)

    b.add_input("Active Mode", "NodeSocketInt", 0, min_value=0, max_value=2, panel=p_mode, description="0=Free 3D Flight, 1=3D Solid Volumetric Mesh, 2=3D Camera-Perspective SVG")
    b.add_input("State Blend", "NodeSocketFloat", 0.0, min_value=0.0, max_value=1.0, panel=p_mode)
    b.add_input("Target Mesh Object", "NodeSocketObject", mesh_obj, panel=p_mode)
    b.add_input("SVG Collection", "NodeSocketCollection", svg_col, panel=p_mode)
    b.add_input("Hero Camera", "NodeSocketObject", hero_cam, panel=p_mode)
    b.add_input("SVG Fill Mode", "NodeSocketBool", True, panel=p_mode)
    b.add_input("Focus Distance", "NodeSocketFloat", 24.63, min_value=1.0, max_value=200.0, panel=p_mode)
    b.add_input("Frame Fill", "NodeSocketFloat", 0.78, min_value=0.05, max_value=2.0, panel=p_mode)
    b.add_input("Depth Spread", "NodeSocketFloat", 0.40, min_value=0.0, max_value=0.75, panel=p_mode)
    b.add_input("Depth Noise Mix", "NodeSocketFloat", 0.55, min_value=0.0, max_value=1.0, panel=p_mode)
    b.add_input("Raw Jitter", "NodeSocketFloat", 0.05, min_value=0.0, max_value=1.0, panel=p_mode)
    b.add_input("Arrive Gain", "NodeSocketFloat", 26.0, min_value=0.0, max_value=200.0, panel=p_mode)
    b.add_input("Slow Radius", "NodeSocketFloat", 1.9, min_value=0.05, max_value=20.0, panel=p_mode)
    b.add_input("Stagger", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0, panel=p_mode)

    b.add_input("Use Flap Library", "NodeSocketBool", True, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.23, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.25, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Boids & Pack Blender 5.2 SimParams Bundle", "inputs")
    f_tgts = b.add_frame("2. Precompute 3D Volumetric Mesh & Camera-Perspective SVG Clouds", "targets")
    f_flock = b.add_frame("3. Spatial Hash Flocking", "flock")
    f_mix = b.add_frame("4. 3D Mode Switch & Arrive Steering Mixer", "mixer")
    f_phys = b.add_frame("5. Unpack Bundle & Integrate Motion", "physics")
    f_vis = b.add_frame("6. 12-Pose Flapping Bird Instancer", "visuals")

    gi = b.add("NodeGroupInput", -1850, 0, frame=f_init)
    go = b.add("NodeGroupOutput", 2250, 0, frame=f_vis)
    time_n = b.add("GeometryNodeInputSceneTime", -1850, -480, frame=f_init, label="Scene Time")

    comb_b = b.add("NodeCombineBundle", -1500, -180, frame=f_init, label="Pack SimParams Bundle")
    for btype, bname, src_name in [
        ("FLOAT", "Min Speed", "Min Speed"),
        ("FLOAT", "Max Speed", "Max Speed"),
        ("FLOAT", "Max Force", "Max Force"),
        ("FLOAT", "Drag", "Drag"),
        ("FLOAT", "Cohesion", "Cohesion Weight"),
        ("FLOAT", "Alignment", "Alignment Weight"),
        ("FLOAT", "Separation", "Separation Weight"),
        ("FLOAT", "Wander", "Wander Weight"),
    ]:
        comb_b.bundle_items.new(btype, bname)
        b.link(gi, src_name, comb_b, bname)

    init_pts = b.group(
        groups["BOID_Init_Particles"],
        -1500,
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

    # Precompute 3D Volumetric Mesh Target Cloud & Camera-Perspective 3D SVG Target Cloud
    mesh_info = b.add("GeometryNodeObjectInfo", -1500, -640, frame=f_tgts, props={"transform_space": "RELATIVE"}, inputs={"Object": (gi, "Target Mesh Object")})
    vol_cloud = b.group(
        groups["BOID_Target_Mesh_Volume"],
        -1140,
        -640,
        frame=f_tgts,
        label="3D Solid Volume Target",
        inputs={
            "Target Mesh": (mesh_info, "Geometry"),
            "Target Scale": 1.0,
            "Voxel Amount": 56.0,
            "Volume Density": 14.0,
            "Interior Band Width": 0.2,
            "Sort Scale": 4.0,
            "Seed": (gi, "Seed"),
        },
    )

    svg_col_n = b.add("GeometryNodeCollectionInfo", -1500, -900, frame=f_tgts, props={"transform_space": "ORIGINAL"}, inputs={"Collection": (gi, "SVG Collection"), "Separate Children": True, "Reset Children": False})
    svg_real = b.add("GeometryNodeRealizeInstances", -1320, -900, frame=f_tgts, label="Realize SVG Curves", inputs={"Geometry": (svg_col_n, "Instances")})
    svg3d_cloud = b.group(
        groups["BOID_Target_SVG_Camera_3D"],
        -1080,
        -900,
        frame=f_tgts,
        label="Camera-Perspective 3D SVG",
        inputs={
            "SVG Geometry": (svg_real, "Geometry"),
            "Camera": (gi, "Hero Camera"),
            "Fill Mode": (gi, "SVG Fill Mode"),
            "Outline Count": 2600,
            "Fill Density": 260.0,
            "Focus Distance": (gi, "Focus Distance"),
            "Frame Fill": (gi, "Frame Fill"),
            "Depth Spread": (gi, "Depth Spread"),
            "Depth Noise Mix": (gi, "Depth Noise Mix"),
            "Raw Jitter": (gi, "Raw Jitter"),
            "Sort Scale": 4.0,
            "Seed": (gi, "Seed"),
        },
    )

    is_svg_mode = b.cmp("INT", "EQUAL", -840, -680, frame=f_tgts, label="Mode == 2 (3D Cam SVG)", a=(gi, "Active Mode"), b=2)
    active_target_cloud = b.switch(
        "GEOMETRY",
        -660,
        -760,
        frame=f_tgts,
        label="Select Active 3D Target Cloud",
        cond=(is_svg_mode, "Result"),
        false_val=(vol_cloud, "Target Points"),
        true_val=(svg3d_cloud, "Target Points"),
    )

    sim_in = b.add("GeometryNodeSimulationInput", -860, 140, frame=f_phys, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 1360, 140, frame=f_phys, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    sim_out.state_items.new("INT", "prev_mode")
    b.link(init_pts, "Points", sim_in, "Geometry")
    b.connect_or_set(0, sim_in, "prev_mode")

    sep_b = b.add("NodeSeparateBundle", -580, -180, frame=f_phys, label="Unpack SimParams Bundle")
    for btype, bname in [
        ("FLOAT", "Min Speed"),
        ("FLOAT", "Max Speed"),
        ("FLOAT", "Max Force"),
        ("FLOAT", "Drag"),
        ("FLOAT", "Cohesion"),
        ("FLOAT", "Alignment"),
        ("FLOAT", "Separation"),
        ("FLOAT", "Wander"),
    ]:
        sep_b.bundle_items.new(btype, bname)
    b.link(comb_b, "Bundle", sep_b, "Bundle")

    # One-shot spatial pairing when entering shape modes (>= 1) or switching 1 -> 2
    is_shape_mode = b.cmp("INT", "GREATER_EQUAL", -580, 480, frame=f_mix, label="Mode >= 1 (3D Target)", a=(gi, "Active Mode"), b=1)
    mode_changed = b.cmp("INT", "NOT_EQUAL", -580, 340, frame=f_mix, label="Mode != PrevMode", a=(gi, "Active Mode"), b=(sim_in, "prev_mode"))
    was_same_shape = b.bmath("NOT", -400, 400, frame=f_mix, label="Keep Existing Indices?", a=(mode_changed, "Result"))
    assign_res = b.group(
        groups["BOID_Assign_Spatial_Targets"],
        -240,
        420,
        frame=f_mix,
        label="Spatial Pair on Act Switch",
        inputs={"Boids": (sim_in, "Geometry"), "Target Active": (is_shape_mode, "Result"), "Was Active": (was_same_shape, "Boolean"), "Sort Scale": 4.0},
    )

    pos_n = b.add("GeometryNodeInputPosition", -360, 120, frame=f_flock, label="Position")
    vel_n = b.add("GeometryNodeInputNamedAttribute", -360, -20, frame=f_flock, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})
    seed_n = b.add("GeometryNodeInputNamedAttribute", -360, -140, frame=f_flock, label="Read seed_phase", props={"data_type": "FLOAT"}, inputs={"Name": "seed_phase"})
    tidx_n = b.add("GeometryNodeInputNamedAttribute", -360, -280, frame=f_flock, label="Read target_idx", props={"data_type": "INT"}, inputs={"Name": "target_idx"})

    hash_id = b.group(groups["BOID_SpatialHash_ID"], -100, 360, frame=f_flock, label="Spatial Hash ID", inputs={"Position": (pos_n, "Position"), "Cell Size": (gi, "Cell Radius"), "Use Jitter": True, "Time Seconds": (time_n, "Seconds"), "Seed": (gi, "Seed")})
    flock_h = b.group(groups["BOID_Force_Flock_Hash"], 180, 360, frame=f_flock, label="O(N) Cohesion + Align", inputs={"Position": (pos_n, "Position"), "Velocity": (vel_n, "Attribute"), "Cell ID": (hash_id, "Cell ID"), "Cohesion Weight": (sep_b, "Cohesion"), "Alignment Weight": (sep_b, "Alignment"), "Max Speed": (sep_b, "Max Speed")})
    sep_h = b.group(groups["BOID_Force_Separation"], 180, 100, frame=f_flock, label="KD-Tree Separation", inputs={"Geometry": (assign_res, "Boids"), "Position": (pos_n, "Position"), "Separation Radius": (gi, "Separation Radius"), "Separation Weight": (sep_b, "Separation"), "Multi Pass": True, "Time Seconds": (time_n, "Seconds")})
    wander = b.group(groups["BOID_Force_Wander"], 180, -140, frame=f_flock, label="Wander Turbulence", inputs={"Position": (pos_n, "Position"), "Time Seconds": (time_n, "Seconds"), "Noise Scale": 0.20, "Noise Speed": 0.55, "Wander Weight": (sep_b, "Wander")})
    bounds = b.group(groups["BOID_Force_Bounds"], 180, -320, frame=f_flock, label="Soft Sphere Bounds", inputs={"Position": (pos_n, "Position"), "Bounds Center": (0.0, 0.0, 0.0), "Bounds Radius": (gi, "Bounds Radius"), "Soft Margin": 5.0, "Bounds Weight": 10.0})

    # Shape Arrive (shared between 3D Volume & 3D Camera-Perspective SVG)
    arrive_w = b.switch("FLOAT", 40, -640, frame=f_mix, label="Arrive Weight", cond=(is_shape_mode, "Result"), false_val=0.0, true_val=(gi, "State Blend"))
    arr_frc = b.group(
        groups["BOID_Force_Target_Arrive"],
        240,
        -640,
        frame=f_mix,
        label="3D Target Arrive",
        inputs={
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Target Points": (active_target_cloud, "Output"),
            "Target Index": (tidx_n, "Attribute"),
            "Boid Count": (gi, "Count"),
            "Seed Phase": (seed_n, "Attribute"),
            "Target Weight": (arrive_w, "Output"),
            "Stagger": (gi, "Stagger"),
            "Slow Radius": (gi, "Slow Radius"),
            "Max Speed": (sep_b, "Max Speed"),
            "Arrive Gain": (gi, "Arrive Gain"),
        },
    )

    flock_fade = b.math("SUBTRACT", 500, 220, frame=f_mix, label="1 - 0.92*w", a=1.0, b=b.math("MULTIPLY", 400, 220, frame=f_mix, a=0.92, b=(arr_frc, "Boid Target Weight")))
    sep_fade = b.math("SUBTRACT", 500, 40, frame=f_mix, label="1 - 0.80*w", a=1.0, b=b.math("MULTIPLY", 400, 40, frame=f_mix, a=0.80, b=(arr_frc, "Boid Target Weight")))

    ca = b.vmath("ADD", 500, 380, frame=f_mix, label="Coh + Align", a=(flock_h, "Cohesion Force"), b=(flock_h, "Alignment Force"))
    caw = b.vmath("ADD", 640, 340, frame=f_mix, label="+ Wander", a=(ca, "Vector"), b=(wander, "Wander Force"))
    caw_sc = b.vmath("SCALE", 760, 280, frame=f_mix, label="Fade Flocking", a=(caw, "Vector"), scale=(flock_fade, "Value"))
    sep_sc = b.vmath("SCALE", 760, 80, frame=f_mix, label="Fade Separation", a=(sep_h, "Separation Force"), scale=(sep_fade, "Value"))

    sum1 = b.vmath("ADD", 880, 180, frame=f_mix, label="Flock + Sep", a=(caw_sc, "Vector"), b=(sep_sc, "Vector"))
    sum2 = b.vmath("ADD", 880, -40, frame=f_mix, label="Bounds + Arrive", a=(bounds, "Bounds Force"), b=(arr_frc, "Arrive Force"))
    total_f = b.vmath("ADD", 1040, 80, frame=f_mix, label="Total Steering Force", a=(sum1, "Vector"), b=(sum2, "Vector"))

    integ = b.group(
        groups["BOID_Integrate_Motion"],
        1160,
        140,
        frame=f_phys,
        label="Integrate Motion",
        inputs={
            "Geometry": (assign_res, "Boids"),
            "Delta Time": (sim_in, "Delta Time"),
            "Steering Force": (total_f, "Vector"),
            "Max Force": (sep_b, "Max Force"),
            "Min Speed": (sep_b, "Min Speed"),
            "Max Speed": (sep_b, "Max Speed"),
            "Drag": (sep_b, "Drag"),
            "Arrive Blend": (arr_frc, "Boid Target Weight"),
            "Flap Rate": 13.0,
        },
    )

    luma_vis = b.mix("FLOAT", 1040, -420, frame=f_vis, label="Blend Target Luma", factor=(arr_frc, "Boid Target Weight"), a=1.0, b=(arr_frc, "Target Luma"))
    st_lu = b.add("GeometryNodeStoreNamedAttribute", 1220, -80, frame=f_phys, label="Store boid_luma", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (integ, "Geometry"), "Name": "boid_luma", "Value": (luma_vis, "Result")})
    st_sw = b.add("GeometryNodeStoreNamedAttribute", 1290, -200, frame=f_phys, label="Store state_weight", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (st_lu, "Geometry"), "Name": "boid_state_weight", "Value": (arr_frc, "Boid Target Weight")})

    b.link(st_sw, "Geometry", sim_out, "Geometry")
    b.link(gi, "Active Mode", sim_out, "prev_mode")

    dart_obj = bpy.data.objects.new("BOID_Dart_Template", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    dart_obj.hide_viewport = True
    dart_obj.hide_render = True
    dart_info = b.add("GeometryNodeObjectInfo", 1480, -220, frame=f_vis, label="Dart Template", inputs={"Object": dart_obj})
    attr_sw = b.add("GeometryNodeInputNamedAttribute", 1480, -40, frame=f_vis, label="Read boid_state_weight", props={"data_type": "FLOAT"}, inputs={"Name": "boid_state_weight"})

    inst = b.group(
        groups["BOID_Instance_Birds"],
        1720,
        140,
        frame=f_vis,
        label="Instance 12-Pose Birds",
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
    out_sw = b.switch("GEOMETRY", 1980, 140, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_07(save: bool = True):
    reset_scene(frame_start=1, frame_end=190, fps=24)
    setup_studio_lighting()
    hero_cam = setup_camera(location=(0.0, -24.5, 2.5), target=(0.0, 0.0, 0.0), lens=42.0)
    add_camera("Side_3Q_Camera", location=(26.0, -15.0, 8.5), target=(0.0, -1.5, 0.0), lens=32.0)
    add_camera("Top_Camera", location=(0.0, -3.5, 42.0), target=(0.0, -2.5, 0.0), lens=30.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    mesh_obj = create_hopf_link_object()
    svg_col = import_svg_collection(ASSETS_DIR / "sample_logo.svg", "SVG_Emblem_Source")

    tree = build_ex07_tree(groups, mesh_obj, svg_col, hero_cam, dart_mesh, flap_col, mat_bird, mat_dbg)
    host = create_host_object("Ex07_3D_Volumetric_And_Camera_SVG")
    mod = host.modifiers.new("Boids_07_3D_Volumetric_CamSVG", "NODES")
    mod.node_group = tree

    # Animate Active Mode (CONSTANT) and State Blend across Free Flight -> Volumetric 3D -> Camera-Perspective 3D SVG
    dp_mode = get_modifier_input_path(mod, "Active Mode")
    dp_blend = get_modifier_input_path(mod, "State Blend")

    for f, mval in [(1, 0), (39, 1), (109, 2)]:
        set_modifier_input(mod, "Active Mode", mval)
        host.keyframe_insert(data_path=dp_mode, frame=f)

    if host.animation_data and host.animation_data.action:
        for layer in getattr(host.animation_data.action, "layers", []):
            for strip in getattr(layer, "strips", []):
                for cbag in getattr(strip, "channelbags", []):
                    for fc in cbag.fcurves:
                        if fc.data_path == dp_mode:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "CONSTANT"

    for f, bval in [
        (1, 0.0), (37, 0.0), (54, 1.0), (102, 1.0), (108, 0.30),
        (109, 0.30), (126, 1.0), (190, 1.0),
    ]:
        set_modifier_input(mod, "State Blend", bval)
        host.keyframe_insert(data_path=dp_blend, frame=f)

    set_modifier_input(mod, "Active Mode", 0)
    set_modifier_input(mod, "State Blend", 0.0)

    out_path = BLEND_DIR / "07_3d_volumetric_and_camera_svg.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_07(save=True)
