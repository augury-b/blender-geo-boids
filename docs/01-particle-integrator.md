# Chapter 01 — The Simulation Zone Particle Integrator

> **Open `.blend`:** `01_point_integrator.blend` · **Top-Level Tree:** `GN_01_Point_Integrator`  
> **Core Node Groups:** `BOID_Init_Particles` · `BOID_Force_Wander` · `BOID_Force_Bounds` · `BOID_Integrate_Motion` · `BOID_Clamp_Vector_Length` · `BOID_Orient_And_Bank` · `BOID_Instance_Birds`

![Example 01 Proof Strip](media/01_integrator_strip.png)

## 1. Intuition: Steering Before Flocking

Before a flock can behave like birds, a single particle needs to feel **aerodynamic** rather than mechanical. Most naive particle tutorials update position with `Position += Velocity * dt` and hard-reflect off bounding boxes—producing sharp robotic ricochets.

In Example 01 we build the entire kinematic engine with zero neighbor logic yet. Every bird has three living state attributes carried frame-to-frame inside the Simulation Zone:

1. `velocity` (`VECTOR`): current flight vector, clamped to $[v_{\min}, v_{\max}]$ so birds keep gliding forward instead of stalling mid-air.
2. `accel_smooth` (`VECTOR`): exponential moving average of steering force, giving smooth **coordinated banking** into turns without frame-to-frame jitter.
3. `flap_phase` (`FLOAT`): individual wingbeat clock advancing faster during bursts and slower during glides.

## 2. Vector Math

### Semi-Implicit Euler Integration

Each simulation tick ($\Delta t_{\text{safe}} = \min(\Delta t, 0.05)$ to guard against lag spikes), total steering acceleration $\mathbf{F}$ is clamped to `Max Force` $F_{\max}$ and applied with viscous air drag $\gamma$:

$$
\mathbf{a} = \operatorname{clamp\_len}\!\left(\mathbf{F},\; 0,\; F_{\max}\right)
$$

$$
\mathbf{v}_{t+\Delta t} = \operatorname{clamp\_len}\!\left(\mathbf{v}_t \max(0, 1 - \gamma\,\Delta t) + \mathbf{a}\,\Delta t,\;\; v_{\min,\text{eff}},\;\; v_{\max}\right)
$$

$$
\mathbf{p}_{t+\Delta t} = \mathbf{p}_t + \mathbf{v}_{t+\Delta t}\,\Delta t
$$

Here $v_{\min,\text{eff}} = v_{\min}(1 - \text{ArriveBlend})$ stays at $v_{\min}$ during open-sky flight and smoothly drops toward $0$ only when landing on target shapes in Chapters 03–06.

### Quadratic Soft Spherical Containment

Instead of bouncing harshly off an invisible wall, `BOID_Force_Bounds` triggers smoothly once a bird crosses $R_{\text{soft}} = \max(0, R_{\text{bounds}} - M)$:

$$
e = \max\!\left(0,\; \frac{\|\mathbf{c} - \mathbf{p}\| - R_{\text{soft}}}{\max(M, 0.05)}\right), \qquad \mathbf{F}_{\text{bounds}} = w_{\text{bounds}}\,e^2\,\frac{\mathbf{c} - \mathbf{p}}{\|\mathbf{c} - \mathbf{p}\|}
$$

Birds gently bank back toward the sphere interior as they approach the rim.

### Coordinated Flight Banking ($\mathbf{a}_\perp$)

Real birds roll their wings *into* a turn along centripetal acceleration. Given unit forward vector $\hat{\mathbf{v}} = \mathbf{v}/\|\mathbf{v}\|$, we project out forward speed changes so only **lateral** turning acceleration remains:

$$
\mathbf{a}_{\perp} = \mathbf{a}_{\text{smooth}} - (\mathbf{a}_{\text{smooth}} \cdot \hat{\mathbf{v}})\,\hat{\mathbf{v}}, \qquad \hat{\mathbf{u}}_{\text{up}} = \operatorname{normalize}\!\left(\begin{bmatrix}0 \\ 0 \\ 1\end{bmatrix} + k_{\text{bank}}\,\mathbf{a}_{\perp}\right)
$$

Two `Align Rotation to Vector` nodes then align local `+Y` to $\hat{\mathbf{v}}$ and roll local `+Z` (pivot `Y`) toward $\hat{\mathbf{u}}_{\text{up}}$.

## 3. Node-Tree Abstraction

```mermaid
flowchart LR
    subgraph Inputs["Slate: 1. Initialize Particles & State"]
        GI["Group Input (Count, Speeds, Seed)"] --> INIT["BOID_Init_Particles"]
    end

    subgraph Forces["Amber: 2. Steering Forces"]
        POS["Position"] --> WND["BOID_Force_Wander (4D Noise)"]
        POS --> BND["BOID_Force_Bounds (Soft Sphere)"]
        WND --> ADD["Vector Add (Sum Forces)"]
        BND --> ADD
    end

    subgraph Physics["Emerald: 3. Semi-Implicit Euler Integration"]
        INIT --> SIM_IN["Simulation Input"]
        SIM_IN --> INT["BOID_Integrate_Motion"]
        ADD --> INT
        INT --> SIM_OUT["Simulation Output"]
    end

    subgraph Visuals["Coral: 4. Orient, Bank & Instance"]
        SIM_OUT --> INST["BOID_Instance_Birds"]
        INST --> SW["Switch (Points vs Instances)"]
        SW --> GO["Group Output"]
    end
```

## 4. Gotchas & Verification

- **Zero-Length Vector NaNs:** Normalizing a zero vector in Geometry Nodes yields `(0, 0, 0)`, which causes `Align Rotation to Vector` to snap unpredictably. `BOID_Clamp_Vector_Length` and `BOID_Orient_And_Bank` guard $\|\mathbf{v}\| < 10^{-4}$ with explicit fallbacks.
- **Debug Needles (`Show Debug Arrows`):** Flip `Show Debug Arrows = True` in the modifier panel to visualize `BOID_Debug_Force_Arrows` scaled proportionally to each particle's instantaneous velocity vector.
- **Headless Verification (`Ex 01`):** Across `600` points stepped through 120 frames, speed remains strictly inside `[4.00, 9.00] m/s` (`100.0%` within bounds, `0` NaNs).

---

Next: [Chapter 02 — Classic Reynolds Boids & the Zero-Loop Spatial Hash](02-classic-boids-spatial-hash.md)
