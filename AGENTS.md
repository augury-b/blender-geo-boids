# AGENTS.md — `blender-geo-boids`

Conventions and commands for maintaining, rebuilding, testing, and documenting this Blender 5.2 LTS Geometry Nodes Boids project.

## Repository Layout & Binary Policy

- **Code & Docs in Git:** `scripts/`, `assets/`, `docs/`, `README.md`, `AGENTS.md`.
- **Binaries Excluded from Git:** `blend/*.blend` files are listed in `.gitignore` and hosted on Google Drive (`Antigravity Drive Cloud/01-youtube/augury-blender/blender-geo-boids/`). Regenerate all 7 `.blend` files locally at any time with one command.

## Target Blender Version & API Rules

- **Target Version:** **Blender 5.2 LTS** (`5.2.6` verified headless).
- **Modifier Inputs (5.2+ RNA API):** Never use legacy dictionary keys like `mod["Socket_2"]`. Always use `set_modifier_input(mod, socket_name, value)` in [`scripts/lib/node_layout.py`](scripts/lib/node_layout.py), which writes `getattr(mod.properties.inputs, ident).value` and calls `mod.id_data.update_tag()`.
- **Dynamic & Menu Sockets:** Set node properties (`data_type`, `operation`, `mode`, `domain`) **before** resolving sockets. Match enabled sockets only (`resolve_socket`). Menu inputs on nodes like `GeometryNodeFillCurve` and `GeometryNodeResampleCurve` are input sockets (`Mode`, `Fill Rule`).
- **SVG Curve Gotchas:** Always set `obj.data.fill_mode = "NONE"` after `bpy.ops.import_curve.svg` (so Geometry Nodes receives Curves instead of pre-triangulated Meshes) and pass `Use Radius = False` to `GeometryNodeBoundBox` (so 1m default curve point radii do not shrink tiny SVG imports).
- **Color-Coded Frames:** Every node tree uses the `FRAME_COLORS` palette in [`scripts/lib/node_layout.py`](scripts/lib/node_layout.py):
  - Slate Blue: Inputs & State (`inputs`)
  - Warm Amber: Flocking Forces (`flock`)
  - Teal: Spatial Targets & Fields (`targets`)
  - Purple: Steering Mixer & Transitions (`mixer`)
  - Emerald: Physics Integration (`physics`)
  - Coral: Instancing, Banking & Debug (`visuals`)

## Reproducible Commands

```bash
# 1. Regenerate procedural SVG and PNG test assets
python3 scripts/generate_assets.py

# 2. Rebuild boids_library.blend, Examples 01-06, and docs/reference-node-groups.md
blender --background --python-exit-code 1 --python scripts/build_all.py

# 3. Run full numerical verification suite + N=100..10000 benchmarks
blender --background --python-exit-code 1 --python scripts/tests/verify_all.py

# 4. Render Cycles CPU proof frames and stitch labeled contact sheets
blender --background --python-exit-code 1 --python scripts/tests/render_proofs.py
python3 scripts/tests/stitch_contact_sheets.py
```
