"""Generate clean, self-contained SVG and B&W/grayscale PNG test assets."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def generate_svg(out_path: Path) -> None:
    """Create a balanced, closed-subpath geometric emblem SVG (no self-intersections)."""
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">
  <!-- Outer broken crescent ring (left & right arcs) -->
  <path id="OuterArcLeft" fill="#ffffff" d="
    M 84 22
    A 80 80 0 0 0 36 146
    L 49 136
    A 64 64 0 0 1 86 38
    Z" />
  <path id="OuterArcRight" fill="#ffffff" d="
    M 116 22
    A 80 80 0 0 1 164 146
    L 151 136
    A 64 64 0 0 0 114 38
    Z" />

  <!-- Sweeping soaring wing silhouette (two clean non-overlapping halves + tail) -->
  <path id="WingLeft" fill="#ffffff" d="
    M 96 105
    C 74 86, 48 64, 24 58
    C 42 82, 58 104, 88 122
    L 96 116
    Z" />
  <path id="WingRight" fill="#ffffff" d="
    M 104 105
    C 126 86, 152 64, 176 58
    C 158 82, 142 104, 112 122
    L 104 116
    Z" />
  <path id="BodyCrest" fill="#ffffff" d="
    M 100 52
    L 111 96
    L 100 166
    L 89 96
    Z" />

  <!-- Top beacon diamond -->
  <path id="TopStar" fill="#ffffff" d="
    M 100 16
    L 108 32
    L 100 44
    L 92 32
    Z" />

  <!-- Lower chevron base -->
  <path id="BaseChevron" fill="#ffffff" d="
    M 64 156
    L 100 178
    L 136 156
    L 128 144
    L 100 162
    L 72 144
    Z" />
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")


def generate_bw_mask(out_path: Path, size: int = 512) -> None:
    """Create a crisp binary B&W mask with disconnected white islands across black voids."""
    img = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(img)

    # Central soaring bird silhouette (pure white)
    bird_poly = [
        (256, 130),  # beak/head crest
        (272, 185),
        (335, 165),  # right inner wing
        (430, 108),  # right wingtip
        (395, 188),
        (330, 232),
        (276, 250),
        (284, 345),  # tail right
        (256, 395),  # tail tip
        (228, 345),  # tail left
        (236, 250),
        (182, 232),
        (117, 188),
        (82, 108),   # left wingtip
        (177, 165),  # left inner wing
        (240, 185),
    ]
    draw.polygon(bird_poly, fill=255)

    # Disconnected upper-center diamond star
    star_poly = [(256, 42), (274, 76), (256, 110), (238, 76)]
    draw.polygon(star_poly, fill=255)

    # Disconnected flanking diamond stars
    for cx, cy, r in [(92, 330, 28), (420, 330, 28), (150, 420, 20), (362, 420, 20)]:
        draw.polygon([(cx, cy - r), (cx + r * 0.7, cy), (cx, cy + r), (cx - r * 0.7, cy)], fill=255)

    # Disconnected lower arc segments (rendered via thick ring masked cleanly)
    ring = Image.new("L", (size, size), 0)
    rdraw = ImageDraw.Draw(ring)
    rdraw.pieslice((76, 76, 436, 436), start=35, end=145, fill=255)
    rdraw.ellipse((114, 114, 398, 398), fill=0)
    # Cut central notch under tail so left/right bottom arcs are clean islands
    rdraw.rectangle((216, 340, 296, 460), fill=0)
    img = Image.composite(Image.new("L", (size, size), 255), img, ring)

    img.save(out_path)


def generate_grayscale_portrait(out_path: Path, size: int = 512) -> None:
    """Create a smooth multi-tone grayscale radial/crescent artwork for halftone density tests."""
    img = Image.new("L", (size, size), 0)
    px = img.load()

    cx, cy = size * 0.5, size * 0.48
    lx, ly = -0.58, -0.65  # directional key light from upper-left

    for y in range(size):
        for x in range(size):
            dx = (x - cx) / (size * 0.5)
            dy = (y - cy) / (size * 0.5)
            r = math.hypot(dx, dy)

            val = 0.0

            # 1. Soft outer atmospheric halo rings (mid-dark gray ~ 0.18 to 0.48)
            if 0.52 <= r <= 0.88:
                ring_wave = 0.5 + 0.5 * math.cos((r - 0.68) * math.pi / 0.18)
                ang = math.atan2(dy, dx)
                streak = 0.65 + 0.35 * math.cos(ang * 3.0 + 0.6)
                val = max(val, 0.48 * ring_wave * streak)

            # 2. Inner shaded sphere (continuous gradient from 0.15 shadow to 0.96 specular rim)
            sr = 0.44
            if r <= sr:
                nz = math.sqrt(max(0.0, 1.0 - (r / sr) ** 2))
                nx, ny = dx / sr, dy / sr
                ndotl = max(0.0, nx * lx + ny * ly + nz * 0.48)
                # Rim boost + smooth terminator
                rim = (1.0 - nz) ** 2.2 * 0.35
                sphere_val = 0.14 + 0.78 * (ndotl ** 1.15) + rim
                # Crisp soft-edge AA at r ~ sr
                edge = max(0.0, min(1.0, (sr - r) / 0.025))
                val = max(val, min(1.0, sphere_val) * edge)

            # 3. Sharp bright crescent arc sweeping bottom-right (luma ~ 0.95)
            cdx = dx - 0.08
            cdy = dy - 0.06
            cr = math.hypot(cdx, cdy)
            if 0.48 <= cr <= 0.64:
                c_ang = math.atan2(cdy, cdx)
                if -0.35 <= c_ang <= 2.35:
                    band = 1.0 - abs(cr - 0.56) / 0.08
                    taper = math.sin((c_ang + 0.35) / 2.70 * math.pi)
                    val = max(val, 0.96 * max(0.0, band) ** 0.5 * max(0.0, taper) ** 0.6)

            # 4. Crisp upper-left orbital satellite dot
            dot_r = math.hypot(dx + 0.54, dy + 0.52)
            if dot_r <= 0.11:
                dot_nz = math.sqrt(max(0.0, 1.0 - (dot_r / 0.11) ** 2))
                val = max(val, 0.35 + 0.65 * dot_nz)

            px[x, y] = int(max(0, min(255, round(val * 255.0))))

    # Tiny Gaussian soften (0.75px) for smooth finite-difference gradient in Mode 2!
    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img.save(out_path)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = ASSETS_DIR / "sample_logo.svg"
    bw_path = ASSETS_DIR / "sample_mask_bw.png"
    gray_path = ASSETS_DIR / "sample_portrait_gray.png"

    generate_svg(svg_path)
    generate_bw_mask(bw_path)
    generate_grayscale_portrait(gray_path)
    print(f"Generated:\n  {svg_path}\n  {bw_path}\n  {gray_path}")


if __name__ == "__main__":
    main()
