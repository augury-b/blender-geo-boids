"""Auto-extract socket signatures, defaults, frames, and dependencies from built BOID_* node groups into Markdown."""

import json
from pathlib import Path
import bpy


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCS_REF = REPO_ROOT / "docs" / "reference-node-groups.md"
MANIFEST_JSON = REPO_ROOT / "scripts" / "tools" / "node_groups_manifest.json"


def _fmt_default(sock) -> str:
    if not hasattr(sock, "default_value"):
        return "—"
    val = sock.default_value
    if val is None:
        return "None"
    try:
        if hasattr(val, "__len__") and not isinstance(val, str):
            return "(" + ", ".join(f"{float(x):.2f}" for x in val) + ")"
        if isinstance(val, float):
            return f"{val:.3g}"
        return str(val)
    except Exception:
        return str(val)


def export_reference_docs() -> None:
    DOCS_REF.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_JSON.parent.mkdir(parents=True, exist_ok=True)

    boid_trees = sorted(
        [ng for ng in bpy.data.node_groups if ng.name.startswith("BOID_") and ng.bl_idname == "GeometryNodeTree"],
        key=lambda t: t.name,
    )
    example_trees = sorted(
        [ng for ng in bpy.data.node_groups if ng.name.startswith("GN_0") and ng.bl_idname == "GeometryNodeTree"],
        key=lambda t: t.name,
    )

    manifest = {"blender_version": bpy.app.version_string, "groups": [], "examples": []}
    lines = [
        "# Reference: `BOID_*` Node Groups & Example Interfaces",
        "",
        f"> Auto-generated directly from Blender **{bpy.app.version_string}** node trees by `scripts/tools/export_docs_ref.py`.",
        "",
        "## Reusable Node Groups (`boids_library.blend`)",
        "",
    ]

    for tree in boid_trees:
        desc = getattr(tree.asset_data, "description", "") if tree.asset_data else ""
        frames = [n.label or n.name for n in tree.nodes if n.bl_idname == "NodeFrame"]
        deps = sorted({n.node_tree.name for n in tree.nodes if n.bl_idname == "GeometryNodeGroup" and n.node_tree})
        inputs = []
        outputs = []
        for item in tree.interface.items_tree:
            if getattr(item, "item_type", None) != "SOCKET":
                continue
            entry = {
                "name": item.name,
                "socket_type": item.socket_type.replace("NodeSocket", ""),
                "default": _fmt_default(item),
                "description": item.description or "",
            }
            if item.in_out == "INPUT":
                inputs.append(entry)
            else:
                outputs.append(entry)

        manifest["groups"].append(
            {
                "name": tree.name,
                "description": desc,
                "node_count": len(tree.nodes),
                "link_count": len(tree.links),
                "frames": frames,
                "dependencies": deps,
                "inputs": inputs,
                "outputs": outputs,
            }
        )

        lines.append(f"### `{tree.name}`")
        if desc:
            lines.append(f"{desc}")
        lines.append("")
        lines.append(
            f"- **Nodes / Links:** `{len(tree.nodes)}` nodes, `{len(tree.links)}` links  "
        )
        lines.append(f"- **Frames:** {', '.join(f'`{f}`' for f in frames) if frames else '—'}  ")
        lines.append(f"- **Sub-groups:** {', '.join(f'`{d}`' for d in deps) if deps else 'None'}")
        lines.append("")
        if inputs:
            lines.append("| Input Socket | Type | Default | Notes |")
            lines.append("|---|---|---|---|")
            for inp in inputs:
                lines.append(f"| `{inp['name']}` | `{inp['socket_type']}` | `{inp['default']}` | {inp['description'] or '—'} |")
            lines.append("")
        if outputs:
            lines.append("| Output Socket | Type |")
            lines.append("|---|---|")
            for out in outputs:
                lines.append(f"| `{out['name']}` | `{out['socket_type']}` |")
            lines.append("")

    if example_trees:
        lines.append("## Example Modifier Trees")
        lines.append("")
        for tree in example_trees:
            frames = [n.label or n.name for n in tree.nodes if n.bl_idname == "NodeFrame"]
            deps = sorted({n.node_tree.name for n in tree.nodes if n.bl_idname == "GeometryNodeGroup" and n.node_tree})
            manifest["examples"].append(
                {
                    "name": tree.name,
                    "node_count": len(tree.nodes),
                    "link_count": len(tree.links),
                    "frames": frames,
                    "dependencies": deps,
                }
            )
            lines.append(f"- **`{tree.name}`**: `{len(tree.nodes)}` top-level nodes, frames: {', '.join(f'`{f}`' for f in frames)}, uses: {', '.join(f'`{d}`' for d in deps)}")
        lines.append("")

    DOCS_REF.write_text("\n".join(lines), encoding="utf-8")
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Exported reference docs to {DOCS_REF} ({len(boid_trees)} BOID groups)")
