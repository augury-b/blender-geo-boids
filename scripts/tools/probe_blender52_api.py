import json
import os
import sys
import tempfile
import bpy


NODE_IDS = [
    "GeometryNodeSimulationInput",
    "GeometryNodeSimulationOutput",
    "GeometryNodeRepeatInput",
    "GeometryNodeRepeatOutput",
    "GeometryNodeAccumulateField",
    "GeometryNodeIndexOfNearest",
    "GeometryNodeSortElements",
    "GeometryNodeSampleIndex",
    "GeometryNodeSampleNearest",
    "GeometryNodeSampleNearestSurface",
    "GeometryNodeProximity",
    "GeometryNodeDistributePointsOnFaces",
    "GeometryNodeFillCurve",
    "GeometryNodeResampleCurve",
    "GeometryNodeCurveToPoints",
    "GeometryNodeImageTexture",
    "GeometryNodePoints",
    "GeometryNodeInstanceOnPoints",
    "GeometryNodeSetPosition",
    "GeometryNodeStoreNamedAttribute",
    "GeometryNodeInputNamedAttribute",
    "GeometryNodeDeleteGeometry",
    "GeometryNodeJoinGeometry",
    "GeometryNodeTransform",
    "GeometryNodeSwitch",
    "GeometryNodeIndexSwitch",
    "GeometryNodeMenuSwitch",
    "GeometryNodeInputSceneTime",
    "GeometryNodeInputPosition",
    "GeometryNodeInputNormal",
    "GeometryNodeInputIndex",
    "GeometryNodeInputID",
    "GeometryNodeBoundBox",
    "GeometryNodeAttributeDomainSize",
    "GeometryNodeAttributeStatistic",
    "GeometryNodeObjectInfo",
    "GeometryNodeCollectionInfo",
    "GeometryNodeSetMaterial",
    "GeometryNodeSetShadeSmooth",
    "GeometryNodeRealizeInstances",
    "GeometryNodeCaptureAttribute",
    "GeometryNodeSeparateGeometry",
    "GeometryNodeMeshCone",
    "GeometryNodeMeshIcoSphere",
    "GeometryNodeMeshUVSphere",
    "GeometryNodeMeshCube",
    "GeometryNodeMeshGrid",
    "GeometryNodeCurvePrimitiveCircle",
    "GeometryNodeCurvePrimitiveLine",
    "GeometryNodeCurveToMesh",
    "GeometryNodeSetCurveRadius",
    "GeometryNodeRotateInstances",
    "GeometryNodeScaleInstances",
    "FunctionNodeAlignRotationToVector",
    "FunctionNodeRandomValue",
    "FunctionNodeCompare",
    "FunctionNodeBooleanMath",
    "FunctionNodeIntegerMath",
    "ShaderNodeVectorMath",
    "ShaderNodeMath",
    "ShaderNodeMapRange",
    "ShaderNodeMix",
    "ShaderNodeSeparateXYZ",
    "ShaderNodeCombineXYZ",
    "ShaderNodeSeparateColor",
    "ShaderNodeTexNoise",
    "ShaderNodeClamp",
    "ShaderNodeFloatCurve",
    "ShaderNodeValToRGB",
    "GeometryNodeCombineBundle",
    "GeometryNodeSeparateBundle",
    "GeometryNodeGroup",
    "NodeGroupInput",
    "NodeGroupOutput",
    "NodeFrame",
    "NodeReroute",
]


def dump_sockets(node):
    return {
        "inputs": [
            {
                "name": s.name,
                "identifier": s.identifier,
                "type": s.type,
                "enabled": s.enabled,
            }
            for s in node.inputs
        ],
        "outputs": [
            {
                "name": s.name,
                "identifier": s.identifier,
                "type": s.type,
                "enabled": s.enabled,
            }
            for s in node.outputs
        ],
        "props": [
            p.identifier
            for p in node.bl_rna.properties
            if p.identifier
            not in {
                "rna_type",
                "type",
                "location",
                "location_absolute",
                "width",
                "height",
                "name",
                "label",
                "inputs",
                "outputs",
                "internal_links",
                "parent",
                "use_custom_color",
                "color",
                "select",
                "show_options",
                "show_preview",
                "hide",
                "mute",
                "show_texture",
                "bl_idname",
                "bl_label",
                "bl_description",
                "bl_icon",
                "bl_static_type",
                "bl_width_default",
                "bl_width_min",
                "bl_width_max",
                "bl_height_default",
                "bl_height_min",
                "bl_height_max",
                "dimensions",
                "warning_propagation",
                "debug_zone_lazy_inputs",
            }
        ],
    }


def main():
    report = {
        "blender_version": list(bpy.app.version),
        "blender_version_string": bpy.app.version_string,
        "nodes": {},
        "missing_nodes": [],
        "zones": {},
        "bundles": {},
        "modifier_api": {},
        "svg_import": {},
        "cycles_render": {},
    }

    nt = bpy.data.node_groups.new("ProbeTree", "GeometryNodeTree")

    for nid in NODE_IDS:
        try:
            node = nt.nodes.new(nid)
            report["nodes"][nid] = dump_sockets(node)
        except Exception as e:
            report["missing_nodes"].append({"id": nid, "error": str(e)})

    # Test Simulation Zone pairing
    try:
        sim_in = nt.nodes.new("GeometryNodeSimulationInput")
        sim_out = nt.nodes.new("GeometryNodeSimulationOutput")
        sim_in.pair_with_output(sim_out)
        sim_out.state_items.new("VECTOR", "velocity")
        sim_out.state_items.new("FLOAT", "flap_phase")
        report["zones"]["simulation"] = {
            "state_items_methods": [m for m in dir(sim_out.state_items) if not m.startswith("_")],
            "sim_in_outputs": [(s.name, s.type, s.enabled) for s in sim_in.outputs],
            "sim_out_inputs": [(s.name, s.type, s.enabled) for s in sim_out.inputs],
            "sim_out_outputs": [(s.name, s.type, s.enabled) for s in sim_out.outputs],
        }
    except Exception as e:
        report["zones"]["simulation_error"] = str(e)

    # Test Repeat Zone pairing
    try:
        rep_in = nt.nodes.new("GeometryNodeRepeatInput")
        rep_out = nt.nodes.new("GeometryNodeRepeatOutput")
        rep_in.pair_with_output(rep_out)
        rep_out.repeat_items.new("VECTOR", "sum_vec")
        report["zones"]["repeat"] = {
            "rep_in_inputs": [(s.name, s.type, s.enabled) for s in rep_in.inputs],
            "rep_in_outputs": [(s.name, s.type, s.enabled) for s in rep_in.outputs],
            "rep_out_inputs": [(s.name, s.type, s.enabled) for s in rep_out.inputs],
            "rep_out_outputs": [(s.name, s.type, s.enabled) for s in rep_out.outputs],
        }
    except Exception as e:
        report["zones"]["repeat_error"] = str(e)

    # Test Bundles
    try:
        cb = nt.nodes.new("GeometryNodeCombineBundle")
        sb = nt.nodes.new("GeometryNodeSeparateBundle")
        cb_attrs = [m for m in dir(cb) if not m.startswith("_")]
        sb_attrs = [m for m in dir(sb) if not m.startswith("_")]
        item_res = {}
        if hasattr(cb, "bundle_items"):
            cb.bundle_items.new("FLOAT", "Max Speed")
            cb.bundle_items.new("VECTOR", "Target Offset")
            sb.bundle_items.new("FLOAT", "Max Speed")
            sb.bundle_items.new("VECTOR", "Target Offset")
            item_res = {
                "cb_inputs": [(s.name, s.type, s.enabled) for s in cb.inputs],
                "cb_outputs": [(s.name, s.type, s.enabled) for s in cb.outputs],
                "sb_inputs": [(s.name, s.type, s.enabled) for s in sb.inputs],
                "sb_outputs": [(s.name, s.type, s.enabled) for s in sb.outputs],
            }
        report["bundles"] = {
            "cb_attrs": [a for a in cb_attrs if "item" in a or "bundle" in a or "socket" in a],
            "sb_attrs": [a for a in sb_attrs if "item" in a or "bundle" in a or "socket" in a],
            "items": item_res,
        }
    except Exception as e:
        report["bundles_error"] = str(e)

    # Test dynamic data_type modes on key nodes
    dyn = {}
    for nid, prop, vals in [
        ("FunctionNodeCompare", "data_type", ["FLOAT", "INT", "VECTOR"]),
        ("FunctionNodeRandomValue", "data_type", ["FLOAT", "INT", "FLOAT_VECTOR", "BOOLEAN"]),
        ("ShaderNodeMix", "data_type", ["FLOAT", "VECTOR", "RGBA", "ROTATION"]),
        ("GeometryNodeSwitch", "input_type", ["FLOAT", "INT", "VECTOR", "BOOLEAN", "GEOMETRY", "ROTATION"]),
        ("GeometryNodeAccumulateField", "data_type", ["FLOAT", "INT", "FLOAT_VECTOR"]),
        ("GeometryNodeSampleIndex", "data_type", ["FLOAT", "INT", "FLOAT_VECTOR"]),
        ("GeometryNodeStoreNamedAttribute", "data_type", ["FLOAT", "INT", "FLOAT_VECTOR"]),
        ("GeometryNodeInputNamedAttribute", "data_type", ["FLOAT", "INT", "FLOAT_VECTOR"]),
        ("GeometryNodeCaptureAttribute", "data_type", ["FLOAT", "FLOAT_VECTOR"]),
    ]:
        try:
            n = nt.nodes.new(nid)
            dyn[nid] = {}
            if hasattr(n, prop):
                for v in vals:
                    try:
                        setattr(n, prop, v)
                        dyn[nid][v] = {
                            "in": [(s.name, s.identifier, s.type) for s in n.inputs if s.enabled],
                            "out": [(s.name, s.identifier, s.type) for s in n.outputs if s.enabled],
                        }
                    except Exception as e:
                        dyn[nid][v] = {"error": str(e)}
            else:
                dyn[nid] = {"no_prop": prop, "props": [p.identifier for p in n.bl_rna.properties]}
        except Exception as e:
            dyn[nid] = {"node_error": str(e)}
    report["dynamic_nodes"] = dyn

    # CaptureAttribute items API check (4.2+ capture_items)
    try:
        ca = nt.nodes.new("GeometryNodeCaptureAttribute")
        ca_info = {"has_capture_items": hasattr(ca, "capture_items")}
        if hasattr(ca, "capture_items"):
            ca.capture_items.new("FLOAT_VECTOR", "vel")
            ca_info["in"] = [(s.name, s.type, s.enabled) for s in ca.inputs]
            ca_info["out"] = [(s.name, s.type, s.enabled) for s in ca.outputs]
        report["capture_attribute"] = ca_info
    except Exception as e:
        report["capture_attribute_error"] = str(e)

    # Check GeometryNodeDistributePointsOnFaces, SampleNearestSurface, ImageTexture, SortElements, IndexOfNearest, FillCurve, Proximity
    special = {}
    for nid in [
        "GeometryNodeDistributePointsOnFaces",
        "GeometryNodeSampleNearestSurface",
        "GeometryNodeProximity",
        "GeometryNodeImageTexture",
        "GeometryNodeSortElements",
        "GeometryNodeIndexOfNearest",
        "GeometryNodeFillCurve",
        "GeometryNodeResampleCurve",
        "GeometryNodeCurveToPoints",
        "FunctionNodeAlignRotationToVector",
        "ShaderNodeVectorMath",
        "ShaderNodeMath",
        "GeometryNodeInstanceOnPoints",
    ]:
        n = nt.nodes.new(nid)
        special[nid] = {
            "in_enabled": [(s.name, s.identifier, s.type) for s in n.inputs if s.enabled],
            "out_enabled": [(s.name, s.identifier, s.type) for s in n.outputs if s.enabled],
            "enum_props": {
                p.identifier: [it.identifier for it in p.enum_items]
                for p in n.bl_rna.properties
                if p.type == "ENUM" and p.identifier not in {"type", "warning_propagation"}
            },
        }
    report["special_nodes"] = special

    # Test Blender 5.2 Modifier RNA API
    try:
        ng = bpy.data.node_groups.new("ModTest", "GeometryNodeTree")
        s_geo_in = ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        s_geo_out = ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        s_count = ng.interface.new_socket("Count", in_out="INPUT", socket_type="NodeSocketInt")
        s_count.default_value = 500
        s_obj = ng.interface.new_socket("Target", in_out="INPUT", socket_type="NodeSocketObject")
        s_img = ng.interface.new_socket("Mask", in_out="INPUT", socket_type="NodeSocketImage")
        s_col = ng.interface.new_socket("SVG Col", in_out="INPUT", socket_type="NodeSocketCollection")
        s_bool = ng.interface.new_socket("Enabled", in_out="INPUT", socket_type="NodeSocketBool")
        gi = ng.nodes.new("NodeGroupInput")
        go = ng.nodes.new("NodeGroupOutput")
        ng.links.new(gi.outputs["Geometry"], go.inputs["Geometry"])

        bpy.ops.mesh.primitive_plane_add()
        obj = bpy.context.active_object
        mod = obj.modifiers.new("TestGN", "NODES")
        mod.node_group = ng
        has_props = hasattr(mod, "properties")
        props_info = {}
        if has_props:
            props_info["dir_properties"] = [a for a in dir(mod.properties) if not a.startswith("_")]
            if hasattr(mod.properties, "inputs"):
                inps = mod.properties.inputs
                props_info["dir_inputs"] = [a for a in dir(inps) if not a.startswith("_")]
                props_info["s_count_ident"] = s_count.identifier
                sock_prop = getattr(inps, s_count.identifier, None)
                props_info["sock_prop_dir"] = [a for a in dir(sock_prop) if not a.startswith("_")] if sock_prop else None
                if sock_prop is not None:
                    sock_prop.value = 1234
                    props_info["after_set_count"] = sock_prop.value
        report["modifier_api"] = {
            "has_properties": has_props,
            "props_info": props_info,
        }
    except Exception as e:
        report["modifier_api_error"] = str(e)

    # Test SVG importer availability
    try:
        report["svg_import"]["has_import_curve_svg"] = hasattr(bpy.ops.import_curve, "svg")
    except Exception as e:
        report["svg_import"]["error"] = str(e)

    # Test Cycles CPU render
    try:
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 4
        scene.cycles.use_denoising = False
        scene.render.resolution_x = 128
        scene.render.resolution_y = 128
        bpy.ops.object.light_add(type="SUN", location=(4, -4, 6))
        bpy.ops.object.camera_add(location=(0, -5, 2), rotation=(1.3, 0, 0))
        scene.camera = bpy.context.active_object
        tmp_png = os.path.join(tempfile.gettempdir(), "probe_cycles.png")
        scene.render.filepath = tmp_png
        bpy.ops.render.render(write_still=True)
        report["cycles_render"] = {
            "ok": os.path.exists(tmp_png),
            "size": os.path.getsize(tmp_png) if os.path.exists(tmp_png) else 0,
        }
    except Exception as e:
        report["cycles_render_error"] = str(e)

    out_path = "/tmp/probe_blender52_report.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Wrote {out_path}")
    print("Blender version:", report["blender_version_string"])
    print("Missing nodes:", report["missing_nodes"])
    print("Cycles render:", report.get("cycles_render", report.get("cycles_render_error")))


if __name__ == "__main__":
    main()
