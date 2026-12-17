# Chapter 07 — True 3D Volumetric Sampling & Camera-Perspective Anamorphic SVGs

> **Scene File:** [`07_3d_volumetric_and_camera_svg.blend`](https://drive.google.com/file/d/1gBf5noFiziPzxGlyL_85fYlDcMZPtTS_/view) · **Research Track:** [`00-RESEARCH-BRIEF`](https://docs.google.com/document/d/1mdjAludYpzRr5xeeh4nuEIt4IT7QBaBV_pICRtmqeyY/edit)  
> **Previous:** [Chapter 06 — Full Choreography, Blender 5.2 Bundles & Flapping Birds](06-choreography-and-rendering.md) · **Reference:** [All 22 Node Groups](reference-node-groups.md)

![Example 07 — True 3D Solid Volume & Camera-Perspective Anamorphic SVG](media/07_3d_volumetric_and_camera_svg.png)

## Why 2D Target Cards Break Under 3D Camera Motion

In Chapters 03–06, two architectural bottlenecks kept flocking targets flatter than true 3D cinema shots require:

1. **Hollow Surface Shells (`Distribute Points on Faces`):** Even when targeting a sculpted 3D mesh (Chapter 03's Trefoil Knot), surface distribution places every particle strictly on triangle faces ($0\%$ deep interior fill). Any camera fly-through reveals a hollow wireframe shell.
2. **Flat `Y = 0` SVG Cards:** Chapter 04 imports SVG geometry and lays samples onto a thin plane with minor local depth jitter. If a secondary camera pans off-axis, the silhouette collapses into a razor-thin cardboard card—while naive world-space Z-jitter blurs the silhouette in the Hero Camera because perspective magnification scales inversely with distance ($\frac{1}{z}$).

Chapter 07 solves both problems cleanly inside our modular architecture by adding two dedicated `BOID_*` target generators—[**`BOID_Target_Mesh_Volume`**](reference-node-groups.md) and [**`BOID_Target_SVG_Camera_3D`**](reference-node-groups.md)—while keeping the Simulation Zone physics, spatial hash flocking, `BOID_Force_Target_Arrive`, and 12-pose flapping instancer **100% unchanged**.

---

## 1. Solid 3D Volumetric Mesh Sampling (`BOID_Target_Mesh_Volume`)

Rather than distributing points on faces or manually building SDF voxel samplers for simple clouds, Blender **5.2.6 LTS** lets us convert any closed-manifold mesh directly into an openVDB Fog Volume (`GeometryNodeMeshToVolume`, with `Resolution Mode = 'Amount'`, `Voxel Amount = 56.0`, `Interior Band Width = 0.2`) and populate its true interior via `GeometryNodeDistributePointsInVolume` (`Mode = 'Random'`, `Density = 14.0`). A `GeometryNodeProximity` (`FACES`) pass maps shell depth (`0.0 → 1.45 m`) into `target_luma ∈ [0.52, 1.0]` before spatial sorting with `BOID_Pair_Targets_Spatial` (`Sort Scale = 4.0`).

```mermaid
flowchart TB
    M["Closed Manifold 3D Mesh\n(Target_Hopf_Link)"] --> MV["Mesh to Volume\n(Resolution Mode: Amount = 56)"]
    MV --> DPV["Distribute Points in Volume\n(Mode: Random, Density = 14.0)"]
    DPV --> PROX["Proximity to Faces (0.0 -> 1.45 m)\ntarget_luma in [0.52, 1.0]"]
    PROX --> SORT["BOID_Pair_Targets_Spatial\n(Morton Scale = 4.0)"]
    SORT --> OUT["Unified Target Point Cloud\n(target_luma: Shell Proximity Depth)"]
```

To verify that interior points occupy **deep 3D volume** rather than merely hugging the surface crust, Example 07 constructs **`Target_Hopf_Link`**: two closed-manifold interlocking orthogonal torus rings (XZ and XY rings rotated `(16°, -12°, 10°)`). Evaluating distances back to the Hopf Link mesh in `verify_all.py` proves:

- **100.0%** of all `2,600` birds settle strictly inside the interlocking 3D manifold.
- **80.6%** sit inside the **deep interior core** ($\le -0.30\text{ m}$ inside the mesh surface), spanning **`15.29 × 10.74 × 10.78 m`** in XYZ.

### Blender 5.2 Volumetric Sampling Tradeoffs

| Sampling Method | Key Blender 5.2 Nodes | Verified Interior Fill & Span | Best Artistic Role |
|---|---|---|---|
| **Surface Scatter** (Ch. 03) | `Distribute Points on Faces` | `0%` deep interior (outer shell only) | Crisp surface contours & thin sculpted ribbons |
| **Fog Volume (`BOID_Target_Mesh_Volume`)** | `Mesh to Volume` (`Amount=56`) $\to$ `Distribute Points in Volume` (`Random`) | **`100.0%` inside Hopf Link**; **`80.6%` deep core** ($\le -0.30\text{ m}$); **`15.29 × 10.74 × 10.78 m`** | Solid interlocking 3D sculptures, clouds & camera fly-throughs |
| **Sparse SDF Grid** (Blender 5.2 Grid API) | `Mesh to SDF Grid` $\to$ `Distribute Points in Grid` | Explicit VDB signed-distance voxels | CSG Boolean interiors & live distance-gradient steering |

*(See [`00-RESEARCH-BRIEF`](https://docs.google.com/document/d/1mdjAludYpzRr5xeeh4nuEIt4IT7QBaBV_pICRtmqeyY/edit) for our Blender 5.2 Grid API head-to-head probe details.)*

---

## 2. Camera-Perspective Anamorphic Projection (`BOID_Target_SVG_Camera_3D`)

Suppose an imported SVG is raw XY vector art, and we want it to **snap razor-sharp** in the **Hero Camera (`Main_Camera`)** while scattering across **nearly 17 meters of true 3D depth parallax** from side or overhead angles.

Instead of offsetting XY targets by raw world offsets, **`BOID_Target_SVG_Camera_3D`** computes each particle's position inside the Hero Camera's frustum along its exact pinhole perspective ray:

1. **Extract Camera Optics:** Sample `GeometryNodeCameraInfo` on `Hero Camera` to read focal length $f$ (`42.0 mm`) and sensor dimensions $(S_x, S_y)$ along with the camera's world transform (`Object Info` / `Active Camera`).
2. **Fit Normalized SVG onto Focal Plane $z_c = -D_0$:** Normalize any raw imported SVG curve in XY (`TargetSize = 10`, supporting either uniform arc-length `Outline` or winding-parity `Filled` silhouettes), yielding normalized coordinates $(u, v) \in [-1, 1]^2$. At `Focus Distance` $D_0$ (`24.63 m` in Ex 07), the half-span matching `Frame Fill` ($\eta = 0.78$) is:
   $$\text{half\_span} = D_0 \cdot \eta \cdot \frac{\min(S_x, S_y)}{2f}$$
   giving focal-plane camera-space coordinates:
   $$\mathbf{p}_{c0} = \left(u \cdot \text{half\_span},\;\; v \cdot \text{half\_span},\;\; -D_0\right)$$
3. **Ray-Locked Depth Dispersion + Proportional Lateral Jitter:** Generate a normalized depth parameter $t_i \in [-1, 1]$ blending uniform random scatter (`(1 - Depth Noise Mix)`) with 3D procedural `Noise Texture` (`Factor`, `Depth Noise Mix = 0.55`) so birds form coherent volumetric depth billows rather than flat TV static. Compute scale factor:
   $$\lambda_i = 1 + t_i \cdot \text{DepthSpread} \qquad (\text{DepthSpread} = 0.40)$$
   and scale the camera-space vector plus scaled lateral jitter $(\delta_x \lambda_i, \delta_y \lambda_i, 0)$ (`Raw Jitter = 0.05 m`):
   $$\mathbf{p}_c = \lambda_i \begin{pmatrix} x_{c0} \\ y_{c0} \\ -D_0 \end{pmatrix} + \begin{pmatrix} \delta_x \lambda_i \\ \delta_y \lambda_i \\ 0 \end{pmatrix}$$
4. **Transform Back to World Space & Spatial Sort:** Transform $\mathbf{p}_c$ to world coordinates via `FunctionNodeTransformPoint` (Camera Transform matrix), map normalized depth $t_i \in [-1, 1]$ via `Map Range` to `target_luma ∈ [1.0, 0.36]` (`Near Bright / Far Soft` depth cue), and pass into `BOID_Pair_Targets_Spatial` (`Sort Scale = 4.0`).

### Perspective Invariance Proof

When the Hero Camera projects $\mathbf{p}_c = \lambda_i (x_{c0}, y_{c0}, -D_0)$ back onto $z_c = -D_0$, the radial ray multiplier $\lambda_i$ cancels identically:

$$\left(\frac{x_c D_0}{-z_c},\; \frac{y_c D_0}{-z_c}\right) = \left(\frac{\lambda_i x_{c0} D_0}{\lambda_i D_0},\; \frac{\lambda_i y_{c0} D_0}{\lambda_i D_0}\right) = (x_{c0}, y_{c0})$$

No matter whether a bird sits $10\text{ m}$ in front of the focal plane ($\lambda_i = 0.6$) or $10\text{ m}$ behind it ($\lambda_i = 1.4$), its **2D perspective ray in `Main_Camera` stays locked**, while `Side_3Q_Camera` and `Top_Camera` see a dramatic, fully 3D anamorphic frustum cone!

```mermaid
flowchart TB
    SVG["Raw XY SVG Curves\n(SVG_Emblem_Source)"] --> NORM["Outline or Filled Parity Sample\nNormalized (u, v) in [-1, 1]"]
    CAM["Hero Camera\n(Camera Info f, Sx, Sy + Transform)"] --> SPAN["Focal Plane z_c = -D0\nhalf_span = D0 * FrameFill * min(Sx, Sy) / (2f)"]
    NORM --> RAY["Scale Along Projection Ray\np_c = lambda_i * (x_c0, y_c0, -D0)"]
    SPAN --> RAY
    NOISE["Uniform + 3D Noise Texture\nlambda_i = 1 + t_i * DepthSpread"] --> RAY
    RAY --> XF["FunctionNodeTransformPoint\n(Camera -> World Space)"]
    XF --> SORT["BOID_Pair_Targets_Spatial\n(target_luma in [1.0, 0.36])"]
    SORT --> ARR["-> BOID_Force_Target_Arrive"]
```

---

## 3. Scene Breakdown (`07_3d_volumetric_and_camera_svg.blend`)

`GN_07_3D_Volumetric_And_Camera_SVG` drives **`2,600` 12-pose flapping birds** across `190` frames (`24 FPS`) inspected simultaneously by three scene cameras:

| Camera Object | Focal Length | Position | Viewport Role |
|---|---|---|---|
| **`Main_Camera`** (Hero) | `42.0 mm` | `(0.0, -24.5, 2.5)` | Sees razor-sharp interlocking Hopf Link & perspective-locked SVG emblem |
| **`Side_3Q_Camera`** ($58^\circ$ off-axis) | `32.0 mm` | `(26.0, -15.0, 8.5)` | Reveals dense Hopf Link interior fill & the `16.87 m` deep SVG parallax cone |
| **`Top_Camera`** (Overhead) | `30.0 mm` | `(0.0, -3.5, 42.0)` | Exposes interlocking torus volume depth & diverging frustum envelope |

- **Act 1 (`Frames 1–38`, `Active Mode = 0`):** Open-sky 3D Spatial Hash murmuration.
- **Act 2 (`Frames 39–108`, `Active Mode = 1`, `State Blend` $0 \to 1$ at `f=54`):** Solid volumetric flock filling `Target_Hopf_Link` via `BOID_Target_Mesh_Volume` (verified at `f=90`).
- **Act 3 (`Frames 109–190`, `Active Mode = 2`, `State Blend` $0.30 \to 1.0$ by `f=126`):** Camera-perspective 3D SVG formation via `BOID_Target_SVG_Camera_3D` locked to `Main_Camera` (verified at `f=172`).

---

## 4. Multi-Camera Verified Proof Metrics (`verify_all.py`)

Automated checks in `scripts/tests/verify_all.py` evaluate exact 3D volume containment and focal-plane ray projection in headless **Blender 5.2.6 LTS CPU**:

| Test Stage / Metric | Target / Frame | Verified Value | Status |
|---|---|---|---|
| **Act 2 Bounding Span (XYZ)** | `Target_Hopf_Link` (`f=90`) | **`15.29 × 10.74 × 10.78 m`** | PASS |
| **Act 2 Manifold Containment** | `Target_Hopf_Link` (`f=90`) | **`100.0%`** strictly inside closed 3D mesh | PASS |
| **Act 2 Deep Core Fraction** | Signed distance $\le -0.30\text{ m}$ | **`80.6%`** deep interior particles | PASS |
| **Act 3 World Depth Span** | Camera-space frustum cone (`f=172`) | **`16.87 m`** full Z/ray dispersion | PASS |
| **Act 3 Hero Projected Chamfer** | Projected to $z_c = -D_0$ (`f=172`) | **`0.029 m` forward / `0.053 m` symmetric** | PASS |
| **Instanced Wingbeat Flocking** | Final Output (`f=172`) | **`2,600`** 12-pose GPU flapping instances | PASS |

---

See also: [`00-RESEARCH-BRIEF` (3D Volumetric & Camera SVG)](https://docs.google.com/document/d/1mdjAludYpzRr5xeeh4nuEIt4IT7QBaBV_pICRtmqeyY/edit) · [Chapter 00 — Mental Model & Architecture](00-mental-model-and-architecture.md) · [Node Group Socket Reference](reference-node-groups.md)
