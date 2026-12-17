"""Modular Geometry Nodes group builders (BOID_*) for the Blender Geo Boids project."""

from .gn_core import build_core_groups
from .gn_flocking import build_flocking_groups
from .gn_targets import build_target_groups
from .gn_visuals import build_visual_groups


def build_all_groups(mark_assets: bool = False) -> dict:
    """Create (or rebuild) every reusable BOID_* node group in bpy.data.node_groups."""
    groups = {}
    groups.update(build_core_groups(mark_assets=mark_assets))
    groups.update(build_flocking_groups(groups, mark_assets=mark_assets))
    groups.update(build_target_groups(groups, mark_assets=mark_assets))
    groups.update(build_visual_groups(groups, mark_assets=mark_assets))
    return groups
