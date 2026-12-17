"""Visual layout, framing, socket-safe node building, and validation utilities for Blender 5.2 Geometry Nodes."""

from typing import Any, Dict, List, Optional, Tuple, Union
import bpy


FRAME_COLORS: Dict[str, Tuple[float, float, float]] = {
    "inputs": (0.18, 0.28, 0.42),   # Slate Blue: Inputs & State
    "flock": (0.48, 0.34, 0.14),    # Warm Amber: Flocking Forces
    "targets": (0.13, 0.38, 0.38),  # Teal: Spatial Targets & Fields
    "mixer": (0.34, 0.20, 0.44),    # Purple: Steering Mixer & Transitions
    "physics": (0.15, 0.38, 0.24),  # Emerald: Integration & Kinematics
    "visuals": (0.46, 0.20, 0.26),  # Coral: Instancing, Banking & Debug
}


SocketKey = Union[str, int, Tuple[str, int]]
NodeRef = Union[bpy.types.Node, Tuple[bpy.types.Node, SocketKey]]


def resolve_socket(sockets, key: SocketKey, node_label: str = "") -> bpy.types.NodeSocket:
    """Resolve an enabled socket by name, (name, occurrence_idx), or raw index."""
    if isinstance(key, int):
        if key < 0 or key >= len(sockets):
            raise IndexError(f"Socket index {key} out of range on node '{node_label}'")
        sock = sockets[key]
        if not sock.enabled:
            raise RuntimeError(f"Socket index {key} ('{sock.name}') is disabled on '{node_label}'")
        return sock

    if isinstance(key, tuple):
        name, occ = key
        matches = [s for s in sockets if s.name == name and s.enabled]
        if occ >= len(matches):
            avail = [(s.name, s.identifier, s.enabled) for s in sockets]
            raise KeyError(f"Socket ('{name}', {occ}) not found on '{node_label}'. Available: {avail}")
        return matches[occ]

    # str lookup: prefer enabled match first
    enabled_matches = [s for s in sockets if s.name == key and s.enabled]
    if enabled_matches:
        return enabled_matches[0]
    # fallback by identifier among enabled
    id_matches = [s for s in sockets if s.identifier == key and s.enabled]
    if id_matches:
        return id_matches[0]

    avail = [(s.name, s.identifier, s.type, s.enabled) for s in sockets]
    raise KeyError(f"Enabled socket '{key}' not found on '{node_label}'. Available: {avail}")


class NodeBuilder:
    """Helper for building cleanly framed, self-documenting Geometry Node trees in Blender 5.2+."""

    def __init__(self, tree: bpy.types.NodeTree, clear: bool = True):
        self.tree = tree
        if clear:
            self.tree.nodes.clear()
            for item in list(self.tree.interface.items_tree):
                self.tree.interface.remove(item)

    # ------------------------------------------------------------------
    # Interface (Group Inputs / Outputs / Panels)
    # ------------------------------------------------------------------
    def add_panel(self, name: str, description: str = "", default_closed: bool = False):
        panel = self.tree.interface.new_panel(
            name=name,
            description=description,
            default_closed=default_closed,
        )
        return panel

    def add_input(
        self,
        name: str,
        socket_type: str,
        default: Any = None,
        min_value: Any = None,
        max_value: Any = None,
        subtype: str = "NONE",
        description: str = "",
        parent=None,
        panel=None,
    ):
        sock = self.tree.interface.new_socket(
            name=name,
            in_out="INPUT",
            socket_type=socket_type,
            parent=panel if panel is not None else parent,
        )
        if description:
            sock.description = description
        if subtype and hasattr(sock, "subtype"):
            try:
                sock.subtype = subtype
            except Exception:
                pass
        if min_value is not None and hasattr(sock, "min_value"):
            sock.min_value = min_value
        if max_value is not None and hasattr(sock, "max_value"):
            sock.max_value = max_value
        if default is not None and hasattr(sock, "default_value"):
            sock.default_value = default
        return sock

    def add_output(self, name: str, socket_type: str, description: str = ""):
        sock = self.tree.interface.new_socket(
            name=name,
            in_out="OUTPUT",
            socket_type=socket_type,
        )
        if description:
            sock.description = description
        return sock

    # ------------------------------------------------------------------
    # Frames, Nodes, Reroutes, Links
    # ------------------------------------------------------------------
    def add_frame(self, label: str, role: str = "inputs", label_size: int = 18) -> bpy.types.NodeFrame:
        frame = self.tree.nodes.new("NodeFrame")
        frame.label = label
        frame.name = f"Frame_{label}"
        frame.use_custom_color = True
        frame.color = FRAME_COLORS.get(role, (0.25, 0.25, 0.25))
        frame.label_size = label_size
        frame.shrink = True
        return frame

    def add(
        self,
        bl_idname: str,
        x: float = 0.0,
        y: float = 0.0,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        props: Optional[Dict[str, Any]] = None,
        defaults: Optional[Dict[SocketKey, Any]] = None,
        inputs: Optional[Dict[SocketKey, Any]] = None,
        width: Optional[float] = None,
    ) -> bpy.types.Node:
        node = self.tree.nodes.new(bl_idname)
        node.location = (x, y)
        if frame is not None:
            node.parent = frame
        if label:
            node.label = label
        if width is not None:
            node.width = width

        # Apply properties first so dynamic sockets enable/update
        if props:
            for k, v in props.items():
                setattr(node, k, v)

        # Apply socket defaults
        if defaults:
            for k, v in defaults.items():
                sock = resolve_socket(node.inputs, k, node.label or node.name)
                sock.default_value = v

        # Connect inputs (either link source or constant default)
        if inputs:
            for k, src in inputs.items():
                self.connect_or_set(src, node, k)

        return node

    def reroute(
        self,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        src: Optional[Any] = None,
    ) -> bpy.types.Node:
        node = self.tree.nodes.new("NodeReroute")
        node.location = (x, y)
        if frame is not None:
            node.parent = frame
        if label:
            node.label = label
        if src is not None:
            self.connect_or_set(src, node, 0)
        return node

    def connect_or_set(self, src: Any, dst_node: bpy.types.Node, dst_key: SocketKey) -> None:
        if isinstance(src, tuple) and len(src) == 2 and isinstance(src[0], bpy.types.Node):
            self.link(src[0], src[1], dst_node, dst_key)
        elif isinstance(src, bpy.types.Node):
            enabled_outs = [s for s in src.outputs if s.enabled and s.type != "CUSTOM"]
            if not enabled_outs:
                raise RuntimeError(f"Source node '{src.label or src.name}' has no enabled outputs")
            self.link(src, enabled_outs[0].name, dst_node, dst_key)
        elif isinstance(src, bpy.types.NodeSocket):
            dst_sock = resolve_socket(dst_node.inputs, dst_key, dst_node.label or dst_node.name)
            self.tree.links.new(src, dst_sock)
        else:
            dst_sock = resolve_socket(dst_node.inputs, dst_key, dst_node.label or dst_node.name)
            dst_sock.default_value = src

    def link(
        self,
        src_node: bpy.types.Node,
        src_key: SocketKey,
        dst_node: bpy.types.Node,
        dst_key: SocketKey,
    ) -> bpy.types.NodeLink:
        s_out = resolve_socket(src_node.outputs, src_key, src_node.label or src_node.name)
        s_in = resolve_socket(dst_node.inputs, dst_key, dst_node.label or dst_node.name)
        return self.tree.links.new(s_out, s_in)

    # ------------------------------------------------------------------
    # Shorthand builders for frequent math/logic/group nodes
    # ------------------------------------------------------------------
    def math(
        self,
        operation: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        a: Any = None,
        b: Any = None,
        c: Any = None,
        use_clamp: bool = False,
    ) -> bpy.types.Node:
        n = self.add(
            "ShaderNodeMath",
            x=x,
            y=y,
            frame=frame,
            label=label or operation.replace("_", " ").title(),
            props={"operation": operation, "use_clamp": use_clamp},
        )
        if a is not None:
            self.connect_or_set(a, n, ("Value", 0))
        if b is not None:
            self.connect_or_set(b, n, ("Value", 1))
        if c is not None:
            self.connect_or_set(c, n, ("Value", 2))
        return n

    def imath(
        self,
        operation: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        a: Any = None,
        b: Any = None,
    ) -> bpy.types.Node:
        n = self.add(
            "FunctionNodeIntegerMath",
            x=x,
            y=y,
            frame=frame,
            label=label or operation.replace("_", " ").title(),
            props={"operation": operation},
        )
        if a is not None:
            self.connect_or_set(a, n, ("Value", 0))
        if b is not None:
            self.connect_or_set(b, n, ("Value", 1))
        return n

    def bmath(
        self,
        operation: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        a: Any = None,
        b: Any = None,
    ) -> bpy.types.Node:
        n = self.add(
            "FunctionNodeBooleanMath",
            x=x,
            y=y,
            frame=frame,
            label=label or operation.replace("_", " ").title(),
            props={"operation": operation},
        )
        if a is not None:
            self.connect_or_set(a, n, ("Boolean", 0))
        if b is not None:
            self.connect_or_set(b, n, ("Boolean", 1))
        return n

    def vmath(
        self,
        operation: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        a: Any = None,
        b: Any = None,
        scale: Any = None,
    ) -> bpy.types.Node:
        n = self.add(
            "ShaderNodeVectorMath",
            x=x,
            y=y,
            frame=frame,
            label=label or operation.replace("_", " ").title(),
            props={"operation": operation},
        )
        if a is not None:
            self.connect_or_set(a, n, ("Vector", 0))
        if b is not None:
            self.connect_or_set(b, n, ("Vector", 1))
        if scale is not None:
            self.connect_or_set(scale, n, "Scale")
        return n

    def cmp(
        self,
        data_type: str,
        operation: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        a: Any = None,
        b: Any = None,
    ) -> bpy.types.Node:
        n = self.add(
            "FunctionNodeCompare",
            x=x,
            y=y,
            frame=frame,
            label=label or f"{operation} ({data_type})",
            props={"data_type": data_type, "operation": operation},
        )
        if a is not None:
            self.connect_or_set(a, n, "A")
        if b is not None:
            self.connect_or_set(b, n, "B")
        return n

    def mix(
        self,
        data_type: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        factor: Any = None,
        a: Any = None,
        b: Any = None,
        clamp_factor: bool = True,
    ) -> bpy.types.Node:
        n = self.add(
            "ShaderNodeMix",
            x=x,
            y=y,
            frame=frame,
            label=label or f"Mix ({data_type})",
            props={"data_type": data_type, "clamp_factor": clamp_factor},
        )
        if factor is not None:
            self.connect_or_set(factor, n, "Factor")
        if a is not None:
            self.connect_or_set(a, n, "A")
        if b is not None:
            self.connect_or_set(b, n, "B")
        return n

    def switch(
        self,
        input_type: str,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        cond: Any = None,
        false_val: Any = None,
        true_val: Any = None,
    ) -> bpy.types.Node:
        n = self.add(
            "GeometryNodeSwitch",
            x=x,
            y=y,
            frame=frame,
            label=label or f"Switch ({input_type})",
            props={"input_type": input_type},
        )
        if cond is not None:
            self.connect_or_set(cond, n, "Switch")
        if false_val is not None:
            self.connect_or_set(false_val, n, "False")
        if true_val is not None:
            self.connect_or_set(true_val, n, "True")
        return n

    def group(
        self,
        node_group: bpy.types.NodeTree,
        x: float,
        y: float,
        frame: Optional[bpy.types.NodeFrame] = None,
        label: str = "",
        inputs: Optional[Dict[SocketKey, Any]] = None,
    ) -> bpy.types.Node:
        n = self.add(
            "GeometryNodeGroup",
            x=x,
            y=y,
            frame=frame,
            label=label or node_group.name,
            props={"node_tree": node_group},
            width=240,
        )
        if inputs:
            for k, src in inputs.items():
                self.connect_or_set(src, n, k)
        return n


def set_modifier_input(mod: bpy.types.NodesModifier, socket_name: str, value: Any) -> None:
    """Set a Geometry Nodes modifier input using Blender 5.2's RNA modifier.properties.inputs API."""
    ng = mod.node_group
    target_item = None
    for item in ng.interface.items_tree:
        if getattr(item, "item_type", None) == "SOCKET" and item.in_out == "INPUT" and item.name == socket_name:
            target_item = item
            break
    if target_item is None:
        raise KeyError(f"Modifier input '{socket_name}' not found on '{ng.name}'")
    ident = target_item.identifier
    if hasattr(mod, "properties") and hasattr(mod.properties, "inputs") and hasattr(mod.properties.inputs, ident):
        prop = getattr(mod.properties.inputs, ident)
        prop.value = value
    else:
        mod[ident] = value
    if getattr(mod, "id_data", None) is not None:
        mod.id_data.update_tag()


def set_modifier_attribute(mod: bpy.types.NodesModifier, socket_name: str, attribute_name: str) -> None:
    """Bind a Geometry Nodes modifier input to a named attribute in Blender 5.2+."""
    ng = mod.node_group
    target_item = None
    for item in ng.interface.items_tree:
        if getattr(item, "item_type", None) == "SOCKET" and item.in_out == "INPUT" and item.name == socket_name:
            target_item = item
            break
    if target_item is None:
        raise KeyError(f"Modifier input '{socket_name}' not found on '{ng.name}'")
    ident = target_item.identifier
    prop = getattr(mod.properties.inputs, ident)
    prop.type = "ATTRIBUTE"
    prop.attribute_name = attribute_name


def get_modifier_input_path(mod: bpy.types.NodesModifier, socket_name: str) -> str:
    """Return the RNA data_path for keyframing a modifier input in Blender 5.2+."""
    ng = mod.node_group
    for item in ng.interface.items_tree:
        if getattr(item, "item_type", None) == "SOCKET" and item.in_out == "INPUT" and item.name == socket_name:
            return f'modifiers["{mod.name}"].properties.inputs.{item.identifier}.value'
    raise KeyError(f"Modifier input '{socket_name}' not found on '{ng.name}'")


def validate_tree(tree: bpy.types.NodeTree) -> Dict[str, Any]:
    """Validate that a node tree has no undefined nodes or broken/invalid links."""
    undefined = [n.name for n in tree.nodes if n.bl_idname == "NodeUndefined"]
    invalid_links = [
        (l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name)
        for l in tree.links
        if not l.is_valid
    ]
    if undefined or invalid_links:
        raise RuntimeError(
            f"Tree '{tree.name}' failed validation! undefined={undefined}, invalid_links={invalid_links}"
        )
    frames = [n.label or n.name for n in tree.nodes if n.bl_idname == "NodeFrame"]
    subgroups = sorted({n.node_tree.name for n in tree.nodes if n.bl_idname == "GeometryNodeGroup" and n.node_tree})
    return {
        "name": tree.name,
        "node_count": len(tree.nodes),
        "link_count": len(tree.links),
        "frames": frames,
        "subgroups": subgroups,
    }


def mark_as_asset(datablock, description: str = "", tags: Optional[List[str]] = None) -> None:
    """Mark a node group or material as a Blender Asset Browser item (APPEND-compatible)."""
    datablock.asset_mark()
    if description:
        datablock.asset_data.description = description
    if tags:
        existing = {t.name for t in datablock.asset_data.tags}
        for t in tags:
            if t not in existing:
                datablock.asset_data.tags.new(t)
