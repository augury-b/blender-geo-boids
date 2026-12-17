# Chapter 05 — B&W and Continuous Grayscale Image Texture Boids

> **Open `.blend`:** `05_image_texture_bw_density.blend` · **Top-Level Tree:** `GN_05_Image_Texture_BW`  
> **Core Node Groups:** `BOID_Target_Image_BW` · `BOID_Force_Image_Gradient`

![Example 05 Proof Strip](media/05_image_bw_modes.png)

## 1. Intuition: Why `Distribute Points on Faces` Fails on Image Planes

If you wire an `Image Texture` into `Distribute Points on Faces (Density)` on a default 4-vertex plane, Geometry Nodes evaluates density only on the 4 corner vertices—giving zero image detail unless you subdivide the plane into hundreds of thousands of faces.

Instead, we invert the problem completely using **UV-space Monte Carlo Rejection Sampling** (`BOID_Target_Image_BW`)—plus a continuous **Live Image-Gradient Field** (`BOID_Force_Image_Gradient`) for birds that stay in continuous flight inside bright areas.

## 2. Three Image-Driven Modes (`Image Mode` `0` / `1` / `2`)

### Mode 0 & Mode 1 — Monte Carlo Rejection Sampling (`BOID_Target_Image_BW`)

Spawn a uniform pool of $N_{\text{cand}} = 32{,}000$ candidate points directly in $(u, v) \in [0, 1]^2$, sample `Image Texture (Linear, CLIP)` at $(u, v, 0)$, compute perceptual luminance $L = 0.2126 R + 0.7152 G + 0.0722 B$ (optionally inverted to $1 - L$), map $(u, v)$ onto the upright XZ canvas, store `target_luma = L`, and delete rejected candidates:

- **Mode 0 — Hard B&W Mask (`Halftone Mode = False`):**
  $$\text{keep}_i = \big(L(u_i, v_i) > \tau\big)$$
  Because rejection happens independently at every UV coordinate, disconnected white islands separated by pure black negative space (like the top diamond star and lower arcs of `sample_mask_bw.png`) populate crisply with zero bridging lines.

- **Mode 1 — Continuous Grayscale Halftone Density (`Halftone Mode = True`):**
  $$\text{keep}_i = \big(L(u_i, v_i) > 0.03\big) \;\land\; \Big(r_i < \operatorname{clamp}(L(u_i, v_i), 0, 1)^\gamma\Big), \quad r_i \sim \mathcal{U}(0, 1)$$
  Pure white regions pack densely (`p ≈ 1`), mid-grays turn airy (`p ≈ 0.35`), and pure black stays empty (`p = 0`). Raising `Halftone Gamma` $\gamma$ (`1.45`) boosts midtone contrast dramatically, while `target_luma` travels into `MAT_Boid_Stylized` so brighter highlights also glow warmer!

### Mode 2 — Live Image-Gradient Field Swarm (`BOID_Force_Image_Gradient`)

What if birds shouldn't *land* on pixels, but keep soaring and swirling inside bright regions of a texture? Inside the Simulation Zone, we project each bird's XZ position back to UV space:

$$
u = \frac{x}{W} + 0.5, \qquad v = \frac{z}{W / A} + 0.5
$$

and evaluate **two-scale central finite differences** ($\delta_1 = 0.015$, $\delta_2 = 0.055$) of luminance $L(u,v)$:

$$
\nabla L \approx 0.65\begin{bmatrix}\frac{L(u+\delta_1, v) - L(u-\delta_1, v)}{2\delta_1} \\[4pt] 0 \\[4pt] \frac{L(u, v+\delta_1) - L(u, v-\delta_1)}{2\delta_1}\end{bmatrix}
+ 0.35\begin{bmatrix}\frac{L(u+\delta_2, v) - L(u-\delta_2, v)}{2\delta_2} \\[4pt] 0 \\[4pt] \frac{L(u, v+\delta_2) - L(u, v-\delta_2)}{2\delta_2}\end{bmatrix}
$$

- Outside bright zones ($L < \tau$): full `Gradient Gain` drives birds steeply uphill into bright shapes.
- Inside bright zones ($L \ge \tau$): gain drops to `0.28×` so birds flock freely inside white areas and bank off dark edges!
- A light spring $-k_y y$ keeps birds orbiting near the $Y=0$ canvas plane, while cohesion softens by `65%` so the swarm spreads across the entire luminous silhouette rather than collapsing to one spot.

## 3. Node-Tree Abstraction

```mermaid
flowchart LR
    subgraph Cand["Teal: UV Rejection Sampler (Modes 0 & 1)"]
        PTS["Points (32k Candidates)"] --> UV["Random UV [0,1]^2 -> Image Texture"]
        UV --> LUMA["Rec.709 Luma -> Store target_luma"]
        LUMA --> REJ["Switch: L > Tau OR Rand < L^Gamma"]
        REJ --> DEL["Delete Rejected -> Spatial Sort"]
    end

    subgraph Grad["Teal: Live Gradient Field (Mode 2)"]
        POS["Boid (x,z) -> (u,v)"] --> FD["5-Tap Fine + Wide Finite Diff"]
        FD --> GF["Uphill Pull + Canvas Y Spring"]
    end

    subgraph Mix["Purple: Mode Switch"]
        DEL --> ARR["BOID_Force_Target_Arrive"]
        ARR --> MX["Mode < 2: Arrive | Mode == 2: Live Gradient"]
        GF --> MX
    end
```

## 4. Verification Results (`Ex 05`)

| Mode | Test Asset | Key Metric | Measured Result |
|---|---|---|---|
| **Mode 0 — Hard B&W Mask** | `sample_mask_bw.png` | Pixels with $L > 0.5$ (f=120) | **`98.7%`** on-mask (`105` on top star, `813` on lower arcs) |
| **Mode 1 — Grayscale Halftone** | `sample_portrait_gray.png` | $16\times 16$ Density–Luminance Pearson $r$ | **`r = 0.985`** (`boid_luma` span `0.043 .. 1.000`) |
| **Mode 2 — Live Gradient Swarm** | `sample_portrait_gray.png` | Mean Flight Speed & Sampled Luma | **`5.82 m/s`** speed, **`0.879`** luma vs `0.150` baseline (**5.86×**) |

---

Next: [Chapter 06 — Full Choreography, 5.2 Bundles & Flapping Birds](06-choreography-and-rendering.md)
