# Chapter 00 — Mental Model & Architecture

> **Target Version:** Blender **5.2 LTS** (`5.2.6 LTS` verified) · **Asset Pack:** [`boids_library.blend`](https://drive.google.com/file/d/15QI2XMdnyZw2tFPsC3dqauGmYZGg3RjL/view) (`22` `BOID_*` Node Groups + Materials + 12-Pose Bird Library)  
> **Drive Project (`02-projects/boid-research/`):** [Project Folder](https://drive.google.com/drive/folders/1Z5wJCxsLF1Jg9A6LfbHFQYW9uJ797L2T) · [Mobile Audit Summary Doc](https://docs.google.com/document/d/1gn1ixFmZcGCyDnbzEYGeI_0WPt0A1MISLTkh9coWzfY/edit) · [3D Research Brief](https://docs.google.com/document/d/1mdjAludYpzRr5xeeh4nuEIt4IT7QBaBV_pICRtmqeyY/edit) · [Mobile PNG Outputs](https://drive.google.com/drive/folders/1BwVC_oGQLDols1lBBuXH_fRRC0sGl7j6) · [Pre-Built `.blend` Folder](https://drive.google.com/drive/folders/11K0lE2FPlyOLPzXh1uBLahyiPjq6fwc7)

This series builds a complete, readable **Geometry Nodes Boids** simulation framework in Blender 5.2 from first principles. Rather than hiding behavior inside tangled "mega-graphs" or hard-lerping particle positions into static shapes, every example shares one unified **steering-force loop** and one **Target/Field abstraction**.

---

## 1. The Steering-Force Loop

Every particle in the `Simulation Zone` maintains live velocity and acceleration vectors and never teleports onto a shape. Instead, every rule—whether flocking, wandering, staying inside a 3D Torus volume, or landing on an imported SVG crest—outputs an **acceleration (steering force) vector $\mathbf{F}_k$**:

```mermaid
flowchart LR
    F1["Flocking Forces\n(Cohesion, Align, Sep)"] --> MIX["Weighted Force Mixer"]
    F2["Environment Forces\n(Wander, Soft Bounds)"] --> MIX
    F3["Spatial Target / Field\n(Region Contain, Arrive, Img Gradient)"] --> MIX
    MIX -->|"Total F"| CLAMP["Clamp Force <= MaxForce\nSemi-Implicit Euler + Drag"]
    CLAMP -->|"v_next, p_next, accel_smooth"| BANK["Quaternion Bank & Flap\n(Instancer + Shader State)"]
    BANK -->|"Next Simulation Tick"| F1
```

Why this matters artistically:
1. **Free flight and shape morphs never collide:** Transitioning between murmuration, a glowing 3D Torus vortex, an SVG logo, and a grayscale portrait halftone is just crossfading force weights (`Target Weight`, `Region Weight`, `State Blend`) and fading local flocking down near arrival (`1 - 0.92 * w_i`).
2. **Aerodynamic banking emerges automatically:** Because `BOID_Integrate_Motion` exponential-smooths turning acceleration (`accel_smooth`), birds tilt crisply into tight turns and level out flat as they perch onto shapes.

---

## 2. Color-Coded Node Frame Schema

Every example (`.blend` `01` through `06`) and reusable `BOID_*` group follows the exact six-color frame convention defined in [`scripts/lib/node_layout.py`](../scripts/lib/node_layout.py) so you can orient anywhere in seconds:

| Frame Role | Frame Color | RGB (`node_layout.py`) | What Lives Inside |
|---|---|---|---|
| **1. Inputs & State** | **Slate Blue** | `(0.18, 0.28, 0.42)` | `Group Input`, `Scene Time`, particle spawn (`BOID_Init_Particles`), `Simulation Input` state setup, Blender 5.2 `Combine Bundle` |
| **2. Flocking Forces** | **Warm Amber** | `(0.48, 0.34, 0.14)` | Staggered `BOID_SpatialHash_ID`, `BOID_Force_Flock_Hash` (`Accumulate Field`), KD-Tree `BOID_Force_Separation`, `BOID_Force_Flock_Exact`, `BOID_Force_Wander`, `BOID_Force_Bounds` |
| **3. Targets & Fields** | **Teal** | `(0.13, 0.38, 0.38)` | Precomputed target point clouds (`Mesh`, `SVG`, `B&W/Grayscale Image`), one-shot spatial pairing (`BOID_Assign_Spatial_Targets`), `BOID_Force_Region_Contain`, `BOID_Force_Target_Arrive`, `BOID_Force_Image_Gradient` |
| **4. Steering Mixer** | **Purple** | `(0.34, 0.20, 0.44)` | Mode switches, crossfade multipliers (`flock_fade`, `sep_fade`), summing all steering vectors into `Total Steering Force` |
| **5. Integration & Physics** | **Emerald** | `(0.15, 0.38, 0.24)` | `Simulation Output`, `BOID_Integrate_Motion` (clamped semi-implicit Euler, drag, speed clamping, wingbeat clock), `Store Named Attribute` |
| **6. Visuals & Debug** | **Coral** | `(0.46, 0.20, 0.26)` | `BOID_Orient_And_Bank`, `BOID_Instance_Birds` (12-pose GPU flapping instances + aerodynamic dart), `BOID_Debug_Force_Arrows`, `Group Output` |

---

## 3. Unified Target & Field Abstraction

Every shape-driving method in this repo cleanly separates into **three patterns** inside the Teal frame:

```mermaid
flowchart TB
    subgraph PointClouds["Pattern A — Point-Cloud Converters -> Arrive Steering"]
        M["3D Mesh Surface\n(BOID_Target_Mesh)"] --> PT["Unified Target Point Cloud\n(+ target_luma, Spatially Sorted)"]
        MV["Solid 3D Volume\n(BOID_Target_Mesh_Volume\nMesh to VDB Volume)"] --> PT
        S["Planar .svg Curve\n(BOID_Target_SVG_Curve\nOutline or Filled)"] --> PT
        SC["Camera-Perspective .svg\n(BOID_Target_SVG_Camera_3D\nRay-Locked 3D Cone)"] --> PT
        I["B&W / Grayscale Image\n(BOID_Target_Image_BW\nUV Rejection Sampling)"] --> PT
        PT --> ARR["BOID_Force_Target_Arrive\n(Proportional Index Stride + Staggered Wave)"]
    end

    subgraph VolField["Pattern B — Signed-Distance Volume -> Alive Flight"]
        RM["Closed Region Mesh"] --> CON["BOID_Force_Region_Contain\n(Interior Zero Pull + Wall Push + Vortex Swirl)"]
    end

    subgraph ImgField["Pattern C — Continuous Image Field -> Active Swarm"]
        IMG["Grayscale Texture"] --> GRAD["BOID_Force_Image_Gradient\n(2-Scale Finite-Diff Uphill + Y Plane Spring)"]
    end

    ARR --> MIX["Purple: Steering Mixer"]
    CON --> MIX
    GRAD --> MIX
```

- **Pattern A (Static/Sculpted Formations):** Shapes are sampled upstream (`BOID_Target_*`), stored with `target_luma`, and spatially sorted once before entering the Simulation Zone (`BOID_Pair_Targets_Spatial`). When an act switches, `BOID_Assign_Spatial_Targets` runs a one-frame sort on boid positions so left-side birds match left-side targets without mid-air spaghetti crossings.
- **Pattern B (Region Containment):** Zero target points needed—`Geometry Proximity` + `Sample Nearest Surface` evaluates signed distance $s(\mathbf{p}) = (\mathbf{p} - \mathbf{q}) \cdot \hat{\mathbf{n}}$ live every tick so birds keep flocking organically inside any closed manifold volume.
- **Pattern C (Live Gradient Flight):** No fixed perches—each boid maps `(x, z)` into UV space and samples two-scale finite differences $\nabla L(u,v)$ so birds patrol bright tonal zones in continuous motion.

---

## 4. Download Pre-Built `.blend` Files & Audit Outputs (Google Drive)

Git keeps this repository lean (only scripts, demo assets, contact sheets, and Markdown documentation). Pre-compiled `.blend` binaries and full-resolution visual proof outputs live cleanly separated inside the modular project workspace **`Antigravity Drive Cloud/02-projects/boid-research/`**:

- **Project Root:** [`02-projects/boid-research/` on Google Drive](https://drive.google.com/drive/folders/1Z5wJCxsLF1Jg9A6LfbHFQYW9uJ797L2T)
- **Mobile Audit Summary Doc:** [`00-MOBILE-AUDIT-SUMMARY`](https://docs.google.com/document/d/1gn1ixFmZcGCyDnbzEYGeI_0WPt0A1MISLTkh9coWzfY/edit)
- **Separated Visual Proof Outputs:** [`outputs/`](https://drive.google.com/drive/folders/1BwVC_oGQLDols1lBBuXH_fRRC0sGl7j6) ([`contact-sheets/`](https://drive.google.com/drive/folders/1NoZ_s3iqxMFWR3w7x9xmiyeNdSX1iyAI) · [`raw-frames/`](https://drive.google.com/drive/folders/1TQKmyWpUPZ1EudrHRV1Lgm6BvElMK_jJ) · [`reports/`](https://drive.google.com/drive/folders/1SWUlQjx9WykBt8BUnKq1QOFL74yNUzsP))
- **Pre-Built Blends Folder:** [`blends/`](https://drive.google.com/drive/folders/11K0lE2FPlyOLPzXh1uBLahyiPjq6fwc7)

| File | Role | Link |
|---|---|---|
| **`boids_library.blend`** | Blender 5.2+ Asset Library (`22` `BOID_*` groups, shaders, 12 bird poses) | [Download / Open](https://drive.google.com/file/d/15QI2XMdnyZw2tFPsC3dqauGmYZGg3RjL/view) |
| **`01_point_integrator.blend`** | Chapter 01 — Semi-implicit Euler physics, curl wander, soft bounds, bank | [Download / Open](https://drive.google.com/file/d/12i1AViwhYhBlNOnrJ0ouytxM5vq39ayS/view) |
| **`02_classic_boids_core.blend`** | Chapter 02 — $O(N)$ Staggered Spatial Hash vs $O(N^2)$ Repeat Zone | [Download / Open](https://drive.google.com/file/d/15huiRgVSwSQx9LI1CtoE0uz9qD4M0eir/view) |
| **`03_regions_and_3d_shapes.blend`** | Chapter 03 — Torus volume containment & 3D Trefoil Knot converge | [Download / Open](https://drive.google.com/file/d/1VuWkXDJz10WADz2u9Fhe0osfWsTXoxg3/view) |
| **`04_svg_logo_formations.blend`** | Chapter 04 — SVG curve normalization (Outline vs Filled Silhouette) | [Download / Open](https://drive.google.com/file/d/1VqfAJCmaT6c6n0XIMgk89NDqguUD8olZ/view) |
| **`05_image_texture_bw_density.blend`** | Chapter 05 — Hard B&W mask, halftone portrait, live gradient swarm | [Download / Open](https://drive.google.com/file/d/1KMNiPGgZ-K8Kv0b2JU67LFxvAubvcJtx/view) |
| **`06_full_choreography_showcase.blend`** | Chapter 06 — Full 240-frame multi-act choreography + Blender 5.2 Bundles | [Download / Open](https://drive.google.com/file/d/1EaTf2Y4XF67czdR0ULd9YRpwakv7D5Jn/view) |
| **`07_3d_volumetric_and_camera_svg.blend`** | Chapter 07 — Solid 3D Hopf Link volume & Camera-Perspective 3D SVG frustum | [Download / Open](https://drive.google.com/file/d/1gBf5noFiziPzxGlyL_85fYlDcMZPtTS_/view) |

> Prefer generating every `.blend` locally or mirroring new renders to Drive? Run `blender --background --python scripts/build_all.py` followed by `python3 scripts/tools/sync_drive_project.py --kind project --slug boid-research ...`.

---

Next: [Chapter 01 — The Simulation Zone Particle Integrator](01-particle-integrator.md)
