"""Shared Blender 5.2 scene setup, lighting, camera framing, and mesh helpers."""

import math
from pathlib import Path
import bpy
import bmesh


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
BLEND_DIR = REPO_ROOT / "blend"


def reset_scene(frame_start: int = 1, frame_end: int = 120, fps: int = 24) -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    scene.frame_current = 1
    scene.render.fps = fps

    # Cycles CPU defaults for reproducible headless & desktop renders
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX / Filmic clean tone mapping
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    # Rich dark midnight backdrop so cyan/gold birds pop crisply
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.014, 0.020, 0.036, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    return scene


def setup_studio_lighting() -> bpy.types.Collection:
    col = bpy.data.collections.new("Studio_Rig")
    bpy.context.scene.collection.children.link(col)

    # Key Sun
    sun_data = bpy.data.lights.new("Key_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("Key_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))
    col.objects.link(sun_obj)

    # Cool Fill Area
    fill_data = bpy.data.lights.new("Fill_Area", type="AREA")
    fill_data.energy = 350.0
    fill_data.size = 12.0
    fill_data.color = (0.45, 0.72, 1.0)
    fill_obj = bpy.data.objects.new("Fill_Area", fill_data)
    fill_obj.location = (-12.0, -10.0, 6.0)
    fill_obj.rotation_euler = (math.radians(65), 0.0, math.radians(-48))
    col.objects.link(fill_obj)

    # Warm Rim Area
    rim_data = bpy.data.lights.new("Rim_Area", type="AREA")
    rim_data.energy = 500.0
    rim_data.size = 10.0
    rim_data.color = (1.0, 0.72, 0.42)
    rim_obj = bpy.data.objects.new("Rim_Area", rim_data)
    rim_obj.location = (10.0, 12.0, 8.0)
    rim_obj.rotation_euler = (math.radians(115), 0.0, math.radians(40))
    col.objects.link(rim_obj)

    return col


def setup_camera(
    location=(0.0, -24.0, 4.5),
    target=(0.0, 0.0, 0.0),
    lens: float = 42.0,
) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new("Main_Camera")
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("Main_Camera", cam_data)
    cam_obj.location = location

    tgt_empty = bpy.data.objects.new("Camera_Target", None)
    tgt_empty.location = target
    bpy.context.scene.collection.objects.link(tgt_empty)
    bpy.context.scene.collection.objects.link(cam_obj)

    con = cam_obj.constraints.new(type="TRACK_TO")
    con.target = tgt_empty
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    bpy.context.scene.camera = cam_obj
    return cam_obj


def add_camera(
    name: str,
    location,
    target=(0.0, 0.0, 0.0),
    lens: float = 35.0,
) -> bpy.types.Object:
    """Create an auxiliary tracked camera without changing scene.camera."""
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = location

    tgt_empty = bpy.data.objects.new(f"{name}_Target", None)
    tgt_empty.location = target
    bpy.context.scene.collection.objects.link(tgt_empty)
    bpy.context.scene.collection.objects.link(cam_obj)

    con = cam_obj.constraints.new(type="TRACK_TO")
    con.target = tgt_empty
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    return cam_obj


def create_host_object(name: str = "Boids_System") -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_Base")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_torus_mesh_object(
    name: str = "Region_Torus",
    major_radius: float = 6.2,
    minor_radius: float = 2.3,
    major_seg: int = 48,
    minor_seg: int = 24,
    rotation=(math.radians(18), math.radians(-12), 0.0),
    wire_reference: bool = True,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()

    verts_ring = []
    for i in range(major_seg):
        u = 2.0 * math.pi * i / major_seg
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for j in range(minor_seg):
            v = 2.0 * math.pi * j / minor_seg
            cv, sv = math.cos(v), math.sin(v)
            r = major_radius + minor_radius * cv
            # Torus in XZ plane facing camera cleanly!
            x = r * cu
            y = minor_radius * sv
            z = r * su
            ring.append(bm.verts.new((x, y, z)))
        verts_ring.append(ring)

    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            bm.faces.new((verts_ring[i][j], verts_ring[ni][j], verts_ring[ni][nj], verts_ring[i][nj]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    if wire_reference:
        obj.display_type = "WIRE"
        obj.hide_render = True
    return obj


def create_trefoil_knot_object(
    name: str = "Target_Trefoil_Knot",
    scale: float = 2.25,
    tube_radius: float = 0.68,
    steps: int = 120,
    radial: int = 14,
    wire_reference: bool = True,
) -> bpy.types.Object:
    """Create a sculpted 3D (2,3) torus trefoil knot mesh for Ex 03 shape formation."""
    import mathutils

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()

    centers = []
    for i in range(steps):
        t = 2.0 * math.pi * i / steps
        x = (math.sin(t) + 2.0 * math.sin(2.0 * t)) * scale
        z = (math.cos(t) - 2.0 * math.cos(2.0 * t)) * scale
        y = (-math.sin(3.0 * t)) * scale * 1.1
        centers.append(mathutils.Vector((x, y, z)))

    rings = []
    for i in range(steps):
        prev_c = centers[(i - 1) % steps]
        next_c = centers[(i + 1) % steps]
        tan = (next_c - prev_c).normalized()
        up = mathutils.Vector((0.0, 0.0, 1.0))
        if abs(tan.dot(up)) > 0.95:
            up = mathutils.Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        binorm = side.cross(tan).normalized()
        ring = []
        for j in range(radial):
            a = 2.0 * math.pi * j / radial
            p = centers[i] + (side * math.cos(a) + binorm * math.sin(a)) * tube_radius
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(steps):
        ni = (i + 1) % steps
        for j in range(radial):
            nj = (j + 1) % radial
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if wire_reference:
        obj.display_type = "WIRE"
        obj.hide_render = True
    return obj


def create_hopf_link_object(
    name: str = "Target_Hopf_Link",
    major_radius: float = 4.4,
    minor_radius: float = 1.45,
    major_seg: int = 48,
    minor_seg: int = 20,
    rotation=(math.radians(16), math.radians(-12), math.radians(10)),
    wire_reference: bool = True,
) -> bpy.types.Object:
    """Create two interlocking orthogonal torus rings in a single closed manifold mesh."""
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    shift = major_radius * 0.5

    def _add_ring(plane: str, cx: float):
        rings = []
        for i in range(major_seg):
            u = 2.0 * math.pi * i / major_seg
            cu, su = math.cos(u), math.sin(u)
            ring = []
            for j in range(minor_seg):
                v = 2.0 * math.pi * j / minor_seg
                cv, sv = math.cos(v), math.sin(v)
                r = major_radius + minor_radius * cv
                if plane == "XZ":
                    x = cx + r * cu
                    y = minor_radius * sv
                    z = r * su
                else:
                    x = cx + r * cu
                    y = r * su
                    z = minor_radius * sv
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)
        for i in range(major_seg):
            ni = (i + 1) % major_seg
            for j in range(minor_seg):
                nj = (j + 1) % minor_seg
                bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    _add_ring("XZ", -shift)
    _add_ring("XY", +shift)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    if wire_reference:
        obj.display_type = "WIRE"
        obj.hide_render = True
    return obj


def import_svg_collection(svg_path: Path, col_name: str = "SVG_Curves") -> bpy.types.Collection:
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=str(svg_path))
    after = set(bpy.data.objects)
    new_objs = sorted(after - before, key=lambda o: o.name)

    col = bpy.data.collections.new(col_name)
    bpy.context.scene.collection.children.link(col)
    col.hide_viewport = True
    col.hide_render = True

    for obj in new_objs:
        if obj.type == "CURVE":
            obj.data.fill_mode = "NONE"
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
    return col


def load_packed_image(img_path: Path) -> bpy.types.Image:
    img = bpy.data.images.load(str(img_path), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    img.pack()
    return img


def save_blend(filepath: Path) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=str(filepath))
