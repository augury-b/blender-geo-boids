# Chapter 03 — Region Containment & 3D Shape Formations

> **Open `.blend`:** `03_regions_and_3d_shapes.blend` · **Top-Level Tree:** `GN_03_Regions_And_3D_Shapes`  
> **Core Node Groups:** `BOID_Force_Region_Contain` · `BOID_Target_Mesh` · `BOID_Pair_Targets_Spatial` · `BOID_Assign_Spatial_Targets` · `BOID_Force_Target_Arrive`

![Example 03 Proof Strip](media/03_region_and_shape_strip.png)

## 1. Intuition: Two Distinct Spatial Behaviors

Artists often blur two very different requests under "make the birds form a shape":

1. **Region Containment (`BOID_Force_Region_Contain`):** Keep the birds *alive and freely flocking* inside an arbitrary 3D volume (e.g., orbiting inside a Torus tunnel). Inside the interior, the region exerts **zero pull**; only near or outside the surface does an inward restoring force guide them back in.
2. **3D Shape Formation (`BOID_Force_Target_Arrive`):** Steer each bird smoothly onto a dedicated point on a 3D target mesh (e.g., a sculpted Trefoil Knot), ramping speed gracefully to rest as they arrive—without hard-lerping positions (`Mix(pos, target)`), which would erase banking and curves.

## 2. Vector Math

### Signed-Distance Region Containment

Given `Region Mesh`, `Geometry Proximity (Faces)` finds closest point $\mathbf{q}$ and `Sample Nearest Surface` reads outward mesh normal $\hat{\mathbf{n}}$ at $\mathbf{q}$:

$$
s(\mathbf{p}) = (\mathbf{p} - \mathbf{q}) \cdot \hat{\mathbf{n}}
$$

For an outward-oriented closed manifold, $s < 0$ is **inside** and $s > 0$ is **outside**. With interior wall margin $M$:

$$
\text{pen} = \max(0,\; s(\mathbf{p}) + M), \qquad \mathbf{d}_{\text{in}} = \begin{cases} -\hat{\mathbf{n}} & s \le 0 \\ \frac{\mathbf{q} - \mathbf{p}}{\|\mathbf{q} - \mathbf{p}\|} & s > 0 \end{cases}
$$

Inside the Torus (`s < 2M`), we also add a gentle swirl tangent $\hat{\mathbf{n}} \times (0, 0, 1)$ so the flock naturally streams around the ring rather than pooling at the bottom.

### Spatial Pairing + Proportional Stride + Arrive Steering

Two classic failure modes ruin target morphs:
1. **Spaghetti Crossing:** If random bird #42 on the left targets point #42 on the far right, the whole flock collides in mid-air.
   - **Solution:** Both `Target Points` (`BOID_Pair_Targets_Spatial`) and boids (`BOID_Assign_Spatial_Targets`, triggered **once** on transition entry) sort along a quantized 3D spatial key $K(\mathbf{p}) = 2048\lfloor s x\rfloor + 32\lfloor s z\rfloor + \lfloor s y\rfloor$. Because `Sort Elements` moves all point attributes together, positions don't jump—only indices reorder cleanly!
2. **Partial Shape Coverage when $N_{\text{targets}} \neq N_{\text{boids}}$:** If `Target Points` has `8,000` points and you only have `2,000` boids, `TargetIdx % N_targets` only fills the first `25%` of the shape!
   - **Solution:** `BOID_Force_Target_Arrive` maps `Target Index` proportionally across the full range:
     $$\text{idx}_{\text{eff}} = \left\lfloor \frac{\text{TargetIdx}}{N_{\text{boids}}} \cdot N_{\text{targets}} \right\rfloor \bmod N_{\text{targets}}$$
3. **Staggered Wave Arrive:** Each boid activates with smoothstep phase delay using `seed_phase` $\in [0, 1]$ so ribbons peel off organically rather than moving like a rigid curtain:
   $$w_i = \operatorname{smoothstep}\!\Big(0, 1,\; w_{\text{target}}(1 + \sigma) - \text{seed\_phase}_i\,\sigma\Big)$$
   $$\mathbf{v}_{\text{des}} = v_{\max}\min\!\left(\frac{\|\mathbf{t}_i - \mathbf{p}_i\|}{R_{\text{slow}}}, 1\right)\frac{\mathbf{t}_i - \mathbf{p}_i}{\|\mathbf{t}_i - \mathbf{p}_i\|}, \qquad \mathbf{F}_{\text{arrive}} = w_i\,G_{\text{arrive}}\,(\mathbf{v}_{\text{des}} - \mathbf{v}_i)$$

Meanwhile, the steering mixer dials Cohesion/Alignment/Wander down by $(1 - 0.9\,w_i)$ and softens Separation by $(1 - 0.72\,w_i)$ so landed birds maintain crisp spacing without fighting their target slots.

## 3. Node-Tree Abstraction

```mermaid
flowchart LR
    subgraph Pre["Teal: Precompute Target Cloud"]
        TM["Target_Trefoil_Knot"] --> BTM["BOID_Target_Mesh (Distribute + Spatial Sort)"]
    end

    subgraph Sim["Purple & Teal: Inside Simulation Zone"]
        SI["Simulation Input"] --> PAIR["BOID_Assign_Spatial_Targets (One-Shot Entry Sort)"]
        PAIR --> REG["BOID_Force_Region_Contain (Signed Dist + Swirl)"]
        PAIR --> ARR["BOID_Force_Target_Arrive (Proportional Stride + Wave)"]
        BTM --> ARR
        FLOCK["Spatial Hash Flocking"] --> MIX["Fade Flocking * (1 - 0.9w) + Bounds + Region + Arrive"]
        REG --> MIX
        ARR --> MIX
        MIX --> INT["BOID_Integrate_Motion (ArriveBlend -> MinSpeed = 0)"]
    end
```

## 4. Verification Results (`Ex 03`)

- **Act 2 — Torus Region (Frame 95):** **`100.0%`** of `2,000` boids remain inside the Torus volume (`<= 0.65 m` margin) while maintaining active murmuration speed.
- **Act 3 — 3D Trefoil Knot (Frame 150):** Mean surface distance across all `2,000` birds converges to **`0.010 m`** with zero mid-air index swaps.

---

Next: [Chapter 04 — Arbitrary SVG Vector Formations](04-svg-vector-formations.md)
