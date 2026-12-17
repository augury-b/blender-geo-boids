"""Visual instancing node groups, 12-pose stylized flapping bird library, debug overlay, and shader materials."""

import math
import bpy
import bmesh
from ..node_layout import NodeBuilder, mark_as_asset, validate_tree


def _get_or_new_tree(name: str) -> bpy.types.NodeTree:
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    return bpy.data.node_groups.new(name, "GeometryNodeTree")


def create_boid_material(name: str = "MAT_Boid_Stylized") -> bpy.types.Material:
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Metallic"].default_value = 0.15

    # Read instancer attributes propagated from point cloud -> Instance on Points
    attr_sp = nt.nodes.new("ShaderNodeAttribute")
    attr_sp.location = (-520, 220)
    attr_sp.attribute_type = "INSTANCER"
    attr_sp.attribute_name = "boid_speed_norm"

    attr_st = nt.nodes.new("ShaderNodeAttribute")
    attr_st.location = (-520, 20)
    attr_st.attribute_type = "INSTANCER"
    attr_st.attribute_name = "boid_state_weight"

    attr_lu = nt.nodes.new("ShaderNodeAttribute")
    attr_lu.location = (-520, -180)
    attr_lu.attribute_type = "INSTANCER"
    attr_lu.attribute_name = "boid_luma"

    # Free flight palette: deep teal-cyan -> crisp icy white with speed
    mix_free = nt.nodes.new("ShaderNodeMix")
    mix_free.data_type = "RGBA"
    mix_free.location = (-180, 220)
    mix_free.inputs["A"].default_value = (0.06, 0.56, 0.92, 1.0)
    mix_free.inputs["B"].default_value = (0.72, 0.94, 1.0, 1.0)
    nt.links.new(attr_sp.outputs["Fac"], mix_free.inputs["Factor"])

    # Target formation palette: warm coral -> radiant amber-gold scaled by target luma
    mix_tgt = nt.nodes.new("ShaderNodeMix")
    mix_tgt.data_type = "RGBA"
    mix_tgt.location = (-180, -20)
    mix_tgt.inputs["A"].default_value = (0.35, 0.18, 0.55, 1.0)
    mix_tgt.inputs["B"].default_value = (1.0, 0.62, 0.14, 1.0)
    nt.links.new(attr_lu.outputs["Fac"], mix_tgt.inputs["Factor"])

    # Blend between free flight and target state
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.location = (80, 120)
    nt.links.new(attr_st.outputs["Fac"], mix_col.inputs["Factor"])
    nt.links.new(mix_free.outputs["Result"], mix_col.inputs["A"])
    nt.links.new(mix_tgt.outputs["Result"], mix_col.inputs["B"])

    # Emission strength: subtle base glow + boost when locked onto bright target pixels
    mul_sl = nt.nodes.new("ShaderNodeMath")
    mul_sl.operation = "MULTIPLY"
    mul_sl.location = (-180, -220)
    nt.links.new(attr_st.outputs["Fac"], mul_sl.inputs[0])
    nt.links.new(attr_lu.outputs["Fac"], mul_sl.inputs[1])

    mul_boost = nt.nodes.new("ShaderNodeMath")
    mul_boost.operation = "MULTIPLY"
    mul_boost.location = (-10, -220)
    mul_boost.inputs[1].default_value = 1.4
    nt.links.new(mul_sl.outputs["Value"], mul_boost.inputs[0])

    add_em = nt.nodes.new("ShaderNodeMath")
    add_em.operation = "ADD"
    add_em.location = (160, -180)
    add_em.inputs[0].default_value = 0.75
    nt.links.new(mul_boost.outputs["Value"], add_em.inputs[1])

    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Emission Color"])
    nt.links.new(add_em.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    return mat


def create_debug_arrow_material(name: str = "MAT_Boid_DebugArrow") -> bpy.types.Material:
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Base Color"].default_value = (0.2, 1.0, 0.45, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.2, 1.0, 0.45, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 2.8
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_dart_mesh(name: str = "BOID_Dart_Mesh", material: bpy.types.Material = None) -> bpy.types.Mesh:
    """Create a crisp aerodynamic delta-dart pointing +Y, top fin +Z, wings +/-X."""
    if name in bpy.data.meshes:
        bpy.data.meshes.remove(bpy.data.meshes[name])
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    nose = bm.verts.new((0.0, 0.75, 0.0))
    tail_c = bm.verts.new((0.0, -0.45, 0.04))
    wing_l = bm.verts.new((-0.55, -0.55, -0.04))
    wing_r = bm.verts.new((0.55, -0.55, -0.04))
    keel_top = bm.verts.new((0.0, -0.25, 0.24))
    keel_bot = bm.verts.new((0.0, -0.25, -0.10))

    bm.faces.new((nose, wing_r, keel_top))
    bm.faces.new((nose, keel_top, wing_l))
    bm.faces.new((nose, keel_bot, wing_r))
    bm.faces.new((nose, wing_l, keel_bot))
    bm.faces.new((keel_top, wing_r, tail_c))
    bm.faces.new((keel_top, tail_c, wing_l))
    bm.faces.new((keel_bot, tail_c, wing_r))
    bm.faces.new((keel_bot, wing_l, tail_c))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    if material is not None:
        mesh.materials.append(material)
    return mesh


def _build_bird_pose_mesh(name: str, phase: float, material: bpy.types.Material = None) -> bpy.types.Mesh:
    """Create a single stylized soaring-bird mesh pose at wingbeat angle `phase` in [0, 2pi)."""
    if name in bpy.data.meshes:
        bpy.data.meshes.remove(bpy.data.meshes[name])
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Wing kinematics: inner elbow leads, outer wingtip lags for organic fluid snap
    inner_ang = math.radians(26.0) * math.sin(phase)
    outer_ang = math.radians(44.0) * math.sin(phase - 0.6)

    # Central fuselage spine (+Y forward, +Z up)
    beak = bm.verts.new((0.0, 0.72, 0.02))
    head_t = bm.verts.new((0.0, 0.42, 0.12))
    head_b = bm.verts.new((0.0, 0.42, -0.06))
    chest_t = bm.verts.new((0.0, 0.10, 0.14))
    chest_b = bm.verts.new((0.0, 0.10, -0.10))
    rump_t = bm.verts.new((0.0, -0.32, 0.06))
    rump_b = bm.verts.new((0.0, -0.32, -0.04))
    tail_l = bm.verts.new((-0.22, -0.78, 0.03))
    tail_c = bm.verts.new((0.0, -0.66, 0.02))
    tail_r = bm.verts.new((0.22, -0.78, 0.03))

    # Wing anchor points (left = -X, right = +X)
    def wing_pts(side: float):
        # Shoulder root
        sh_f = bm.verts.new((side * 0.09, 0.24, 0.05))
        sh_b = bm.verts.new((side * 0.09, -0.12, 0.03))
        # Mid-wing elbow
        l1 = 0.44
        mx = side * (0.09 + l1 * math.cos(inner_ang))
        mz = 0.05 + l1 * math.sin(inner_ang)
        m_f = bm.verts.new((mx, 0.16, mz))
        m_b = bm.verts.new((mx, -0.18, mz - 0.02))
        # Swept wingtip
        l2 = 0.48
        ang2 = inner_ang + outer_ang
        tx = mx + side * l2 * math.cos(ang2)
        tz = mz + l2 * math.sin(ang2)
        tip = bm.verts.new((tx, -0.30, tz))
        return sh_f, sh_b, m_f, m_b, tip

    l_sf, l_sb, l_mf, l_mb, l_tip = wing_pts(-1.0)
    r_sf, r_sb, r_mf, r_mb, r_tip = wing_pts(1.0)

    # Fuselage faces
    bm.faces.new((beak, head_t, r_sf))
    bm.faces.new((beak, l_sf, head_t))
    bm.faces.new((beak, r_sf, head_b))
    bm.faces.new((beak, head_b, l_sf))

    bm.faces.new((head_t, chest_t, r_sf))
    bm.faces.new((head_t, l_sf, chest_t))
    bm.faces.new((head_b, r_sf, chest_b))
    bm.faces.new((head_b, chest_b, l_sf))

    bm.faces.new((chest_t, rump_t, r_sb, r_sf))
    bm.faces.new((chest_t, l_sf, l_sb, rump_t))
    bm.faces.new((chest_b, r_sf, r_sb, rump_b))
    bm.faces.new((chest_b, rump_b, l_sb, l_sf))

    # Tail fan
    bm.faces.new((rump_t, tail_r, tail_c))
    bm.faces.new((rump_t, tail_c, tail_l))
    bm.faces.new((rump_b, tail_c, tail_r))
    bm.faces.new((rump_b, tail_l, tail_c))

    # Wings (thin double-sided sleek blades or single clean airfoil)
    bm.faces.new((r_sf, r_mf, r_mb, r_sb))
    bm.faces.new((r_mf, r_tip, r_mb))
    bm.faces.new((l_sf, l_sb, l_mb, l_mf))
    bm.faces.new((l_mf, l_mb, l_tip))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    if material is not None:
        mesh.materials.append(material)
    return mesh


def ensure_bird_flap_collection(
    col_name: str = "BOID_Bird_Flap_Poses",
    num_poses: int = 12,
    material: bpy.types.Material = None,
) -> bpy.types.Collection:
    """Create a hidden collection of 12 flapping-bird poses for zero-cost GPU instancing."""
    if col_name in bpy.data.collections:
        col = bpy.data.collections[col_name]
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)

    col.hide_viewport = True
    col.hide_render = True

    for i in range(num_poses):
        phase = (2.0 * math.pi * i) / num_poses
        mesh = _build_bird_pose_mesh(f"BOID_Bird_Pose_{i:02d}", phase, material=material)
        obj = bpy.data.objects.new(f"BOID_Bird_Pose_{i:02d}", mesh)
        col.objects.link(obj)

    return col


def build_debug_force_arrows(mark_assets: bool = False) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Debug_Force_Arrows")
    b = NodeBuilder(tree)

    b.add_input("Points", "NodeSocketGeometry")
    b.add_input("Velocity", "NodeSocketVector", (0.0, 1.0, 0.0))
    b.add_input("Stride", "NodeSocketInt", 8, min_value=1, max_value=100)
    b.add_input("Arrow Scale", "NodeSocketFloat", 0.14, min_value=0.01, max_value=5.0)
    b.add_input("Material", "NodeSocketMaterial")
    b.add_output("Arrows", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs", "inputs")
    f_dbg = b.add_frame("Strided Velocity Vector Needles", "visuals")

    gi = b.add("NodeGroupInput", -700, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 760, 0, frame=f_dbg)

    idx = b.add("GeometryNodeInputIndex", -460, 220, frame=f_dbg, label="Point Index")
    rem = b.imath("FLOORED_MODULO", -260, 220, frame=f_dbg, label="Index % Stride", a=(idx, "Index"), b=b.imath("MAXIMUM", -460, 100, frame=f_dbg, a=(gi, "Stride"), b=1))
    sel = b.cmp("INT", "EQUAL", -60, 220, frame=f_dbg, label="Show Every K-th", a=(rem, "Value"), b=0)

    # Slender cylinder/line arrow pointing along +Z internally, rotated along velocity
    line = b.add("GeometryNodeCurvePrimitiveLine", -460, -100, frame=f_dbg, label="Arrow Shaft", inputs={"Start": (0.0, 0.0, 0.0), "End": (0.0, 0.0, 1.0)})
    prof = b.add("GeometryNodeCurvePrimitiveCircle", -460, -280, frame=f_dbg, label="Thin Profile", inputs={"Resolution": 6, "Radius": 0.08})
    shaft = b.add("GeometryNodeCurveToMesh", -240, -140, frame=f_dbg, label="Shaft Mesh", inputs={"Curve": (line, "Curve"), "Profile Curve": (prof, "Curve"), "Fill Caps": True})

    speed = b.vmath("LENGTH", -260, -40, frame=f_dbg, label="Speed", a=(gi, "Velocity"))
    z_len = b.math("MULTIPLY", -60, -40, frame=f_dbg, label="Speed * Scale", a=(speed, "Value"), b=(gi, "Arrow Scale"))
    sc_vec = b.add("ShaderNodeCombineXYZ", 120, -40, frame=f_dbg, label="Arrow Scale Vec", inputs={"X": (gi, "Arrow Scale"), "Y": (gi, "Arrow Scale"), "Z": (z_len, "Value")})
    rot = b.add("FunctionNodeAlignRotationToVector", 120, 120, frame=f_dbg, label="Align +Z to Vel", props={"axis": "Z", "pivot_axis": "AUTO"}, inputs={"Factor": 1.0, "Vector": b.vmath("NORMALIZE", -60, 80, frame=f_dbg, a=(gi, "Velocity"))})

    inst = b.add(
        "GeometryNodeInstanceOnPoints",
        340,
        80,
        frame=f_dbg,
        label="Instance Arrows",
        inputs={
            "Points": (gi, "Points"),
            "Selection": (sel, "Result"),
            "Instance": (shaft, "Mesh"),
            "Rotation": (rot, "Rotation"),
            "Scale": (sc_vec, "Vector"),
        },
    )
    set_mat = b.add("GeometryNodeSetMaterial", 540, 80, frame=f_dbg, label="Debug Material", inputs={"Geometry": (inst, "Instances"), "Material": (gi, "Material")})
    b.link(set_mat, "Geometry", go, "Arrows")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Toggleable debug overlay instancing velocity arrows on every Nth boid.", ["boids", "debug", "visuals"])
    return tree


def build_instance_birds(
    orient_group: bpy.types.NodeTree,
    debug_group: bpy.types.NodeTree,
    mark_assets: bool = False,
) -> bpy.types.NodeTree:
    tree = _get_or_new_tree("BOID_Instance_Birds")
    b = NodeBuilder(tree)

    b.add_input("Points", "NodeSocketGeometry")
    b.add_input("Dart Mesh", "NodeSocketGeometry")
    b.add_input("Flap Collection", "NodeSocketCollection")
    b.add_input("Use Flap Library", "NodeSocketBool", False)
    b.add_input("Bird Scale", "NodeSocketFloat", 0.25, min_value=0.01, max_value=10.0)
    b.add_input("Bank Strength", "NodeSocketFloat", 0.22, min_value=0.0, max_value=2.0)
    b.add_input("State Weight", "NodeSocketFloat", 0.0, description="Scalar or per-point formation weight [0,1]")
    b.add_input("Material", "NodeSocketMaterial")
    b.add_input("Show Debug Arrows", "NodeSocketBool", False)
    b.add_input("Debug Material", "NodeSocketMaterial")
    b.add_input("Debug Stride", "NodeSocketInt", 8, min_value=1, max_value=100)
    b.add_output("Instances", "NodeSocketGeometry")

    f_in = b.add_frame("Inputs & Attributes", "inputs")
    f_inst = b.add_frame("Aerodynamic Banking & Wingbeat Instancing", "visuals")
    f_dbg = b.add_frame("Optional Debug Velocity Overlay", "visuals")

    gi = b.add("NodeGroupInput", -900, 0, frame=f_in)
    go = b.add("NodeGroupOutput", 1220, 0, frame=f_inst)

    attr_vel = b.add("GeometryNodeInputNamedAttribute", -660, 260, frame=f_in, label="Read velocity", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "velocity"})
    attr_acc = b.add("GeometryNodeInputNamedAttribute", -660, 100, frame=f_in, label="Read accel_smooth", props={"data_type": "FLOAT_VECTOR"}, inputs={"Name": "accel_smooth"})
    attr_flap = b.add("GeometryNodeInputNamedAttribute", -660, -60, frame=f_in, label="Read flap_phase", props={"data_type": "FLOAT"}, inputs={"Name": "flap_phase"})

    # Store boid_state_weight so Material ShaderNodeAttribute(INSTANCER) can read it cleanly
    st_sw = b.add("GeometryNodeStoreNamedAttribute", -420, 340, frame=f_inst, label="Store boid_state_weight", props={"data_type": "FLOAT", "domain": "POINT"}, inputs={"Geometry": (gi, "Points"), "Name": "boid_state_weight", "Value": (gi, "State Weight")})

    # Compute banking rotation
    rot = b.group(
        orient_group,
        -380,
        140,
        frame=f_inst,
        label="Orient & Bank (+Y, +Z)",
        inputs={"Velocity": (attr_vel, "Attribute"), "Accel": (attr_acc, "Attribute"), "Bank Strength": (gi, "Bank Strength")},
    )

    # Convert flap_phase -> integer pose index [0..11]
    two_pi = 2.0 * math.pi
    mod_phi = b.math("FLOORED_MODULO", -380, -80, frame=f_inst, label="phase % 2pi", a=(attr_flap, "Attribute"), b=two_pi)
    norm_phi = b.math("DIVIDE", -180, -80, frame=f_inst, label="phase / 2pi", a=(mod_phi, "Value"), b=two_pi)
    pose_f = b.math("MULTIPLY", 0, -80, frame=f_inst, label="* 12 Poses", a=(norm_phi, "Value"), b=12.0)
    pose_idx = b.imath("FLOORED_MODULO", 180, -80, frame=f_inst, label="Pose Index [0..11]", a=b.math("FLOOR", 90, -80, frame=f_inst, a=(pose_f, "Value")), b=12)

    # Uniform scale + subtle per-bird size variation from seed_phase if present
    attr_seed = b.add("GeometryNodeInputNamedAttribute", -660, -220, frame=f_in, label="Read seed_phase", props={"data_type": "FLOAT"}, inputs={"Name": "seed_phase"})
    size_var = b.add("ShaderNodeMapRange", -380, -240, frame=f_inst, label="Size Var [0.85, 1.15]", props={"clamp": True}, inputs={"Value": (attr_seed, "Attribute"), "From Min": 0.0, "From Max": 1.0, "To Min": 0.85, "To Max": 1.15})
    eff_sc = b.math("MULTIPLY", -140, -240, frame=f_inst, label="BirdScale * Var", a=(gi, "Bird Scale"), b=(size_var, "Result"))
    sc_vec = b.add("ShaderNodeCombineXYZ", 60, -240, frame=f_inst, label="Scale Vec", inputs={"X": (eff_sc, "Value"), "Y": (eff_sc, "Value"), "Z": (eff_sc, "Value")})

    # Branch A: Simple Dart Mesh
    inst_dart = b.add(
        "GeometryNodeInstanceOnPoints",
        420,
        240,
        frame=f_inst,
        label="Instance Dart Mesh",
        inputs={
            "Points": (st_sw, "Geometry"),
            "Instance": (gi, "Dart Mesh"),
            "Rotation": (rot, "Rotation"),
            "Scale": (sc_vec, "Vector"),
        },
    )

    # Branch B: 12-Pose Flapping Collection
    col_info = b.add(
        "GeometryNodeCollectionInfo",
        180,
        40,
        frame=f_inst,
        label="Flap Pose Collection",
        inputs={"Collection": (gi, "Flap Collection"), "Separate Children": True, "Reset Children": True},
    )
    inst_flap = b.add(
        "GeometryNodeInstanceOnPoints",
        420,
        20,
        frame=f_inst,
        label="Instance Flapping Bird",
        inputs={
            "Points": (st_sw, "Geometry"),
            "Instance": (col_info, "Instances"),
            "Pick Instance": True,
            "Instance Index": (pose_idx, "Value"),
            "Rotation": (rot, "Rotation"),
            "Scale": (sc_vec, "Vector"),
        },
    )

    chosen = b.switch("GEOMETRY", 640, 140, frame=f_inst, label="Dart vs Flap Birds", cond=(gi, "Use Flap Library"), false_val=(inst_dart, "Instances"), true_val=(inst_flap, "Instances"))
    mat_birds = b.add("GeometryNodeSetMaterial", 840, 140, frame=f_inst, label="Apply Boid Material", inputs={"Geometry": (chosen, "Output"), "Material": (gi, "Material")})

    # Debug force arrows overlay
    dbg = b.group(
        debug_group,
        640,
        -180,
        frame=f_dbg,
        label="Debug Velocity Arrows",
        inputs={
            "Points": (st_sw, "Geometry"),
            "Velocity": (attr_vel, "Attribute"),
            "Stride": (gi, "Debug Stride"),
            "Arrow Scale": 0.14,
            "Material": (gi, "Debug Material"),
        },
    )
    dbg_gate = b.switch("GEOMETRY", 840, -140, frame=f_dbg, label="Toggle Debug Arrows", cond=(gi, "Show Debug Arrows"), false_val=None, true_val=(dbg, "Arrows"))
    joined = b.add("GeometryNodeJoinGeometry", 1040, 40, frame=f_inst, label="Join Birds + Debug", inputs={"Geometry": (mat_birds, "Geometry")})
    b.link(dbg_gate, "Output", joined, "Geometry")
    b.link(joined, "Geometry", go, "Instances")

    validate_tree(tree)
    if mark_assets:
        mark_as_asset(tree, "Instance aerodynamic darts or 12-pose animated flapping birds with banking and optional debug arrows.", ["boids", "visuals", "instancing"])
    return tree


def build_visual_groups(groups: dict, mark_assets: bool = False) -> dict:
    dbg = build_debug_force_arrows(mark_assets=mark_assets)
    inst = build_instance_birds(groups["BOID_Orient_And_Bank"], dbg, mark_assets=mark_assets)
    return {dbg.name: dbg, inst.name: inst}
