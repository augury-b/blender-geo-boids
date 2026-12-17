"""Stitch raw Cycles renders into clean labeled contact sheets inside docs/media/."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = Path("/tmp/boids_render_proofs")
MEDIA_DIR = REPO_ROOT / "docs" / "media"


def _load_font(size: int = 20):
    for cand in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(cand).exists():
            return ImageFont.truetype(cand, size=size)
    return ImageFont.load_default()


def make_grid(panels: list, cols: int, out_name: str, title: str) -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    imgs = [(Image.open(RAW_DIR / fn).convert("RGB"), caption) for fn, caption in panels]
    pw, ph = imgs[0][0].size
    pad = 18
    header_h = 54
    caption_h = 40
    rows = (len(imgs) + cols - 1) // cols

    canvas_w = cols * pw + (cols + 1) * pad
    canvas_h = header_h + rows * (ph + caption_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (canvas_w, canvas_h), (12, 15, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(24)
    f_cap = _load_font(18)

    draw.text((pad, 14), title, fill=(235, 242, 255), font=f_title)

    for idx, (im, cap) in enumerate(imgs):
        r = idx // cols
        c = idx % cols
        x = pad + c * (pw + pad)
        y = header_h + pad + r * (ph + caption_h + pad)
        canvas.paste(im, (x, y))
        draw.rectangle((x, y + ph, x + pw, y + ph + caption_h), fill=(22, 27, 40))
        draw.text((x + 12, y + ph + 10), cap, fill=(210, 224, 245), font=f_cap)

    out_path = MEDIA_DIR / out_name
    canvas.save(out_path, optimize=True)
    print(f"Saved contact sheet: {out_path}")


def main():
    make_grid(
        [
            ("ex01_f010.png", "Frame 10 — Initial Spherical Scatter"),
            ("ex01_f060.png", "Frame 60 — Smooth 4D Curl Wander"),
            ("ex01_f120.png", "Frame 120 — Soft Bounds & Coordinated Bank"),
            ("ex01_f120_debug.png", "Frame 120 — Toggleable Velocity Debug Arrows"),
        ],
        cols=2,
        out_name="01_integrator_strip.png",
        title="Example 01 — Simulation Zone Particle Integrator, Bounds & Aerodynamic Banking",
    )

    make_grid(
        [
            ("ex02_f001.png", "Frame 1 — Unaligned Random Directions"),
            ("ex02_f050.png", "Frame 50 — Local Neighbor Cohesion & Alignment"),
            ("ex02_f110.png", "Frame 110 — Coherent Murmuration Streams (1,500 Birds)"),
        ],
        cols=3,
        out_name="02_boids_flock_strip.png",
        title="Example 02 — O(N) Staggered Spatial Hash + KD-Tree Separation",
    )

    make_grid(
        [
            ("ex03_f030.png", "Frame 30 — Open-Sky Free Flight"),
            ("ex03_f095.png", "Frame 95 — Live Torus Volume Containment (100.0%)"),
            ("ex03_f150.png", "Frame 150 — Spatial-Sorted 3D Trefoil Knot Arrive"),
        ],
        cols=3,
        out_name="03_region_and_shape_strip.png",
        title="Example 03 — Free Flight -> Region Containment -> 3D Shape Formation",
    )

    make_grid(
        [
            ("ex04_f046.png", "Frame 46 — Staggered Approach Transition"),
            ("ex04_outline_f118.png", "Frame 118 — SVG Outline Mode (Uniform Arc-Length)"),
            ("ex04_fill_f118.png", "Frame 118 — SVG Filled Silhouette Mode"),
        ],
        cols=3,
        out_name="04_svg_outline_vs_fill.png",
        title="Example 04 — Arbitrary SVG Curve Formation (Outline vs Filled Silhouette)",
    )

    make_grid(
        [
            ("ex05_mode0_bw.png", "Mode 0 — Hard B&W Mask Rejection (98.7% On-Mask)"),
            ("ex05_mode1_gray.png", "Mode 1 — Continuous Grayscale Halftone (r = 0.985)"),
            ("ex05_mode2_grad.png", "Mode 2 — Live Image-Gradient Swarm (Active Flight)"),
        ],
        cols=3,
        out_name="05_image_bw_modes.png",
        title="Example 05 — Image Texture B&W Mask, Grayscale Halftone & Live Gradient Field",
    )

    make_grid(
        [
            ("ex06_act1_free.png", "Act 1 (f=35) — Free Murmuration (12-Pose Flapping Birds)"),
            ("ex06_act2_region.png", "Act 2 (f=90) — Torus Region Vortex"),
            ("ex06_act3_svg.png", "Act 3 (f=150) — SVG Crest Formation"),
            ("ex06_act4_gray.png", "Act 4 (f=210) — Grayscale Portrait Halftone"),
        ],
        cols=2,
        out_name="06_choreography_hero.png",
        title="Example 06 — Full Multi-Act Boids Choreography (2,800 Flapping Birds)",
    )

    make_grid(
        [
            ("ex07_vol_hero.png", "Act 2 (f=98) Hero — Solid 3D Volumetric Hopf Link"),
            ("ex07_vol_side3q.png", "Act 2 Side 3/4 — 100.0% Inside (80.6% Deep Core)"),
            ("ex07_vol_top.png", "Act 2 Overhead Top — 15.3 × 10.7 × 10.8 m 3D Span"),
            ("ex07_svg3d_hero.png", "Act 3 (f=172) Hero — Camera-Locked SVG (0.029 m)"),
            ("ex07_svg3d_side3q.png", "Act 3 Side 3/4 — 16.87 m Parallax Depth Cone"),
            ("ex07_svg3d_top.png", "Act 3 Overhead Top — True 3D Frustum Distribution"),
        ],
        cols=3,
        out_name="07_3d_volumetric_and_camera_svg.png",
        title="Example 07 — True 3D Solid Volume & Camera-Perspective SVG (2,600 Flapping Birds)",
    )


if __name__ == "__main__":
    main()
