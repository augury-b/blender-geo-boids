# Project Retrospective — Blender Geometry Nodes Boids (`boid-research`)

> **Repo:** [`augury-b/blender-geo-boids`](https://github.com/augury-b/blender-geo-boids) · **Drive Project:** [`02-projects/boid-research/`](https://drive.google.com/drive/folders/1Z5wJCxsLF1Jg9A6LfbHFQYW9uJ797L2T) · **Mobile Audit:** [`00-MOBILE-AUDIT-SUMMARY`](https://docs.google.com/document/d/1gn1ixFmZcGCyDnbzEYGeI_0WPt0A1MISLTkh9coWzfY/edit)  
> **Target Engine:** Blender **5.2.6 LTS** · **Date:** `2026-12-17`

This retrospective documents what worked cleanly, what caused avoidable rework, the exact technical pitfalls uncovered inside Blender 5.2 LTS and our Workspace CLIs, and the permanent system upgrades shipped so every future project and research track hits this clean modular structure on **Pass #1**.

---

## 1. What Worked Exceptionally Well

1. **Upfront API Probing (`scripts/tools/probe_blender52_api.py`):** Probing Blender 5.2.6 LTS headless before writing node builders surfaced breaking RNA changes immediately (`mod.properties.inputs.<ident>.value` instead of `mod["Socket_2"]`, menu sockets on `FillCurve`/`ResampleCurve`, and 5.2 Bundle/Channelbag paths), preventing hours of trial-and-error debugging.
2. **Socket-Safe Frame Architecture (`NodeBuilder` + `validate_tree`):** Wrapping all node creation behind named frame roles (`FRAME_COLORS` in [`scripts/lib/node_layout.py`](../scripts/lib/node_layout.py)) and enforcing `validate_tree` caught invalid links and dynamic socket ordering bugs automatically across all `20` `BOID_*` groups and all `7` `.blend` scenes.
3. **Numerical Assertion Suite (`scripts/tests/verify_all.py`):** Automated assertions caught five subtle physics/geometry failures before visual rendering even started:
   - `bpy.ops.import_curve.svg` defaulting `curve.fill_mode = 'BOTH'` (pre-converting Curves to Meshes).
   - `Bounding Box` reading 1 m default curve point radii (`Use Radius = False` fixed 58× shrinkage).
   - `target_luma` losing field evaluation context across `Sample Index`.
   - `TargetIdx % N_targets` starving target points whenever `N_targets > BoidCount` (fixed via proportional index stride).
   - Ex 03 Torus region containment dipping to `87.0%` under low `Max Force` headroom (`Max Force 32 → 42`, `Contain Strength 30 → 36` restored `100.0%` containment and `0.010 m` Trefoil Knot error).
4. **Visual QA via Cycles Contact Sheets (`view_file`):** Inspecting rendered contact sheets directly surfaced aesthetic issues metrics alone missed (e.g., tight camera cropping on Ex 02/03/04 and Cohesion clumping in Ex 02/03) before publishing.
5. **In-Place Drive Folder Migration (`gdrive mutate mv` + `rename`):** Moving the existing `blender-geo-boids/` folder directly into `02-projects/boid-research/blends/` preserved every `.blend` file ID (`11K0lE2FPlyOLPzXh1uBLahyiPjq6fwc7` and all 7 children) with zero re-uploads and zero orphan folders.

---

## 2. Friction & Rework We Eliminated for Next Time

| Friction Observed on Pass #1 | Root Cause | Fix Codified for Future Sessions |
|---|---|---|
| Blends initially landed inside `01-youtube/augury-blender/blender-geo-boids/` | No dedicated top-level `02-projects/` or `03-research/` pillar existed yet in Drive | Split Drive cleanly into `01-youtube/`, `02-projects/<slug>/` (`_PROJECT_TEMPLATE/`), and `03-research/<topic>/` (`_RESEARCH_TEMPLATE/`) |
| First Pass lacked separated mobile PNG folders & summary Doc | Uploaded only `.blend` files; contact sheets lived only in Git | Mandatory `outputs/contact-sheets/`, `outputs/raw-frames/`, `outputs/reports/` + inline `00-MOBILE-AUDIT-SUMMARY` Google Doc |
| Committed `README.md` twice before finalizing Drive URLs | Pushed GitHub before running Drive sync & mobile doc creation | Strict Pass-#1 order: **Probe → Build → Verify & Render QA → Sync Drive & Mobile Audit Doc → Commit Repo with Final URLs** |
| `gdocs readonly export --format png` failed (`pdftoppm` missing) | Cloud VM does not have `poppler-utils` installed | Verify Google Docs visually via `gdocs readonly export --format pdf` + native `view_file` PDF page rendering |
| `gdrive mkdir --json` emitted text `(ID: ...)` instead of JSON | Current `gdrive` CLI version prints plain text for `mkdir` | Parse both JSON and `(ID: <id>)` regex in repeatable [`scripts/tools/sync_drive_project.py`](sync_drive_project.py) (`90-tooling/drive_project_sync.py`) |

---

## 3. Hard-Won Blender 5.2 LTS & Geometry Nodes Playbook

| Domain | Rule / Trap | Verified Solution |
|---|---|---|
| **Modifier Inputs** | `mod["Socket_2"]` removed in 5.2+ | Write `getattr(mod.properties.inputs, ident).value = val` and call `mod.id_data.update_tag()` |
| **Integer Keyframes** | Animated integer sockets interpolate linearly and flicker | Set `kp.interpolation = "CONSTANT"` under `action.layers -> strips -> channelbags -> fcurves` |
| **Dynamic / Menu Sockets** | `Fill Curve` & `Resample Curve` fail silently if socket order is wrong | Set node properties (`data_type`, `mode`, `domain`) BEFORE linking; bind `Mode` / `Fill Rule` via menu input sockets; bind `Switch` output `"Output"` |
| **Evaluation Lifecycle** | `ev.evaluated_geometry()` wrapper gets GC'd if not bound; `SimZone` needs warm-up | Hold `eg = ev.evaluated_geometry()` in a local variable; step `scene.frame_set(0..N)` sequentially |
| **SVG Normalization** | SVGs import tiny (`~0.035 m`), off-origin, filled, and with `1 m` point radius | Set `obj.data.fill_mode = "NONE"`, pass `Use Radius = False` to `BoundBox`, run `Fill Curve` in XY **before** rotating `+90° X` upright |
| **Target Pairing** | `TargetIdx % N_targets` misses shapes when `N_targets > N_boids` | Sort spatially once on act entry + sample with `floor(idx / BoidCount * N_targets) % N_targets` |
| **Torus Region Packing** | Tight containment fights low `Max Force` caps when swirling + separating | Keep `Separation Radius` tight (`~0.74–0.78`), `Margin >= 0.70`, `Contain Strength >= 36`, and `Max Force >= 42` |

---

## 4. Permanent System Upgrades Shipped

To guarantee future projects and research tracks open cleanly with zero structural rework:

1. **New Custom Skill — `modular-project-blueprint`:** Encodes the exact `02-projects/` vs `03-research/` routing rules, Pass-#1 execution order (Drive sync before final Git push), 6-color node framing, Blender 5.2 checklist, and mobile-audit output requirements.
2. **Updated Custom Skill — `project-memory-handoff`:** Enforces separate `02-projects/<slug>/outputs/` PNG galleries, `00-MOBILE-AUDIT-SUMMARY` audit docs, `drive_project_sync.py` reuse, PDF-based visual Doc verification, and Granular Safe Mode updates on `00-PROJECT-HANDOFF-AND-STATUS`.
3. **Reusable Scaffolder CLI — `90-tooling/drive_project_sync.py` (`scripts/tools/sync_drive_project.py`):** Deterministic 1-command idempotent creator/updater for `02-projects/<slug>/` and `03-research/<topic>/` trees.
4. **Canonical Templates & Rules:** Added `02-projects/_PROJECT_TEMPLATE/README.md`, `03-research/_RESEARCH_TEMPLATE/README.md`, and updated `90-tooling/AGENTS.md` + `00-PROJECT-HANDOFF-AND-STATUS`.
