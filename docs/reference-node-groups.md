# Reference: `BOID_*` Node Groups & Example Interfaces

> Auto-generated directly from Blender **5.2.6 LTS** node trees by `scripts/tools/export_docs_ref.py`.

## Reusable Node Groups (`boids_library.blend`)

### `BOID_Assign_Spatial_Targets`
Assign persistent spatially sorted target_idx on entry into target formation.

- **Nodes / Links:** `18` nodes, `22` links  
- **Frames:** `Inputs`, `One-Shot Spatial Index Assignment on Transition`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Boids` | `Geometry` | `—` | — |
| `Target Active` | `Bool` | `False` | — |
| `Was Active` | `Bool` | `False` | — |
| `Sort Scale` | `Float` | `4` | — |

| Output Socket | Type |
|---|---|
| `Boids` | `Geometry` |
| `Was Active` | `Bool` |

### `BOID_Clamp_Vector_Length`
Safely clamp vector magnitude to [Min, Max] with zero-length fallback.

- **Nodes / Links:** `10` nodes, `12` links  
- **Frames:** `Inputs`, `Length Clamp & Zero Guard`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Vector` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Min Length` | `Float` | `0` | — |
| `Max Length` | `Float` | `10` | — |
| `Fallback` | `Vector` | `(0.00, 1.00, 0.00)` | — |

| Output Socket | Type |
|---|---|
| `Vector` | `Vector` |

### `BOID_Debug_Force_Arrows`
Toggleable debug overlay instancing velocity arrows on every Nth boid.

- **Nodes / Links:** `18` nodes, `22` links  
- **Frames:** `Inputs`, `Strided Velocity Vector Needles`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Points` | `Geometry` | `—` | — |
| `Velocity` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Stride` | `Int` | `8` | — |
| `Arrow Scale` | `Float` | `0.14` | — |
| `Material` | `Material` | `None` | — |

| Output Socket | Type |
|---|---|
| `Arrows` | `Geometry` |

### `BOID_Force_Bounds`
Quadratic soft spherical containment force.

- **Nodes / Links:** `18` nodes, `23` links  
- **Frames:** `Inputs`, `Soft Spherical Containment`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Bounds Center` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Bounds Radius` | `Float` | `13` | — |
| `Soft Margin` | `Float` | `4` | — |
| `Bounds Weight` | `Float` | `10` | — |

| Output Socket | Type |
|---|---|
| `Bounds Force` | `Vector` |

### `BOID_Force_Flock_Exact`
Reference O(N^2) Repeat Zone exact neighbor boids solver for accuracy/performance comparisons.

- **Nodes / Links:** `72` nodes, `107` links  
- **Frames:** `Inputs & Loop Bounds`, `O(N^2) Repeat Zone Exact Neighbor Loop`, `Resolve Exact Steering Forces`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Geometry` | `Geometry` | `—` | — |
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Velocity` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Neighbor Radius` | `Float` | `2.8` | — |
| `Separation Radius` | `Float` | `1.35` | — |
| `Cohesion Weight` | `Float` | `3` | — |
| `Alignment Weight` | `Float` | `2.5` | — |
| `Separation Weight` | `Float` | `8.5` | — |
| `Max Speed` | `Float` | `9` | — |
| `Max Checks` | `Int` | `400` | — |

| Output Socket | Type |
|---|---|
| `Cohesion Force` | `Vector` |
| `Alignment Force` | `Vector` |
| `Separation Force` | `Vector` |
| `Neighbor Count` | `Int` |

### `BOID_Force_Flock_Hash`
Zero-loop O(N) Cohesion and Alignment using Accumulate Field grouped by Cell ID.

- **Nodes / Links:** `33` nodes, `48` links  
- **Frames:** `Inputs`, `O(N) Cell Accumulation`, `Cohesion & Alignment Steering`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Velocity` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Cell ID` | `Int` | `0` | — |
| `Cohesion Weight` | `Float` | `3` | — |
| `Alignment Weight` | `Float` | `2.5` | — |
| `Max Speed` | `Float` | `9` | — |

| Output Socket | Type |
|---|---|
| `Cohesion Force` | `Vector` |
| `Alignment Force` | `Vector` |
| `Neighbor Count` | `Int` |

### `BOID_Force_Image_Gradient`
Live 2D image luminance gradient field keeping boids dynamically flying inside bright zones.

- **Nodes / Links:** `148` nodes, `221` links  
- **Frames:** `Inputs & XZ -> UV Projection`, `Multi-Scale Finite-Difference Image Gradient`, `Uphill Dark Escape + Canvas Containment`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Image` | `Image` | `None` | — |
| `Width` | `Float` | `10` | — |
| `Aspect Ratio` | `Float` | `1` | — |
| `Threshold` | `Float` | `0.35` | — |
| `Gradient Gain` | `Float` | `40` | — |
| `Plane Y Stiffness` | `Float` | `7` | — |
| `Invert` | `Bool` | `False` | — |

| Output Socket | Type |
|---|---|
| `Gradient Force` | `Vector` |
| `Sampled Luma` | `Float` |

### `BOID_Force_Region_Contain`
Keep boids flocking inside an arbitrary 3D mesh volume via signed distance + swirl.

- **Nodes / Links:** `35` nodes, `51` links  
- **Frames:** `Inputs`, `Signed Surface Proximity`, `Restoring Wall + Interior Swirl`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Region Mesh` | `Geometry` | `—` | — |
| `Margin` | `Float` | `0.55` | — |
| `Contain Strength` | `Float` | `20` | — |
| `Swirl Strength` | `Float` | `4.5` | — |
| `Region Weight` | `Float` | `1` | — |

| Output Socket | Type |
|---|---|
| `Region Force` | `Vector` |
| `Signed Distance` | `Float` |
| `Is Inside` | `Bool` |

### `BOID_Force_Separation`
O(N log N) inverse-quadratic separation using Index of Nearest + optional parity multi-pass.

- **Nodes / Links:** `47` nodes, `71` links  
- **Frames:** `Inputs`, `Pass 0: Global KD-Tree Nearest`, `Pass 1: Parity Subgroup Nearest (No Double Count)`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Geometry` | `Geometry` | `—` | — |
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Separation Radius` | `Float` | `1.35` | — |
| `Separation Weight` | `Float` | `8.5` | — |
| `Multi Pass` | `Bool` | `True` | — |
| `Time Seconds` | `Float` | `0` | — |

| Output Socket | Type |
|---|---|
| `Separation Force` | `Vector` |
| `Nearest Distance` | `Float` |

### `BOID_Force_Target_Arrive`
Reynolds Arrive steering toward spatially matched target cloud with staggered wave blending.

- **Nodes / Links:** `37` nodes, `55` links  
- **Frames:** `Inputs`, `Sample Assigned Target Slot & Stagger Wave`, `Reynolds Arrive Steering`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Velocity` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Target Points` | `Geometry` | `—` | — |
| `Target Index` | `Int` | `0` | — |
| `Boid Count` | `Int` | `0` | If > 0, strides Target Index proportionally across full target cloud |
| `Seed Phase` | `Float` | `0.5` | — |
| `Target Weight` | `Float` | `1` | — |
| `Stagger` | `Float` | `0.35` | — |
| `Slow Radius` | `Float` | `1.6` | — |
| `Max Speed` | `Float` | `9` | — |
| `Arrive Gain` | `Float` | `20` | — |

| Output Socket | Type |
|---|---|
| `Arrive Force` | `Vector` |
| `Boid Target Weight` | `Float` |
| `Target Distance` | `Float` |
| `Target Luma` | `Float` |

### `BOID_Force_Wander`
4D procedural noise turbulence steering force.

- **Nodes / Links:** `10` nodes, `11` links  
- **Frames:** `Inputs`, `4D Curl-Like Turbulence`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Time Seconds` | `Float` | `0` | — |
| `Noise Scale` | `Float` | `0.22` | — |
| `Noise Speed` | `Float` | `0.55` | — |
| `Wander Weight` | `Float` | `2.8` | — |

| Output Socket | Type |
|---|---|
| `Wander Force` | `Vector` |

### `BOID_Init_Particles`
Generate initial boid point cloud with spherical scatter and state attributes.

- **Nodes / Links:** `31` nodes, `34` links  
- **Frames:** `Spawn Parameters`, `Uniform Spherical Spawn`, `Initialize State Attributes`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Count` | `Int` | `1000` | — |
| `Spawn Radius` | `Float` | `7.5` | — |
| `Initial Speed` | `Float` | `6` | — |
| `Seed` | `Int` | `42` | — |

| Output Socket | Type |
|---|---|
| `Points` | `Geometry` |

### `BOID_Instance_Birds`
Instance aerodynamic darts or 12-pose animated flapping birds with banking and optional debug arrows.

- **Nodes / Links:** `27` nodes, `40` links  
- **Frames:** `Inputs & Attributes`, `Aerodynamic Banking & Wingbeat Instancing`, `Optional Debug Velocity Overlay`  
- **Sub-groups:** `BOID_Debug_Force_Arrows`, `BOID_Orient_And_Bank`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Points` | `Geometry` | `—` | — |
| `Dart Mesh` | `Geometry` | `—` | — |
| `Flap Collection` | `Collection` | `None` | — |
| `Use Flap Library` | `Bool` | `False` | — |
| `Bird Scale` | `Float` | `0.25` | — |
| `Bank Strength` | `Float` | `0.22` | — |
| `State Weight` | `Float` | `0` | Scalar or per-point formation weight [0,1] |
| `Material` | `Material` | `None` | — |
| `Show Debug Arrows` | `Bool` | `False` | — |
| `Debug Material` | `Material` | `None` | — |
| `Debug Stride` | `Int` | `8` | — |

| Output Socket | Type |
|---|---|
| `Instances` | `Geometry` |

### `BOID_Integrate_Motion`
Semi-implicit Euler velocity/position integrator with drag, speed clamp, EMA accel, and wing flap phase.

- **Nodes / Links:** `38` nodes, `52` links  
- **Frames:** `Inputs & State Attributes`, `Semi-Implicit Euler Integration`, `Store Next Frame State`  
- **Sub-groups:** `BOID_Clamp_Vector_Length`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Geometry` | `Geometry` | `—` | — |
| `Delta Time` | `Float` | `0.0417` | — |
| `Steering Force` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Max Force` | `Float` | `24` | — |
| `Min Speed` | `Float` | `3` | — |
| `Max Speed` | `Float` | `9` | — |
| `Drag` | `Float` | `0.25` | — |
| `Arrive Blend` | `Float` | `0` | — |
| `Flap Rate` | `Float` | `12` | — |

| Output Socket | Type |
|---|---|
| `Geometry` | `Geometry` |
| `Velocity` | `Vector` |
| `Speed` | `Float` |

### `BOID_Orient_And_Bank`
Align instance +Y forward to velocity and bank +Z into turns using lateral acceleration.

- **Nodes / Links:** `16` nodes, `19` links  
- **Frames:** `Inputs`, `Forward +Y & Coordinated Bank +Z`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Velocity` | `Vector` | `(0.00, 1.00, 0.00)` | — |
| `Accel` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Bank Strength` | `Float` | `0.22` | — |

| Output Socket | Type |
|---|---|
| `Rotation` | `Rotation` |

### `BOID_Pair_Targets_Spatial`
Sort a target point cloud along a quantized 3D spatial key to minimize crossing.

- **Nodes / Links:** `13` nodes, `13` links  
- **Frames:** `Inputs`, `Spatial Quantization & Sort Elements`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Target Points` | `Geometry` | `—` | — |
| `Sort Scale` | `Float` | `4` | — |

| Output Socket | Type |
|---|---|
| `Sorted Points` | `Geometry` |

### `BOID_SpatialHash_ID`
Quantize 3D position into a collision-free staggered spatial hash Cell ID.

- **Nodes / Links:** `27` nodes, `30` links  
- **Frames:** `Inputs`, `Per-Frame Uniform Grid Jitter`, `Quantize & Pack 3D Cell Key`  
- **Sub-groups:** None

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Position` | `Vector` | `(0.00, 0.00, 0.00)` | — |
| `Cell Size` | `Float` | `2.8` | — |
| `Use Jitter` | `Bool` | `True` | — |
| `Time Seconds` | `Float` | `0` | — |
| `Seed` | `Int` | `7` | — |

| Output Socket | Type |
|---|---|
| `Cell ID` | `Int` |

### `BOID_Target_Image_BW`
Monte Carlo rejection sampler for B&W masks and continuous grayscale halftone density.

- **Nodes / Links:** `44` nodes, `61` links  
- **Frames:** `Inputs`, `Uniform UV Candidate Pool`, `Luminance Rejection Sampling (Hard B&W vs Halftone)`, `Map UV to Upright XZ & Spatial Sort`  
- **Sub-groups:** `BOID_Pair_Targets_Spatial`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Image` | `Image` | `None` | — |
| `Width` | `Float` | `10` | — |
| `Aspect Ratio` | `Float` | `1` | — |
| `Candidate Count` | `Int` | `28000` | — |
| `Halftone Mode` | `Bool` | `True` | False = Hard B&W Threshold, True = Grayscale Halftone Density |
| `Threshold` | `Float` | `0.45` | — |
| `Gamma` | `Float` | `1.45` | — |
| `Invert` | `Bool` | `False` | — |
| `Z Thickness` | `Float` | `0.22` | — |
| `Sort Scale` | `Float` | `4` | — |
| `Seed` | `Int` | `31` | — |

| Output Socket | Type |
|---|---|
| `Target Points` | `Geometry` |

### `BOID_Target_Mesh`
Sample and spatially sort target points across any 3D mesh surface.

- **Nodes / Links:** `9` nodes, `12` links  
- **Frames:** `Inputs`, `Mesh Surface Sampling & Spatial Sort`  
- **Sub-groups:** `BOID_Pair_Targets_Spatial`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Target Mesh` | `Geometry` | `—` | — |
| `Target Scale` | `Float` | `1` | — |
| `Point Density` | `Float` | `140` | — |
| `Sort Scale` | `Float` | `4` | — |
| `Seed` | `Int` | `11` | — |

| Output Socket | Type |
|---|---|
| `Target Points` | `Geometry` |

### `BOID_Target_Mesh_Volume`
Fill any closed 3D mesh interior with volumetric target points via Mesh to Volume.

- **Nodes / Links:** `12` nodes, `18` links  
- **Frames:** `Inputs`, `Solid 3D Volume Sampling & Spatial Sort`  
- **Sub-groups:** `BOID_Pair_Targets_Spatial`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `Target Mesh` | `Geometry` | `—` | — |
| `Target Scale` | `Float` | `1` | — |
| `Voxel Amount` | `Float` | `56` | — |
| `Volume Density` | `Float` | `14` | — |
| `Interior Band Width` | `Float` | `0.2` | — |
| `Sort Scale` | `Float` | `4` | — |
| `Seed` | `Int` | `17` | — |

| Output Socket | Type |
|---|---|
| `Target Points` | `Geometry` |

### `BOID_Target_SVG_Camera_3D`
Project an arbitrary SVG through a 3D camera frustum with continuous depth spread and perspective lock.

- **Nodes / Links:** `61` nodes, `87` links  
- **Frames:** `Inputs`, `1. Normalize SVG (Size=10) & Sample XY`, `2. Camera Frustum & Anamorphic Ray Depth`, `3. Camera -> World Space & Depth Luma`  
- **Sub-groups:** `BOID_Pair_Targets_Spatial`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `SVG Geometry` | `Geometry` | `—` | — |
| `Camera` | `Object` | `None` | — |
| `Fill Mode` | `Bool` | `True` | True = Filled Silhouette, False = Stroke Outline |
| `Outline Count` | `Int` | `2600` | — |
| `Fill Density` | `Float` | `260` | — |
| `Focus Distance` | `Float` | `24.6` | — |
| `Frame Fill` | `Float` | `0.78` | — |
| `Depth Spread` | `Float` | `0.4` | — |
| `Depth Noise Mix` | `Float` | `0.55` | — |
| `Raw Jitter` | `Float` | `0.05` | — |
| `Sort Scale` | `Float` | `4` | — |
| `Seed` | `Int` | `31` | — |

| Output Socket | Type |
|---|---|
| `Target Points` | `Geometry` |

### `BOID_Target_SVG_Curve`
Normalize any SVG curve geometry and sample points in Outline or Filled Silhouette mode.

- **Nodes / Links:** `34` nodes, `46` links  
- **Frames:** `Inputs`, `Auto-Center & Normalize SVG in XY`, `Outline Mode vs Filled Silhouette Mode`, `Depth Thickness, Stand Upright XZ & Sort`  
- **Sub-groups:** `BOID_Pair_Targets_Spatial`

| Input Socket | Type | Default | Notes |
|---|---|---|---|
| `SVG Geometry` | `Geometry` | `—` | — |
| `Target Size` | `Float` | `10` | — |
| `Fill Mode` | `Bool` | `True` | True = Filled Silhouette, False = Stroke Outline |
| `Outline Count` | `Int` | `2600` | — |
| `Fill Density` | `Float` | `260` | — |
| `Z Thickness` | `Float` | `0.25` | — |
| `Sort Scale` | `Float` | `4` | — |
| `Seed` | `Int` | `21` | — |

| Output Socket | Type |
|---|---|
| `Target Points` | `Geometry` |
