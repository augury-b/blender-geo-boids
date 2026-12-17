# Blender Geometry Nodes Boids (`blender-geo-boids`)

A progressive, thoroughly documented **Blender 5.2 LTS** Geometry Nodes flocking & shape-morphing framework (`22` modular `BOID_*` node groups). Birds flow naturally between free open-sky murmuration, live 3D region containment, solid 3D volumetric meshes, camera-perspective 3D SVG frustums, planar SVG logos (outline & filled), and B&W / continuous grayscale image textures.

![Example 06 Full Multi-Act Boids Choreography](docs/media/06_choreography_hero.png)

---

## Why This Repo Exists

Most Geometry Nodes boids demos hit two walls:
1. **$O(N^2)$ Repeat-Zone slowdowns:** Using a nested `Repeat Zone` stalls Blender past ~400 birds. Here, **zero-loop $O(N)$ staggered 3D spatial hashing** (`Accumulate Field`) paired with **$O(N \log N)$ multi-pass KD-tree separation** (`Index of Nearest`) pushes **`1,000` birds at `38.28 ms/frame` (`26.1 FPS`)** on CPU—faster than `200` birds in an exact `Repeat Zone` (`49.28 ms/frame`, `20.3 FPS`), and scales cleanly to `10,000` particles (`228.08 ms/frame`).
2. **Lifeless hard-lerp transitions & 2D cards:** Mixing point positions (`Mix(pos, target)`) wipes out turning curves and banking, while flat SVG cards collapse off-axis. Instead, **every behavior—flocking, solid 3D volumes, camera-perspective 3D SVGs, and image masks—outputs a pure steering acceleration vector**, keeping aerodynamic banking, 12-pose GPU wingbeats, and staggered depth ribbons intact throughout every transition.

---

## 7-Example Progressive Curriculum & Verified Results

All numbers below were measured automatically in headless **Blender 5.2.6 LTS** (`scripts/tests/verify_all.py`) and rendered via Cycles CPU:

| # | Chapter & Architecture | Core `BOID_*` Node Groups | Verified Results (`Ex 01`–`07`) |
|---|---|---|---|
| **00** | [Mental Model & Architecture](docs/00-mental-model-and-architecture.md) | 6-Color Frame Schema, Steering Loop & Asset Overview | Guides the unified Target / Region / Field architecture |
| **01** | [Simulation Zone Integrator](docs/01-particle-integrator.md) | `Init_Particles`, `Force_Wander`, `Force_Bounds`, `Integrate_Motion`, `Orient_And_Bank` | `600` birds strictly in `[4.00, 9.00] m/s`; `100.0%` inside soft sphere bounds; toggleable debug arrows |
| **02** | [Classic Boids & Spatial Hash](docs/02-classic-boids-spatial-hash.md) | `SpatialHash_ID`, `Force_Flock_Hash`, `Force_Separation`, `Force_Flock_Exact` | 6-neighbor alignment $\bar{\Phi}_{\text{local}}$ climbs `-0.007` $\to$ **`0.983`** (`1,500` birds) |
| **03** | [Regions & 3D Shapes](docs/03-regions-and-3d-shapes.md) | `Force_Region_Contain`, `Target_Mesh`, `Assign_Spatial_Targets`, `Force_Target_Arrive` | **`100.0%`** inside live Torus vortex (`f=95`); **`0.010 m`** mean distance on 3D Trefoil Knot (`f=150`, `2,000` birds) |
| **04** | [Arbitrary SVG Formations](docs/04-svg-vector-formations.md) | `Target_SVG_Curve` (+ uniform arc-length outline & XY-first Fill Curve) | Symmetric Chamfer **`0.052 m` / `0.051 m`** (Outline) & **`0.069 m` / `0.099 m`** (Filled), full `~11.8 m` span |
| **05** | [B&W & Grayscale Image Textures](docs/05-image-texture-bw-density.md) | `Target_Image_BW` (32k UV rejection sampling), `Force_Image_Gradient` | **`98.7%`** B&W on-mask (`105` star + `813` arc hits); halftone Pearson **`r = 0.985`**; live gradient luma **`0.879`** (`5.86×` canvas) |
| **06** | [Full Multi-Act Choreography](docs/06-choreography-and-rendering.md) | Blender 5.2 **Bundles**, `prev_mode` re-pairing, 12-pose GPU Flapping Instancer | `2,800` flapping birds across 5 acts: `6.98 m/s` flight $\to$ `99.8%` region $\to$ `0.069 m` SVG $\to$ `r = 0.981` gray $\to$ `7.79 m/s` release |
| **07** | [3D Volumes & Camera SVGs](docs/07-3d-volumetric-and-camera-svg.md) | `Target_Mesh_Volume`, `Target_SVG_Camera_3D`, `Pair_Targets_Spatial` | `2,600` flapping birds: **`100.0%`** inside Hopf Link (**`80.6%`** deep core); **`16.87 m`** 3D SVG cone @ **`0.029 / 0.053 m`** projected Chamfer |

Full socket-by-socket documentation for all **22 reusable node groups** lives in [`docs/reference-node-groups.md`](docs/reference-node-groups.md).

---

## Quickstart

### Option A — Audit on Mobile or Download Ready-to-Open `.blend` Files (Google Drive)

Per our clean **Projects vs. Research** split (`Antigravity Drive Cloud/02-projects/boid-research/`), `.blend` binaries stay `.gitignore`d out of Git and live cleanly alongside mobile-ready visual proof galleries (**Blender 5.2.6 LTS** required):

- **Mobile Audit Summary (Google Doc + inline contact sheets):** [Open `00-MOBILE-AUDIT-SUMMARY`](https://docs.google.com/document/d/1gn1ixFmZcGCyDnbzEYGeI_0WPt0A1MISLTkh9coWzfY/edit)
- **3D Research Brief (`03-research/3d-perspective-and-volumetric-boids/`):** [Open `00-RESEARCH-BRIEF`](https://docs.google.com/document/d/1mdjAludYpzRr5xeeh4nuEIt4IT7QBaBV_pICRtmqeyY/edit)
- **Project Root in Google Drive:** [Open `02-projects/boid-research/`](https://drive.google.com/drive/folders/1Z5wJCxsLF1Jg9A6LfbHFQYW9uJ797L2T)
- **Separate Visual Proof PNGs for Phone QA:** [`outputs/`](https://drive.google.com/drive/folders/1BwVC_oGQLDols1lBBuXH_fRRC0sGl7j6) ([`contact-sheets/`](https://drive.google.com/drive/folders/1NoZ_s3iqxMFWR3w7x9xmiyeNdSX1iyAI) · [`raw-frames/`](https://drive.google.com/drive/folders/1TQKmyWpUPZ1EudrHRV1Lgm6BvElMK_jJ))
- **Pre-Built `.blend` Files (`01`–`07` + `boids_library.blend`):** [Open `blends/`](https://drive.google.com/drive/folders/11K0lE2FPlyOLPzXh1uBLahyiPjq6fwc7)

To reuse the building blocks in your own scenes, point **Edit $\to$ Preferences $\to$ File Paths $\to$ Asset Libraries** at the folder containing `boids_library.blend`, open the **Asset Browser (`Shift + F1`)**, set import mode to **Append**, and drag any `BOID_*` node group directly into Geometry Nodes.

### Option B — Reconstruct, Verify & Sync to Drive From Scratch (Modular CLI)

Every `.blend`, asset file, shader, verification report, and Drive output can be regenerated and synced cleanly in-place:

```bash
# 1. Build boids_library.blend + Examples 01–07 into ./blend/
blender --background --python-exit-code 1 --python scripts/build_all.py

# 2. (Optional) Regenerate sample SVG / B&W / Grayscale demo textures into ./assets/
blender --background --python-exit-code 1 --python scripts/generate_assets.py

# 3. Run full numerical verification suite + Spatial Hash vs Repeat Zone benchmarks
blender --background --python-exit-code 1 --python scripts/tests/verify_all.py

# 4. (Optional) Re-render Cycles CPU proof images and stitch contact sheets into docs/media/
blender --background --python-exit-code 1 --python scripts/tests/render_proofs.py
python3 scripts/tests/stitch_contact_sheets.py

# 5. (Optional) Idempotently mirror outputs, blends, docs, and assets into Drive 02-projects/<slug>/
python3 scripts/tools/sync_drive_project.py \
  --kind project --slug boid-research \
  --sync-map outputs/contact-sheets=docs/media/*.png \
  --sync-map outputs/reports=scripts/tests/*.json \
  --sync-map blends=blend/*.blend \
  --sync-map docs=docs/*.md \
  --sync-map assets=assets/*
```

> **Tip:** To inspect any step visually as raw direction vectors rather than flapping meshes, select the host object (`Ex01`–`Ex07`), open the Modifier Properties panel, and toggle **`Show Debug Arrows` = `True`** (`Visuals & Debug` panel).

---

## Repository Layout & Drive Split Hygiene

```text
blender-geo-boids/
├── assets/                   # Minimal reproducible SVG & B&W / Grayscale PNG test inputs
├── blend/                    # .gitignore'd local build target (mirrored to Drive blends/)
├── docs/
│   ├── 00..07-*.md           # Progressive blog-post tutorials with math, Mermaid graphs & proofs
│   ├── reference-node-groups.md  # Auto-generated spec for all 22 BOID_* node groups
│   ├── RETROSPECTIVE.md      # Wins, eliminated friction & Blender 5.2 LTS playbook
│   └── media/                # Cycles CPU rendered contact sheets (mirrored to outputs/contact-sheets/)
├── scripts/
│   ├── build_all.py          # Master generator (boids_library.blend + 01..07 + reference docs)
│   ├── generate_assets.py    # Procedural test SVG + B&W mask + grayscale gradient generator
│   ├── examples/             # Modular Geometry Nodes tree builders (ex01..ex07)
│   ├── lib/groups/           # Reusable BOID_* node-group constructors (core, flocking, targets, visuals)
│   ├── tests/                # Numerical invariants (verify_all.py), benchmarks & Cycles renders
│   └── tools/
│       ├── sync_drive_project.py # Reusable idempotent 02-projects/ & 03-research/ Drive sync CLI
│       ├── export_docs_ref.py    # Auto-generates docs/reference-node-groups.md
│       └── probe_blender52_api.py
├── AGENTS.md                 # Cross-agent conventions, Blender 5.2 API caveats & frame colors
└── README.md
```

See [`docs/RETROSPECTIVE.md`](docs/RETROSPECTIVE.md) for the engineering retrospective and permanent workflow blueprint. Binary `.blend` artifacts (`blend/*.blend`, `*.blend1`) stay out of Git via [`.gitignore`](.gitignore) and live inside [`02-projects/boid-research/` on Google Drive](https://drive.google.com/drive/folders/1Z5wJCxsLF1Jg9A6LfbHFQYW9uJ797L2T) with separated mobile-auditable `outputs/` PNG folders, keeping GitHub strictly for source code, docs, demo assets, and proof strips.
