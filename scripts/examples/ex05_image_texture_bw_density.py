"""Example 05: B&W and Continuous Grayscale Image Texture Driven Boids (Rejection Sampling + Live Gradient Field)."""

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
    load_packed_image,
    reset_scene,
    save_blend,
    setup_camera,
    setup_studio_lighting,
)


def build_ex05_tree(
    groups: dict,
    default_image: bpy.types.Image,
    dart_mesh: bpy.types.Mesh,
    flap_col: bpy.types.Collection,
    mat_bird,
    mat_dbg,
) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new("GN_05_Image_Texture_BW", "GeometryNodeTree")
    b = NodeBuilder(tree)

    p_spawn = b.add_panel("Spawn & Kinematics")
    p_flock = b.add_panel("Flocking Forces")
    p_img = b.add_panel("Image Texture B&W / Grayscale Driver")
    p_vis = b.add_panel("Visuals & Debug")

    b.add_input("Geometry", "NodeSocketGeometry")
    b.add_input("Count", "NodeSocketInt", 3200, min_value=10, max_value=50000, panel=p_spawn)
    b.add_input("Spawn Radius", "NodeSocketFloat", 8.5, min_value=0.5, max_value=60.0, panel=p_spawn)
    b.add_input("Min Speed", "NodeSocketFloat", 3.8, min_value=0.0, max_value=50.0, panel=p_spawn)
    b.add_input("Max Speed", "NodeSocketFloat", 10.5, min_value=0.5, max_value=100.0, panel=p_spawn)
    b.add_input("Max Force", "NodeSocketFloat", 38.0, min_value=1.0, max_value=200.0, panel=p_spawn)
    b.add_input("Drag", "NodeSocketFloat", 0.25, min_value=0.0, max_value=5.0, panel=p_spawn)
    b.add_input("Bounds Radius", "NodeSocketFloat", 14.0, min_value=2.0, max_value=100.0, panel=p_spawn)
    b.add_input("Seed", "NodeSocketInt", 42, panel=p_spawn)

    b.add_input("Cell Radius", "NodeSocketFloat", 2.5, min_value=0.2, max_value=30.0, panel=p_flock)
    b.add_input("Separation Radius", "NodeSocketFloat", 0.50, min_value=0.05, max_value=15.0, panel=p_flock)
    b.add_input("Cohesion Weight", "NodeSocketFloat", 2.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Alignment Weight", "NodeSocketFloat", 2.8, min_value=0.0, max_value=50.0, panel=p_flock)
    b.add_input("Separation Weight", "NodeSocketFloat", 7.5, min_value=0.0, max_value=100.0, panel=p_flock)
    b.add_input("Wander Weight", "NodeSocketFloat", 2.0, min_value=0.0, max_value=50.0, panel=p_flock)

    b.add_input("Image", "NodeSocketImage", default_image, panel=p_img)
    b.add_input("Image Mode", "NodeSocketInt", 1, min_value=0, max_value=2, panel=p_img, description="0 = Hard B&W Mask, 1 = Grayscale Halftone Density, 2 = Live Image-Gradient Swarm")
    b.add_input("Canvas Width", "NodeSocketFloat", 11.5, min_value=1.0, max_value=60.0, panel=p_img)
    b.add_input("Aspect Ratio", "NodeSocketFloat", 1.0, min_value=0.1, max_value=10.0, panel=p_img)
    b.add_input("Candidate Count", "NodeSocketInt", 32000, min_value=500, max_value=300000, panel=p_img)
    b.add_input("Threshold", "NodeSocketFloat", 0.45, min_value=0.0, max_value=1.0, panel=p_img)
    b.add_input("Halftone Gamma", "NodeSocketFloat", 1.45, min_value=0.2, max_value=5.0, panel=p_img)
    b.add_input("Invert Mask", "NodeSocketBool", False, panel=p_img)
    b.add_input("Z Thickness", "NodeSocketFloat", 0.22, min_value=0.0, max_value=5.0, panel=p_img)
    b.add_input("Target Weight", "NodeSocketFloat", 0.0, min_value=0.0, max_value=1.0, panel=p_img)
    b.add_input("Arrive Gain", "NodeSocketFloat", 26.0, min_value=0.0, max_value=200.0, panel=p_img)
    b.add_input("Slow Radius", "NodeSocketFloat", 1.7, min_value=0.05, max_value=20.0, panel=p_img)
    b.add_input("Gradient Gain", "NodeSocketFloat", 46.0, min_value=0.0, max_value=200.0, panel=p_img)
    b.add_input("Stagger", "NodeSocketFloat", 0.35, min_value=0.0, max_value=1.0, panel=p_img)

    b.add_input("Use Flap Library", "NodeSocketBool", True, panel=p_vis)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.19, min_value=0.02, max_value=5.0, panel=p_vis)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.22, min_value=0.0, max_value=2.0, panel=p_vis)
    b.add_input("Show Debug Arrows", "NodeSocketBool", False, panel=p_vis)
    b.add_input("Output Instances", "NodeSocketBool", True, panel=p_vis)

    b.add_output("Geometry", "NodeSocketGeometry")

    f_init = b.add_frame("1. Initialize Boids & UV Rejection Target Pool", "inputs")
    f_flock = b.add_frame("2. Spatial Hash Flocking", "flock")
    f_img = b.add_frame("3. Rejection Target Arrive vs Live Image Gradient", "targets")
    f_mix = b.add_frame("4. Steering Mode Mixer", "mixer")
    f_phys = b.add_frame("5. Physics Integration", "physics")
    f_vis = b.add_frame("6. Instancing & Luma Shading", "visuals")

    gi = b.add("NodeGroupInput", -1700, 0, frame=f_init)
    go = b.add("NodeGroupOutput", 2150, 0, frame=f_vis)
    time_n = b.add("GeometryNodeInputSceneTime", -1700, -420, frame=f_init, label="Scene Time")

    init_pts = b.group(
        groups["BOID_Init_Particles"],
        -1360,
        220,
        frame=f_init,
        label="Spawn Boids",
        inputs={"Count": (gi, "Count"), "Spawn Radius": (gi, "Spawn Radius"), "Initial Speed": (gi, "Max Speed"), "Seed": (gi, "Seed")},
    )

    is_halftone = b.cmp("INT", "EQUAL", -1360, -140, frame=f_img, label="Mode == 1 (Halftone)", a=(gi, "Image Mode"), b=1)
    img_cloud = b.group(
        groups["BOID_Target_Image_BW"],
        -1120,
        -260,
        frame=f_img,
        label="Sample & Sort Image Mask",
        inputs={
            "Image": (gi, "Image"),
            "Width": (gi, "Canvas Width"),
            "Aspect Ratio": (gi, "Aspect Ratio"),
            "Candidate Count": (gi, "Candidate Count"),
            "Halftone Mode": (is_halftone, "Result"),
            "Threshold": (gi, "Threshold"),
            "Gamma": (gi, "Halftone Gamma"),
            "Invert": (gi, "Invert Mask"),
            "Z Thickness": (gi, "Z Thickness"),
            "Sort Scale": 4.0,
            "Seed": (gi, "Seed"),
        },
    )

    sim_in = b.add("GeometryNodeSimulationInput", -840, 120, frame=f_phys, label="Simulation Input")
    sim_out = b.add("GeometryNodeSimulationOutput", 1300, 120, frame=f_phys, label="Simulation Output")
    sim_in.pair_with_output(sim_out)
    sim_out.state_items.new("BOOLEAN", "was_arrive_active")
    b.link(init_pts, "Points", sim_in, "Geometry")
    b.connect_or_set(False, sim_in, "was_arrive_active")

    is_arrive_mode = b.cmp("INT", "LESS_THAN", -640, 480, frame=f_img, label="Mode < 2 (Arrive)", a=(gi, "Image Mode"), b=2)
    is_weight_on = b.cmp("FLOAT", "GREATER_THAN", -640, 340, frame=f_img, label="TargetWeight > 0.01", a=(gi, "Target Weight"), b=0.01)
    arrive_active = b.bmath("AND", -500, 420, frame=f_img, label="ArriveActive?", a=(is_arrive_mode, "Result"), b=(is_weight_on, "Result"))

    assign_res = b.group(
        groups["BOID_Assign_Spatial_Targets"],
        -320,
        380,
        frame=f_img,
        label="One-Shot Spatial Pairing",
        inputs={"Boids": (sim_in, "Geometry"), "Target Active": (arrive_active, "Boolean"), "Was Active": (sim_in, "was_arrive_active"), "Sort Scale": 4.0},
    )

    pos_n = b.add("GeometryNodeInputPosition", -340, 100, frame=f_flock, label="Position")
    vel_n = b.add("GeometryNodeInputNamedAttribute", -340, -40, frame=f_flock, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})
    seed_n = b.add("GeometryNodeInputNamedAttribute", -340, -180, frame=f_flock, label="Read seed_phase", props={"data_type": "FLOAT"}, inputs={"Name": "seed_phase"})
    tidx_n = b.add("GeometryNodeInputNamedAttribute", -340, -320, frame=f_flock, label="Read target_idx", props={"data_type": "INT"}, inputs={"Name": "target_idx"})

    hash_id = b.group(groups["BOID_SpatialHash_ID"], -100, 360, frame=f_flock, label="Spatial Hash ID", inputs={"Position": (pos_n, "Position"), "Cell Size": (gi, "Cell Radius"), "Use Jitter": True, "Time Seconds": (time_n, "Seconds"), "Seed": (gi, "Seed")})
    flock_h = b.group(groups["BOID_Force_Flock_Hash"], 180, 360, frame=f_flock, label="Cohesion + Alignment", inputs={"Position": (pos_n, "Position"), "Velocity": (vel_n, "Attribute"), "Cell ID": (hash_id, "Cell ID"), "Cohesion Weight": (gi, "Cohesion Weight"), "Alignment Weight": (gi, "Alignment Weight"), "Max Speed": (gi, "Max Speed")})
    sep_h = b.group(groups["BOID_Force_Separation"], 180, 100, frame=f_flock, label="KD-Tree Separation", inputs={"Geometry": (assign_res, "Boids"), "Position": (pos_n, "Position"), "Separation Radius": (gi, "Separation Radius"), "Separation Weight": (gi, "Separation Weight"), "Multi Pass": True, "Time Seconds": (time_n, "Seconds")})
    wander = b.group(groups["BOID_Force_Wander"], 180, -140, frame=f_flock, label="Wander Turbulence", inputs={"Position": (pos_n, "Position"), "Time Seconds": (time_n, "Seconds"), "Noise Scale": 0.20, "Noise Speed": 0.55, "Wander Weight": (gi, "Wander Weight")})
    bounds = b.group(groups["BOID_Force_Bounds"], 180, -320, frame=f_flock, label="Soft Sphere Bounds", inputs={"Position": (pos_n, "Position"), "Bounds Center": (0.0, 0.0, 0.0), "Bounds Radius": (gi, "Bounds Radius"), "Soft Margin": 4.0, "Bounds Weight": 10.0})

    # Branch A: Arrive steering (Modes 0 & 1)
    w_arrive_in = b.switch("FLOAT", -60, -520, frame=f_img, label="Gate Arrive Weight", cond=(is_arrive_mode, "Result"), false_val=0.0, true_val=(gi, "Target Weight"))
    arr_frc = b.group(
        groups["BOID_Force_Target_Arrive"],
        180,
        -520,
        frame=f_img,
        label="Image Point Arrive",
        inputs={
            "Position": (pos_n, "Position"),
            "Velocity": (vel_n, "Attribute"),
            "Target Points": (img_cloud, "Target Points"),
            "Target Index": (tidx_n, "Attribute"),
            "Boid Count": (gi, "Count"),
            "Seed Phase": (seed_n, "Attribute"),
            "Target Weight": (w_arrive_in, "Output"),
            "Stagger": (gi, "Stagger"),
            "Slow Radius": (gi, "Slow Radius"),
            "Max Speed": (gi, "Max Speed"),
            "Arrive Gain": (gi, "Arrive Gain"),
        },
    )

    # Branch B: Live Image Gradient Field (Mode 2)
    grad_frc = b.group(
        groups["BOID_Force_Image_Gradient"],
        180,
        -800,
        frame=f_img,
        label="Live Image Gradient Field",
        inputs={
            "Position": (pos_n, "Position"),
            "Image": (gi, "Image"),
            "Width": (gi, "Canvas Width"),
            "Aspect Ratio": (gi, "Aspect Ratio"),
            "Threshold": (gi, "Threshold"),
            "Gradient Gain": (gi, "Gradient Gain"),
            "Plane Y Stiffness": 7.5,
            "Invert": (gi, "Invert Mask"),
        },
    )
    is_grad_mode = b.bmath("NOT", 420, -680, frame=f_mix, label="Mode == 2 (Grad)", a=(is_arrive_mode, "Result"))
    grad_scaled = b.vmath("SCALE", 420, -800, frame=f_mix, label="Grad * TargetWeight", a=(grad_frc, "Gradient Force"), scale=(gi, "Target Weight"))
    grad_gated = b.switch("VECTOR", 560, -720, frame=f_mix, label="Apply Grad Field?", cond=(is_grad_mode, "Boolean"), false_val=(0.0, 0.0, 0.0), true_val=(grad_scaled, "Vector"))

    # Fade flocking in Arrive modes, keep flocking alive in Gradient mode (reduce cohesion slightly so they spread over bright shapes)
    coh_fade_arr = b.math("SUBTRACT", 440, 220, frame=f_mix, label="1 - 0.92*w", a=1.0, b=b.math("MULTIPLY", 340, 220, frame=f_mix, a=0.92, b=(arr_frc, "Boid Target Weight")))
    sep_fade_arr = b.math("SUBTRACT", 440, 40, frame=f_mix, label="1 - 0.80*w", a=1.0, b=b.math("MULTIPLY", 340, 40, frame=f_mix, a=0.80, b=(arr_frc, "Boid Target Weight")))

    # In Gradient mode (Mode 2): soften cohesion by 0.65 so birds spread across bright zones instead of collapsing to 1 spot
    coh_grad_scale = b.switch("FLOAT", 440, 380, frame=f_mix, label="Cohesion Scale", cond=(is_grad_mode, "Boolean"), false_val=1.0, true_val=b.math("SUBTRACT", 340, 380, frame=f_mix, a=1.0, b=b.math("MULTIPLY", 260, 380, frame=f_mix, a=0.65, b=(gi, "Target Weight"))))
    coh_adj = b.vmath("SCALE", 560, 380, frame=f_mix, label="Adjusted Cohesion", a=(flock_h, "Cohesion Force"), scale=(coh_grad_scale, "Output"))

    ca = b.vmath("ADD", 660, 320, frame=f_mix, label="Coh + Align", a=(coh_adj, "Vector"), b=(flock_h, "Alignment Force"))
    caw = b.vmath("ADD", 740, 280, frame=f_mix, label="+ Wander", a=(ca, "Vector"), b=(wander, "Wander Force"))
    caw_sc = b.vmath("SCALE", 840, 240, frame=f_mix, label="Fade Flocking", a=(caw, "Vector"), scale=(coh_fade_arr, "Value"))
    sep_sc = b.vmath("SCALE", 840, 60, frame=f_mix, label="Fade Separation", a=(sep_h, "Separation Force"), scale=(sep_fade_arr, "Value"))

    sum1 = b.vmath("ADD", 940, 160, frame=f_mix, label="Flock + Sep", a=(caw_sc, "Vector"), b=(sep_sc, "Vector"))
    sum2 = b.vmath("ADD", 940, -60, frame=f_mix, label="Bounds + Arrive", a=(bounds, "Bounds Force"), b=(arr_frc, "Arrive Force"))
    sum3 = b.vmath("ADD", 980, -240, frame=f_mix, label="+ Gradient Force", a=(sum2, "Vector"), b=(grad_gated, "Output"))
    total_f = b.vmath("ADD", 1040, 80, frame=f_mix, label="Total Steering Force", a=(sum1, "Vector"), b=(sum3, "Vector"))

    integ = b.group(
        groups["BOID_Integrate_Motion"],
        1120,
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
            "Flap Rate": 12.5,
        },
    )

    # Shader attributes: state_weight and sampled luma
    luma_eff = b.switch("FLOAT", 960, -480, frame=f_vis, label="Active Target Luma", cond=(is_grad_mode, "Boolean"), false_val=(arr_frc, "Target Luma"), true_val=(grad_frc, "Sampled Luma"))
    sw_eff = b.switch("FLOAT", 960, -340, frame=f_vis, label="Active State Weight", cond=(is_grad_mode, "Boolean"), false_val=(arr_frc, "Boid Target Weight"), true_val=b.math("MULTIPLY", 840, -340, frame=f_vis, a=(gi, "Target Weight"), b=0.85))
    luma_vis = b.mix("FLOAT", 1120, -440, frame=f_vis, label="Blend Luma [1 -> TargetLuma]", factor=(sw_eff, "Output"), a=1.0, b=(luma_eff, "Output"))

    st_lu = b.add("GeometryNodeStoreNamedAttribute", 1180, -80, frame=f_phys, label="Store boid_luma", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (integ, "Geometry"), "Name": "boid_luma", "Value": (luma_vis, "Result")})
    st_sw = b.add("GeometryNodeStoreNamedAttribute", 1240, -200, frame=f_phys, label="Store state_weight", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (st_lu, "Geometry"), "Name": "boid_state_weight", "Value": (sw_eff, "Output")})

    b.link(st_sw, "Geometry", sim_out, "Geometry")
    b.link(assign_res, "Was Active", sim_out, "was_arrive_active")

    dart_obj = bpy.data.objects.new("BOID_Dart_Template", dart_mesh)
    bpy.context.scene.collection.objects.link(dart_obj)
    dart_obj.hide_viewport = True
    dart_obj.hide_render = True
    dart_info = b.add("GeometryNodeObjectInfo", 1420, -220, frame=f_vis, label="Dart Template", inputs={"Object": dart_obj})
    attr_sw = b.add("GeometryNodeInputNamedAttribute", 1420, -40, frame=f_vis, label="Read boid_state_weight", props={"data_type": "FLOAT"}, inputs={"Name": "boid_state_weight"})

    inst = b.group(
        groups["BOID_Instance_Birds"],
        1660,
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
            "Debug Stride": 12,
        },
    )
    out_sw = b.switch("GEOMETRY", 1900, 120, frame=f_vis, label="Points vs Instances", cond=(gi, "Output Instances"), false_val=(sim_out, "Geometry"), true_val=(inst, "Instances"))
    b.link(out_sw, "Output", go, "Geometry")
    validate_tree(tree)
    return tree


def build_example_05(save: bool = True):
    reset_scene(frame_start=1, frame_end=160, fps=24)
    setup_studio_lighting()
    setup_camera(location=(0.0, -20.5, 1.4), target=(0.0, 0.0, 0.0), lens=44.0)

    groups = build_all_groups(mark_assets=False)
    mat_bird = create_boid_material()
    mat_dbg = create_debug_arrow_material()
    dart_mesh = create_dart_mesh(material=mat_bird)
    flap_col = ensure_bird_flap_collection(material=mat_bird)

    img_bw = load_packed_image(ASSETS_DIR / "sample_mask_bw.png")
    img_bw.use_fake_user = True
    img_gray = load_packed_image(ASSETS_DIR / "sample_portrait_gray.png")
    img_gray.use_fake_user = True

    tree = build_ex05_tree(groups, img_gray, dart_mesh, flap_col, mat_bird, mat_dbg)
    host = create_host_object("Ex05_Image_Texture_BW")
    mod = host.modifiers.new("Boids_05_Image", "NODES")
    mod.node_group = tree

    dp_tgt = get_modifier_input_path(mod, "Target Weight")
    for f, tw in [(1, 0.0), (30, 0.0), (46, 1.0), (130, 1.0), (142, 0.0), (160, 0.0)]:
        set_modifier_input(mod, "Target Weight", tw)
        host.keyframe_insert(data_path=dp_tgt, frame=f)
    set_modifier_input(mod, "Target Weight", 0.0)

    out_path = BLEND_DIR / "05_image_texture_bw_density.blend"
    if save:
        save_blend(out_path)
    return host, mod, out_path


if __name__ == "__main__":
    build_example_05(save=True)
