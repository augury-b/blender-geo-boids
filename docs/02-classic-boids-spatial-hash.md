# Chapter 02 — Classic Reynolds Boids & the Zero-Loop Spatial Hash

> **Open `.blend`:** `02_classic_boids_core.blend` · **Top-Level Tree:** `GN_02_Classic_Boids_Core`  
> **Core Node Groups:** `BOID_SpatialHash_ID` · `BOID_Force_Flock_Hash` · `BOID_Force_Separation` · `BOID_Force_Flock_Exact`

![Example 02 Proof Strip](media/02_boids_flock_strip.png)

## 1. Intuition: The $O(N^2)$ Boids Trap in Geometry Nodes

Craig Reynolds' classic 1986 flocking rules require every bird $i$ to inspect nearby neighbors $j \neq i$:

1. **Cohesion:** steer toward the average position of nearby neighbors.
2. **Alignment:** match the average heading/velocity of nearby neighbors.
3. **Separation:** steer sharply away from neighbors inside personal space $R_{\text{sep}}$.

In a naive Geometry Nodes setup, you place a **Repeat Zone** inside the Simulation Zone that loops $j = 0 \dots N-1$ per particle. That is $O(N^2)$ per frame—by $400\text{–}800$ birds, viewport playback grinds to a halt.

In Example 02 we solve this with **zero Repeat Loops** using two built-in Geometry Nodes acceleration primitives—while keeping the exact `Repeat Zone` solver (`BOID_Force_Flock_Exact`) wired right next to it behind a single **`Use Exact O(N^2)`** checkbox so you can compare accuracy and FPS directly.

## 2. Vector Math & Spatial Hashing

### Staggered 3D Spatial Hash (`BOID_SpatialHash_ID`)

We quantize every particle's position into cubic cells of side length $C$ (`Cell Radius`):

$$
\mathbf{g}_i(t) = \left\lfloor \frac{\mathbf{p}_i + \mathbf{j}(t)}{C} \right\rfloor, \qquad \mathbf{j}(t) \sim \mathcal{U}[0, C)^3
$$

Two critical engineering details make this work cleanly in Geometry Nodes:

1. **Shared Per-Frame Jitter ($\mathbf{j}(t)$):** Notice `ID = 0` on the `Random Value` node inside `BOID_SpatialHash_ID`. Every boid receives the **exact same random grid shift** on frame $t$, shifting cell boundaries every frame so momentum integration smooths out cubic grid seams into organic murmuration waves.
2. **Collision-Free Packing:** Clamp each axis to $[-128, 127]$ and bias by $+128$ into $[0, 255]$:
   $$\text{cell\_id}_i = (g_x + 128) + 256\,(g_y + 128) + 65536\,(g_z + 128)$$

### Zero-Loop $O(N)$ Cohesion & Alignment (`BOID_Force_Flock_Hash`)

Three `Accumulate Field` nodes grouped by `Group ID = cell_id` sum `Position`, `Velocity`, and `1` across every cell simultaneously in C++:

$$
k_i = \text{Count}(\text{cell\_id}_i) - 1, \qquad \bar{\mathbf{p}}_i = \frac{\mathbf{S}_{\text{pos}} - \mathbf{p}_i}{k_i}, \qquad \bar{\mathbf{v}}_i = \frac{\mathbf{S}_{\text{vel}} - \mathbf{v}_i}{k_i}
$$

When $k_i > 0$, desired velocities point toward $\bar{\mathbf{p}}_i - \mathbf{p}_i$ (Cohesion) and $\bar{\mathbf{v}}_i$ (Alignment), scaled to $v_{\max}$ before subtracting current velocity $\mathbf{v}_i$.

### $O(N \log N)$ Multi-Pass KD-Tree Separation (`BOID_Force_Separation`)

A single spatial cell can be too coarse for tight collision avoidance. Instead, `Index of Nearest` (backed by Blender's internal KD-tree, automatically excluding self) finds the exact closest neighbor $j^*$ with inverse-quadratic repulsion:

$$
\mathbf{F}_{\text{sep},0} = w_{\text{sep}}\left(1 - \min\!\left(\frac{\|\mathbf{p}_i - \mathbf{p}_{j^*}\|}{R_{\text{sep}}}, 1\right)\right)^2 \frac{\mathbf{p}_i - \mathbf{p}_{j^*}}{\|\mathbf{p}_i - \mathbf{p}_{j^*}\|}
$$

**Parity Multi-Pass Trick:** Pass 1 repeats `Index of Nearest` with `Group ID` set to a random binary parity $\{0, 1\}$, making half the flock invisible per pass so flanked birds catch their *second* nearest neighbor. Comparing `idx_1 != idx_0` prevents double-counting the same neighbor.

## 3. Node-Tree Abstraction

```mermaid
flowchart LR
    subgraph Flock["Amber: 2A. O(N) Staggered Spatial Hash + KD-Tree"]
        POS["Position"] --> HASH["BOID_SpatialHash_ID"]
        HASH --> ACC["BOID_Force_Flock_Hash (Accumulate Field)"]
        POS --> SEP["BOID_Force_Separation (Index of Nearest)"]
        ACC --> SUMH["Sum Hash Forces"]
        SEP --> SUMH
    end

    subgraph Exact["Amber: 2B. Reference O(N^2) Repeat Zone"]
        POS --> REP["BOID_Force_Flock_Exact (Repeat Zone)"]
    end

    subgraph Mix["Purple: 3. Steering Mixer"]
        SUMH --> SW["Switch: Use Exact O(N^2)"]
        REP --> SW
        WND["BOID_Force_Wander"] --> TOT["Total Steering Force"]
        BND["BOID_Force_Bounds"] --> TOT
        SW --> TOT
    end
```

## 4. Real Measured Benchmarks (Blender 5.2.6 LTS CPU)

Measured directly in headless Blender **5.2.6 LTS** (`scripts/tests/verify_all.py`, averaged across 10 stepped frames with `Output Instances = True`):

| Solver Mode | Particle Count $N$ | Frame Time (ms/frame) | Playback Speed (FPS) | Complexity |
|---|---:|---:|---:|---|
| **Spatial Hash + KD-Tree** | `200` | `13.03 ms` | `76.8 FPS` | $O(N \log N)$ |
| **Spatial Hash + KD-Tree** | `1,000` | `38.92 ms` | `25.7 FPS` | $O(N \log N)$ |
| **Spatial Hash + KD-Tree** | `5,000` | `111.44 ms` | `9.0 FPS` | $O(N \log N)$ |
| **Spatial Hash + KD-Tree** | `10,000` | `216.74 ms` | `4.6 FPS` | $O(N \log N)$ |
| Exact Repeat Zone (Ref) | `100` | `24.93 ms` | `40.1 FPS` | $O(N^2)$ |
| Exact Repeat Zone (Ref) | `200` | `47.64 ms` | `21.0 FPS` | $O(N^2)$ |
| Exact Repeat Zone (Ref) | `400` | `87.54 ms` | `11.4 FPS` | $O(N^2)$ |

> Notice that `1,000` birds on the Spatial Hash (`38.92 ms`) run **faster** than just `200` birds on the Repeat Zone (`47.64 ms`)—and `400` Repeat Zone birds (`87.54 ms`) approach `5,000` Spatial Hash birds (`111.44 ms`).

## 5. Tuning & Emergent Alignment Proof

- **Emergent Flocking (`Ex 02` Verified):** Local 6-neighbor velocity cosine alignment $\bar{\Phi}_{\text{local}}$ climbs from **`-0.007`** (Frame 1 random spawn) to **`0.983`** (Frame 100 coherent murmuration streams).
- **Recommended Weights:** Keep `Separation Weight` (`12.5`) noticeably stronger than `Alignment Weight` (`3.8`) and `Cohesion Weight` (`2.1`), with `Cell Radius` $\approx 2\times\text{Separation Radius}$ (`3.0` vs `1.55`) so birds form airy ribbons without collapsing into a knot.

---

Next: [Chapter 03 — Region Containment & 3D Shape Formations](03-regions-and-3d-shapes.md)
