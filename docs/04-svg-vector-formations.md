# Chapter 04 — Arbitrary SVG Vector Formations

> **Open `.blend`:** `04_svg_logo_formations.blend` · **Top-Level Tree:** `GN_04_SVG_Logo_Formations`  
> **Core Node Group:** `BOID_Target_SVG_Curve` (+ `BOID_Force_Target_Arrive`)

![Example 04 Proof Strip](media/04_svg_outline_vs_fill.png)

## 1. Intuition: Why Any Imported `.svg` Breaks Without Normalization

Drop an arbitrary `.svg` file into Blender (`File -> Import -> Scalable Vector Graphics (.svg)`) and three subtle traps immediately trip up Geometry Nodes:

1. **Microscopic Scale & Off-Origin Pivot:** SVGs import in pixel-derived meter units (our `200×200` emblem imports at just `0.035 m` wide!) anchored at the top-left SVG canvas corner rather than `(0, 0, 0)`.
2. **Pre-Tessellation (`fill_mode = 'BOTH'`):** Blender's SVG importer sets `curve.fill_mode = 'BOTH'` by default. When Geometry Nodes reads that collection via `Collection Info -> Realize Instances`, Blender hands over a **Mesh** instead of **Curves**—causing `Resample Curve` and `Curve to Points` to output zero points!
3. **`Bounding Box` Radius Trap:** Curve control points carry a default `radius = 1.0 m`. With `Bounding Box (Use Radius = True)` (Blender 5.2 default), a `0.035 m` curve reports a `2.035 m` bounding box, shrinking normalization scale by **58×**!

`BOID_Target_SVG_Curve` (paired with `curve.fill_mode = 'NONE'` on import) eliminates all three issues automatically for any SVG collection.

## 2. Geometry Pipeline & Modes

### Auto-Center & Normalize in XY

1. Read `Bounding Box` with **`Use Radius = False`**.
2. Center at origin: $\mathbf{c} = \frac{1}{2}(\mathbf{b}_{\min} + \mathbf{b}_{\max})$, translate by $-\mathbf{c}$.
3. Normalize uniform scale in XY: $s = \frac{\text{Target Size}}{\max(b_{\max,x}-b_{\min,x},\; b_{\max,y}-b_{\min,y},\; 10^{-4})}$.

### Mode A — Outline Mode (`Fill Mode = False`)

Using `Resample Curve (Mode = Count)` distributes $K$ points *per spline*, overcrowding tiny icons like the top diamond star. Instead, we read total arc length $L_{\text{total}}$ via `Curve Length`, compute uniform step spacing $\Delta s = \max(L_{\text{total}} / N_{\text{outline}}, 0.004)$, and resample with **`Mode = Length`** before `Curve to Points (EVALUATED)`.

### Mode B — Filled Silhouette Mode (`Fill Mode = True`)

> **Order Rule:** `Fill Curve` in Geometry Nodes **always projects onto the XY plane**. Run `Fill Curve (Mode = Triangles, Fill Rule = Even-Odd)` and `Distribute Points on Faces (RANDOM)` **before** rotating the normalized emblem $+90^\circ$ around $X$ to stand upright in the camera-facing XZ plane!

Finally, we jitter subtle depth along Z (`Z Thickness`) before rotating upright, store `target_luma = 1.0`, and run `BOID_Pair_Targets_Spatial`.

## 3. Node-Tree Abstraction

```mermaid
flowchart LR
    subgraph Norm["Teal: Normalize SVG in XY"]
        COL["Collection Info + Realize Instances"] --> BB["Bounding Box (Use Radius=False)"]
        BB --> XF["Center (-c) & Scale (TargetSize / MaxDim)"]
    end

    subgraph Modes["Teal: Outline vs Filled Silhouette"]
        XF --> CL["Curve Length -> Step = L/Count"]
        CL --> RS["Resample Curve (Mode=Length) -> Curve to Points"]
        XF --> FC["Fill Curve (Triangles, Even-Odd) -> Distribute on Faces"]
        RS --> SW["Switch (Fill Mode)"]
        FC --> SW
    end

    subgraph Pose["Teal: Depth, Upright XZ & Sort"]
        SW --> DEP["Z Thickness Jitter -> Transform (+90 deg X)"]
        DEP --> SRT["BOID_Pair_Targets_Spatial"]
    end
```

## 4. Verification Results (`Ex 04`)

Both modes share the exact same Arrive steering engine and pass symmetric Chamfer coverage checks across all `7` SVG subpaths at Frame `118` (`2,400` boids):

| Mode | Boid $\to$ Target Mean Dist | Target $\to$ Boid Mean Dist | XZ Bounding Span |
|---|---:|---:|---|
| **Outline Mode** (`Fill Mode = False`) | `0.052 m` | `0.051 m` | `11.61 × 11.96 m` |
| **Filled Mode** (`Fill Mode = True`) | `0.069 m` | `0.099 m` | `11.58 × 11.80 m` |

---

Next: [Chapter 05 — B&W & Grayscale Image Texture Driven Boids](05-image-texture-bw-density.md)
