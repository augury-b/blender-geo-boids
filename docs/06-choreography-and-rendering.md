# Chapter 06 — Full Choreography, Blender 5.2 Bundles & Flapping Birds

> **Open `.blend`:** `06_full_choreography_showcase.blend` & `boids_library.blend` · **Top-Level Tree:** `GN_06_Full_Choreography_Showcase`  
> **Key Abstractions:** `NodeCombineBundle` / `NodeSeparateBundle` (Blender 5.2) · `BOID_Bird_Flap_Poses` (12-Pose GPU Instancer) · `MAT_Boid_Stylized`

![Example 06 Choreography Hero](media/06_choreography_hero.png)

## 1. Intuition: Composing Everything Without Noodle Spaghetti

Once a node tree carries eight kinematic knobs alongside region meshes, SVG collections, and grayscale image targets, wiring individual cables into and out of the Simulation Zone turns unreadable. Example 06 uses three production abstractions so the master showcase stays clean, fast, and reusable:

1. **Blender 5.2 Bundles (`Combine Bundle` / `Separate Bundle`):** All eight kinematic & flocking parameters (`Min Speed`, `Max Speed`, `Max Force`, `Drag`, `Cohesion`, `Alignment`, `Separation`, `Wander`) pack into a single teal-framed `SimParams` Bundle socket and unpack cleanly inside the Physics & Flocking frames.
2. **Mode-Switch Re-Pairing (`prev_mode != Active Mode`):** Tracking `prev_mode` as an integer Simulation Zone state item lets `BOID_Assign_Spatial_Targets` trigger a fresh 1-frame spatial sort whenever `Active Mode` enters `>= 2` **or switches from SVG (`2`) directly to Grayscale (`3`)**—preventing crossing chaos between consecutive formations.
3. **12-Pose GPU-Instanced Wingbeats (`BOID_Bird_Flap_Poses`):** Instead of deforming `2,800 × 20` vertices per frame inside Geometry Nodes, `ensure_bird_flap_collection` builds 12 pre-animated aerodynamic bird meshes spanning one full wingbeat cycle $[0, 2\pi)$ (elbow leads, outer wingtip lags by `0.6 rad`). `BOID_Instance_Birds` maps each bird's continuous `flap_phase` to integer `Instance Index` $\in [0, 11]$ on `Instance on Points (Pick Instance = True)`, keeping evaluation 100% pure GPU instancing.

## 2. Multi-Act Timeline Architecture (240 Frames @ 24 FPS)

```mermaid
flowchart LR
    A1["Act 1 (f=1..41): Mode 0 Free Sky Murmuration"] --> A2["Act 2 (f=42..103): Mode 1 Torus Region Vortex"]
    A2 -->|"One-Shot Spatial Sort (f=104)"| A3["Act 3 (f=104..159): Mode 2 SVG Crest Formation"]
    A3 -->|"Re-Sort on Mode Change (f=160)"| A4["Act 4 (f=160..219): Mode 3 Grayscale Halftone"]
    A4 --> A5["Act 5 (f=220..240): Mode 0 Open-Sky Release"]
```

## 3. Shader Data Bridge (`MAT_Boid_Stylized`)

Because `Instance on Points` preserves point attributes onto instance domains automatically, `MAT_Boid_Stylized` reads three live attributes via `ShaderNodeAttribute (Type = Instancer)`:

| Attribute | Source | Visual Effect in Shader |
|---|---|---|
| `boid_speed_norm` | `BOID_Integrate_Motion` | Shifts free-flight feathers from deep teal-cyan to crisp icy white during bursts |
| `boid_state_weight` | `BOID_Instance_Birds` | Smoothly transitions birds from cool sky-cyan (`0.0`) to warm amber-gold (`1.0`) as they enter regions/targets |
| `boid_luma` | `BOID_Force_Target_Arrive` / `Gradient` | Modulates brightness and emission (`0.75 .. 2.15`) so grayscale halftone tonal shadows stay readable in 3D |

## 4. Using `boids_library.blend` as a Blender 5.2+ Asset Library

All 20 `BOID_*` node groups, `MAT_Boid_Stylized`, `MAT_Boid_DebugArrow`, `BOID_Dart_Asset`, and the 12-pose `BOID_Bird_Flap_Poses` collection are packaged and asset-marked (`APPEND`-friendly) inside `boids_library.blend`:

1. Place `boids_library.blend` in a folder registered under **Edit $\to$ Preferences $\to$ File Paths $\to$ Asset Libraries**.
2. Open the Asset Browser (`Shift + F1`), set import method to **Append** (or **Follow Preferences**), and drag any `BOID_*` building block straight into your own Geometry Nodes tree.

## 5. End-to-End Verification (`Ex 06`, `2,800` Flapping Birds)

- **Act 1 (`f=35` Free Flight):** `mean_speed = 6.98 m/s`
- **Act 2 (`f=90` Torus Region):** **`99.8%`** inside region volume (`<= 0.65 m` margin)
- **Act 3 (`f=150` SVG Crest):** Symmetric Chamfer error **`0.069 m` / `0.094 m`**
- **Act 4 (`f=210` Grayscale Portrait):** Density–Luminance Pearson **`r = 0.981`**
- **Act 5 (`f=240` Scatter Release):** `mean_speed = 7.79 m/s`, `2,800` active instances

---

**Next:** [Chapter 07 — True 3D Volumetric Sampling & Camera-Perspective SVGs](07-3d-volumetric-and-camera-svg.md) · **Reference:** [Node Group Socket Reference](reference-node-groups.md)
