#!/usr/bin/env python3
"""Generate 100% original artwork for Too Hot to Handle.

Cel-shaded runners with articulated paws, cheek pouches and trailing scarves.
Winter gear includes lined beanies, glacier goggles and parallel skis.

Creates:
  - assets/summer-sky.png              (200x200 pastel volumetric summer sky)
  - assets/summer-clouds.png           (400x200 seamless fluffy 3D cotton clouds)
  - assets/winter-sky.png              (200x200 twilight sapphire winter sky)
  - assets/summer-mountains.png        (400x200 seamless DOF-blurred summer peaks)
  - assets/summer-trees.png            (400x200 seamless 3D plush trees & footpath)
  - assets/winter-mountains.png        (400x200 seamless DOF-blurred snow peaks)
  - assets/winter-trees.png            (400x200 seamless 3D frosted pines & ski track)
  - assets/winter-wind.png             (400x200 seamless silky volumetric wind ribbons)
  - assets/winter-wind-front.png       (400x200 fast foreground howling wind swooshes)
  - assets/mochi-runner-sheet.png      (2400x600, walk, trot, bound)
  - assets/sora-runner-sheet.png       (2400x600, walk, trot, bound)
  - assets/mochi-overdrive-sheet.png   (2400x200, 12 frames: winter ski Mochi, goggles down)
  - assets/sora-overdrive-sheet.png    (2400x200, 12 frames: winter ski Sora, goggles down)
  - assets/bar-mark/00.png..05.png     (96x80 pixel-art golden kawaii summer icon)
  - assets/bar-mark-winter/00.png..05.png (96x80 pixel-art winter ski icon)

Requires pycairo (python-cairo) and ImageMagick (`magick`).
"""

from __future__ import annotations

import math
import random
import subprocess
import tempfile
from pathlib import Path

import cairo

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

SIZE = 200
SCALE = 2
S = SIZE * SCALE  # 400x400 supersampled sprite/sky canvas
TILE_W = 400
TILE_H = 200
SW = TILE_W * SCALE  # 800x400 supersampled seamless parallax canvas
SH = TILE_H * SCALE
FRAMES = 12


def hex_rgb(value: str) -> tuple[float, float, float]:
    h = value.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def mix_rgb(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    u = 1.0 - t
    return (a[0] * u + b[0] * t, a[1] * u + b[1] * t, a[2] * u + b[2] * t)


def downsample(
    src: Path,
    dst: Path,
    width: int,
    height: int,
    blur: float = 0.0,
    opaque: bool = False,
) -> None:
    cmd = ["magick", str(src), "-filter", "Lanczos", "-resize", f"{width}x{height}!"]
    if blur > 0.0:
        cmd += ["-blur", f"0x{blur:.2f}"]
    if opaque:
        cmd += ["-alpha", "off"]
    cmd += ["-strip", f"PNG32:{dst}"]
    subprocess.run(cmd, check=True)


def _periodic_y(x: float, base: float, harmonics: list[tuple[float, float, float]]) -> float:
    t = math.tau * x / SW
    return base + sum(amp * math.sin(freq * t + phase) for freq, amp, phase in harmonics)


def _trace_periodic_area(ctx: cairo.Context, y_fn, steps: int = 120) -> None:
    ctx.new_path()
    ctx.move_to(-4, SH + 6)
    for i in range(steps + 1):
        x = SW * i / steps
        ctx.line_to(x, y_fn(x))
    ctx.line_to(SW + 4, SH + 6)
    ctx.close_path()


def _trace_periodic_band(ctx: cairo.Context, top_fn, bot_fn, steps: int = 120) -> None:
    ctx.new_path()
    for i in range(steps + 1):
        x = SW * i / steps
        if i == 0:
            ctx.move_to(x, top_fn(x))
        else:
            ctx.line_to(x, top_fn(x))
    for i in range(steps, -1, -1):
        x = SW * i / steps
        ctx.line_to(x, bot_fn(x))
    ctx.close_path()


def _soft_sphere(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    hi: tuple[float, float, float],
    mid: tuple[float, float, float],
    lo: tuple[float, float, float],
    alpha: float = 1.0,
) -> None:
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    grad = cairo.RadialGradient(-0.34, -0.38, 0.06, 0.06, 0.08, 1.12)
    grad.add_color_stop_rgba(0.0, *hi, alpha)
    grad.add_color_stop_rgba(0.54, *mid, alpha)
    grad.add_color_stop_rgba(1.0, *lo, alpha)
    ctx.new_path()
    ctx.arc(0, 0, 1.0, 0, math.tau)
    ctx.set_source(grad)
    ctx.fill()
    ctx.restore()


# ---------------------------------------------------------------------------
# Soft 3D miniature-diorama skies, clouds, mountains, trees & silky wind
# ---------------------------------------------------------------------------

def render_summer_sky(out_path: Path, tmp_dir: Path) -> None:
    """Dreamy pastel cerulean to sunlit cream-gold sky dome."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    grad = cairo.LinearGradient(0, 0, 0, S)
    grad.add_color_stop_rgb(0.0, *hex_rgb("#7FBCEB"))
    grad.add_color_stop_rgb(0.42, *hex_rgb("#B6DCF6"))
    grad.add_color_stop_rgb(0.76, *hex_rgb("#EAF0E8"))
    grad.add_color_stop_rgb(1.0, *hex_rgb("#FFF3D8"))
    ctx.set_source(grad)
    ctx.paint()

    # Soft atmospheric sunlit bloom in upper right
    bloom = cairo.RadialGradient(S * 0.72, S * 0.20, S * 0.04, S * 0.72, S * 0.20, S * 0.62)
    bloom.add_color_stop_rgba(0.0, *hex_rgb("#FFF8E1"), 0.72)
    bloom.add_color_stop_rgba(0.45, *hex_rgb("#FFEAB5"), 0.28)
    bloom.add_color_stop_rgba(1.0, *hex_rgb("#FFEAB5"), 0.0)
    ctx.set_source(bloom)
    ctx.paint()

    hi = tmp_dir / "summer_sky_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, SIZE, SIZE, blur=0.8, opaque=True)


def render_winter_sky(out_path: Path, tmp_dir: Path) -> None:
    """Luminous deep twilight-sapphire to misty glacial-blue volumetric night sky."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    grad = cairo.LinearGradient(0, 0, 0, S)
    grad.add_color_stop_rgb(0.0, *hex_rgb("#111D38"))
    grad.add_color_stop_rgb(0.40, *hex_rgb("#1F3862"))
    grad.add_color_stop_rgb(0.74, *hex_rgb("#3D628E"))
    grad.add_color_stop_rgb(1.0, *hex_rgb("#7BA4C8"))
    ctx.set_source(grad)
    ctx.paint()

    # Soft volumetric aurora/moonlight mist glow
    glow = cairo.RadialGradient(S * 0.74, S * 0.20, S * 0.04, S * 0.74, S * 0.20, S * 0.64)
    glow.add_color_stop_rgba(0.0, *hex_rgb("#DCEEFF"), 0.45)
    glow.add_color_stop_rgba(0.45, *hex_rgb("#7CB5E0"), 0.18)
    glow.add_color_stop_rgba(1.0, *hex_rgb("#7CB5E0"), 0.0)
    ctx.set_source(glow)
    ctx.paint()

    hi = tmp_dir / "winter_sky_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, SIZE, SIZE, blur=0.8, opaque=True)


def _draw_plush_cloud(ctx: cairo.Context, cx: float, cy: float, sc: float) -> None:
    hi = hex_rgb("#FFFFFF")
    mid = hex_rgb("#F4F8FC")
    lo = hex_rgb("#C9DCEE")
    puffs = [
        (-46 * sc, 6 * sc, 24 * sc, 18 * sc),
        (-22 * sc, -4 * sc, 30 * sc, 24 * sc),
        (6 * sc, -12 * sc, 34 * sc, 26 * sc),
        (34 * sc, -2 * sc, 28 * sc, 21 * sc),
        (52 * sc, 8 * sc, 21 * sc, 15 * sc),
        (0 * sc, 10 * sc, 56 * sc, 15 * sc),
    ]
    for dx, dy, rx, ry in puffs:
        _soft_sphere(ctx, cx + dx, cy + dy, rx, ry, hi, mid, lo, alpha=0.95)


def render_summer_clouds(out_path: Path, tmp_dir: Path) -> None:
    """Seamless fluffy sculpted 3D cotton cumulus puffs (zero ink)."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    clouds = [
        (125, SH * 0.21, 0.96),
        (385, SH * 0.30, 0.80),
        (640, SH * 0.17, 1.05),
    ]
    for ox in (0.0, -SW, SW):
        for cx, cy, sc in clouds:
            _draw_plush_cloud(ctx, cx + ox, cy, sc)

    hi = tmp_dir / "summer_clouds_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=0.9, opaque=False)


def render_summer_mountains(out_path: Path, tmp_dir: Path) -> None:
    """Soft DOF-blurred misty-blue peaks + velvety sunlit sage-emerald foothills."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    peaks = [
        (72, 0.34, 138),
        (235, 0.43, 120),
        (405, 0.31, 154),
        (575, 0.41, 126),
        (725, 0.36, 136),
    ]
    for ox in (0.0, -SW, SW):
        for px, top_f, hw in peaks:
            cx = px + ox
            ty = SH * top_f
            by = SH * 0.86

            # Smooth rounded 3D sunlit left slope
            ctx.new_path()
            ctx.move_to(cx - hw, by)
            ctx.curve_to(cx - hw * 0.56, by - (by - ty) * 0.48, cx - hw * 0.18, ty + (by - ty) * 0.08, cx, ty)
            ctx.curve_to(cx - hw * 0.04, ty + (by - ty) * 0.45, cx - hw * 0.08, by * 0.85, cx - hw * 0.02, by)
            ctx.close_path()
            g_l = cairo.LinearGradient(cx - hw * 0.5, ty, cx + hw * 0.1, by)
            g_l.add_color_stop_rgb(0.0, *hex_rgb("#BBD8EE"))
            g_l.add_color_stop_rgb(0.55, *hex_rgb("#8EB9D9"))
            g_l.add_color_stop_rgb(1.0, *hex_rgb("#7BA9C4"))
            ctx.set_source(g_l)
            ctx.fill()

            # Soft atmospheric shadow right slope
            ctx.new_path()
            ctx.move_to(cx, ty)
            ctx.curve_to(cx + hw * 0.18, ty + (by - ty) * 0.08, cx + hw * 0.56, by - (by - ty) * 0.44, cx + hw, by)
            ctx.line_to(cx - hw * 0.02, by)
            ctx.curve_to(cx - hw * 0.08, by * 0.85, cx - hw * 0.04, ty + (by - ty) * 0.45, cx, ty)
            ctx.close_path()
            g_r = cairo.LinearGradient(cx, ty, cx + hw * 0.7, by)
            g_r.add_color_stop_rgb(0.0, *hex_rgb("#84A6C9"))
            g_r.add_color_stop_rgb(0.65, *hex_rgb("#688CAD"))
            g_r.add_color_stop_rgb(1.0, *hex_rgb("#5D809E"))
            ctx.set_source(g_r)
            ctx.fill()

    # Soft misty valley haze band separating peaks & rolling hills
    mist = cairo.LinearGradient(0, SH * 0.50, 0, SH * 0.72)
    mist.add_color_stop_rgba(0.0, *hex_rgb("#E8F2EE"), 0.0)
    mist.add_color_stop_rgba(0.6, *hex_rgb("#E8F2EE"), 0.32)
    mist.add_color_stop_rgba(1.0, *hex_rgb("#E8F2EE"), 0.0)
    ctx.set_source(mist)
    ctx.rectangle(0, SH * 0.50, SW, SH * 0.22)
    ctx.fill()

    # Velvety mid-distant sage hills
    _trace_periodic_area(ctx, lambda x: _periodic_y(x, SH * 0.59, [(1, 18.0, 0.4), (2, 13.0, 1.9), (3, 6.0, 0.7)]))
    g_m = cairo.LinearGradient(0, SH * 0.52, 0, SH * 0.88)
    g_m.add_color_stop_rgb(0.0, *hex_rgb("#96CE89"))
    g_m.add_color_stop_rgb(0.55, *hex_rgb("#68A96A"))
    g_m.add_color_stop_rgb(1.0, *hex_rgb("#4B8654"))
    ctx.set_source(g_m)
    ctx.fill()

    # Nearer sunlit emerald foothills
    _trace_periodic_area(ctx, lambda x: _periodic_y(x, SH * 0.70, [(2, 14.0, 0.2), (3, 9.0, 2.3), (1, 7.0, 1.1)]))
    g_n = cairo.LinearGradient(0, SH * 0.63, 0, SH)
    g_n.add_color_stop_rgb(0.0, *hex_rgb("#A8D979"))
    g_n.add_color_stop_rgb(0.45, *hex_rgb("#73B45A"))
    g_n.add_color_stop_rgb(1.0, *hex_rgb("#4E8843"))
    ctx.set_source(g_n)
    ctx.fill()

    hi = tmp_dir / "summer_mountains_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=1.4, opaque=False)


def _draw_3d_summer_oak(ctx: cairo.Context, cx: float, base_y: float, sc: float, tint: int = 0) -> None:
    # Soft ambient occlusion shadow beneath tree
    _soft_sphere(ctx, cx, base_y + 2, 34 * sc, 7 * sc, hex_rgb("#35612D"), hex_rgb("#35612D"), hex_rgb("#35612D"), alpha=0.22)

    # Rounded cylindrical 3D warm-bark trunk
    tw = 13 * sc
    th = 44 * sc
    g_t = cairo.LinearGradient(cx - tw, base_y, cx + tw, base_y)
    g_t.add_color_stop_rgb(0.0, *hex_rgb("#A67C55"))
    g_t.add_color_stop_rgb(0.50, *hex_rgb("#825A3C"))
    g_t.add_color_stop_rgb(1.0, *hex_rgb("#5A3B28"))
    ctx.new_path()
    ctx.move_to(cx - tw * 0.65, base_y + 2)
    ctx.curve_to(cx - tw * 0.42, base_y - th * 0.5, cx - tw * 0.36, base_y - th, cx - tw * 0.36, base_y - th)
    ctx.line_to(cx + tw * 0.36, base_y - th)
    ctx.curve_to(cx + tw * 0.36, base_y - th, cx + tw * 0.42, base_y - th * 0.5, cx + tw * 0.65, base_y + 2)
    ctx.close_path()
    ctx.set_source(g_t)
    ctx.fill()

    if tint == 0:
        hi, mid, lo = hex_rgb("#BCE47D"), hex_rgb("#68B04F"), hex_rgb("#3B7334")
    else:
        hi, mid, lo = hex_rgb("#D0EA84"), hex_rgb("#79B94E"), hex_rgb("#487C32")

    cy = base_y - th - 24 * sc
    puffs = [
        (-24 * sc, 8 * sc, 24 * sc, 21 * sc),
        (24 * sc, 8 * sc, 25 * sc, 22 * sc),
        (0 * sc, 12 * sc, 28 * sc, 22 * sc),
        (-16 * sc, -10 * sc, 26 * sc, 23 * sc),
        (16 * sc, -8 * sc, 25 * sc, 22 * sc),
        (-2 * sc, -18 * sc, 26 * sc, 22 * sc),
    ]
    for dx, dy, rx, ry in puffs:
        _soft_sphere(ctx, cx + dx, cy + dy, rx, ry, hi, mid, lo)


def _draw_3d_summer_cedar(ctx: cairo.Context, cx: float, base_y: float, sc: float) -> None:
    _soft_sphere(ctx, cx, base_y + 2, 28 * sc, 6 * sc, hex_rgb("#2C562C"), hex_rgb("#2C562C"), hex_rgb("#2C562C"), alpha=0.22)
    tw = 9 * sc
    g_t = cairo.LinearGradient(cx - tw, base_y, cx + tw, base_y)
    g_t.add_color_stop_rgb(0.0, *hex_rgb("#966E4B"))
    g_t.add_color_stop_rgb(1.0, *hex_rgb("#523624"))
    ctx.rectangle(cx - tw * 0.5, base_y - 26 * sc, tw, 28 * sc)
    ctx.set_source(g_t)
    ctx.fill()

    tiers = [
        (base_y - 20 * sc, 36 * sc, 34 * sc),
        (base_y - 44 * sc, 30 * sc, 33 * sc),
        (base_y - 68 * sc, 22 * sc, 31 * sc),
    ]
    for ty, hw, h in tiers:
        ctx.new_path()
        ctx.move_to(cx, ty - h)
        ctx.curve_to(cx + hw * 0.48, ty - h * 0.30, cx + hw * 0.90, ty - h * 0.06, cx + hw, ty)
        ctx.curve_to(cx + hw * 0.45, ty + 10 * sc, cx - hw * 0.45, ty + 10 * sc, cx - hw, ty)
        ctx.curve_to(cx - hw * 0.90, ty - h * 0.06, cx - hw * 0.48, ty - h * 0.30, cx, ty - h)
        ctx.close_path()
        g = cairo.RadialGradient(cx - hw * 0.28, ty - h * 0.55, 2, cx + hw * 0.1, ty - h * 0.1, hw * 1.35)
        g.add_color_stop_rgb(0.0, *hex_rgb("#9BD977"))
        g.add_color_stop_rgb(0.55, *hex_rgb("#53A150"))
        g.add_color_stop_rgb(1.0, *hex_rgb("#2C6434"))
        ctx.set_source(g)
        ctx.fill()


def render_summer_trees(out_path: Path, tmp_dir: Path) -> None:
    """Seamless plush 3D summer trees, velvety sunlit meadow, bokeh flowers & sandy trail."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    def meadow_y(x: float) -> float:
        return _periodic_y(x, SH * 0.77, [(2, 5.0, 0.5), (3, 3.0, 2.0)])

    _trace_periodic_area(ctx, lambda x: meadow_y(x) - 14)
    g_b = cairo.LinearGradient(0, SH * 0.72, 0, SH * 0.88)
    g_b.add_color_stop_rgb(0.0, *hex_rgb("#88C86A"))
    g_b.add_color_stop_rgb(1.0, *hex_rgb("#559247"))
    ctx.set_source(g_b)
    ctx.fill()

    trees = [
        ("oak", 58, 0.88, 0),
        ("cedar", 142, 0.94, 0),
        ("oak", 232, 1.00, 1),
        ("cedar", 332, 0.86, 0),
        ("oak", 422, 0.94, 0),
        ("cedar", 514, 0.98, 0),
        ("oak", 608, 0.90, 1),
        ("cedar", 700, 0.94, 0),
        ("oak", 765, 0.84, 0),
    ]
    for ox in (0.0, -SW, SW):
        for kind, tx, sc, tint in trees:
            by = meadow_y(tx % SW) - 2
            if kind == "oak":
                _draw_3d_summer_oak(ctx, tx + ox, by, sc, tint=tint)
            else:
                _draw_3d_summer_cedar(ctx, tx + ox, by, sc)

    # Velvety foreground meadow
    _trace_periodic_area(ctx, meadow_y)
    g_m = cairo.LinearGradient(0, SH * 0.75, 0, SH)
    g_m.add_color_stop_rgb(0.0, *hex_rgb("#A6DB70"))
    g_m.add_color_stop_rgb(0.35, *hex_rgb("#73B84E"))
    g_m.add_color_stop_rgb(1.0, *hex_rgb("#487F36"))
    ctx.set_source(g_m)
    ctx.fill()

    # Soft rounded bushes along tree line
    for ox in (0.0, -SW, SW):
        for bx, br in ((100, 18), (188, 16), (284, 20), (378, 17), (468, 19), (562, 16), (654, 20), (736, 16)):
            _soft_sphere(ctx, bx + ox, meadow_y(bx % SW) + 2, br * 1.25, br * 0.82, hex_rgb("#B5E27A"), hex_rgb("#68AE4A"), hex_rgb("#3C7231"))

    # Warm soft-lit sandy footpath aligned with hamster ground_y (0.872)
    def trail_top(x: float) -> float:
        return _periodic_y(x, SH * 0.850, [(2, 1.8, 0.4), (3, 1.0, 1.8)])

    def trail_bot(x: float) -> float:
        return _periodic_y(x, SH * 0.956, [(2, 1.6, 1.1), (3, 1.0, 0.3)])

    _trace_periodic_band(ctx, trail_top, trail_bot)
    g_tr = cairo.LinearGradient(0, SH * 0.84, 0, SH * 0.96)
    g_tr.add_color_stop_rgb(0.0, *hex_rgb("#F7E6C4"))
    g_tr.add_color_stop_rgb(0.42, *hex_rgb("#EAD0A0"))
    g_tr.add_color_stop_rgb(1.0, *hex_rgb("#CBA873"))
    ctx.set_source(g_tr)
    ctx.fill()

    # Soft smooth pebbles & bokeh wildflowers
    for ox in (0.0, -SW, SW):
        for px, py_f, pw, ph in ((44, 0.905, 6, 2.8), (140, 0.888, 5, 2.3), (220, 0.922, 7, 3.0), (328, 0.892, 5.5, 2.5), (430, 0.928, 6.5, 2.8), (540, 0.894, 5, 2.4), (650, 0.918, 7, 3.0), (745, 0.890, 5, 2.3)):
            _soft_sphere(ctx, px + ox, SH * py_f, pw, ph, hex_rgb("#F5E2BE"), hex_rgb("#D6B682"), hex_rgb("#A88452"), alpha=0.65)
        for fx, fy_f, col in ((36, 0.822, "#FFF4B2"), (110, 0.834, "#FFFFFF"), (188, 0.818, "#FFB8C8"), (268, 0.832, "#FFF4B2"), (352, 0.822, "#FFFFFF"), (442, 0.816, "#FFB8C8"), (528, 0.834, "#FFF4B2"), (620, 0.820, "#FFFFFF"), (710, 0.832, "#FFB8C8"), (150, 0.978, "#FFFFFF"), (390, 0.976, "#FFF4B2"), (640, 0.979, "#FFB8C8")):
            _soft_sphere(ctx, fx + ox, SH * fy_f, 4.0, 3.5, hex_rgb("#FFFFFF"), hex_rgb(col), hex_rgb(col), alpha=0.92)

    hi = tmp_dir / "summer_trees_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=0.4, opaque=False)


def render_winter_mountains(out_path: Path, tmp_dir: Path) -> None:
    """Soft DOF-blurred moonlit indigo alpine peaks blanketed in glowing snowdrifts."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    peaks = [
        (68, 0.30, 140),
        (230, 0.40, 125),
        (400, 0.27, 156),
        (572, 0.38, 130),
        (726, 0.32, 138),
    ]
    for ox in (0.0, -SW, SW):
        for px, top_f, hw in peaks:
            cx = px + ox
            ty = SH * top_f
            by = SH * 0.86

            # Moonlit soft left face
            ctx.new_path()
            ctx.move_to(cx - hw, by)
            ctx.curve_to(cx - hw * 0.54, by - (by - ty) * 0.46, cx - hw * 0.16, ty + (by - ty) * 0.08, cx, ty)
            ctx.line_to(cx - hw * 0.03, by)
            ctx.close_path()
            g_l = cairo.LinearGradient(cx - hw * 0.5, ty, cx, by)
            g_l.add_color_stop_rgb(0.0, *hex_rgb("#F2F8FF"))
            g_l.add_color_stop_rgb(0.42, *hex_rgb("#9EC3E4"))
            g_l.add_color_stop_rgb(1.0, *hex_rgb("#486994"))
            ctx.set_source(g_l)
            ctx.fill()

            # Deep twilight shadowed right face
            ctx.new_path()
            ctx.move_to(cx, ty)
            ctx.curve_to(cx + hw * 0.18, ty + (by - ty) * 0.10, cx + hw * 0.56, by - (by - ty) * 0.42, cx + hw, by)
            ctx.line_to(cx - hw * 0.03, by)
            ctx.close_path()
            g_r = cairo.LinearGradient(cx, ty, cx + hw * 0.7, by)
            g_r.add_color_stop_rgb(0.0, *hex_rgb("#88B0D8"))
            g_r.add_color_stop_rgb(0.45, *hex_rgb("#3F5E88"))
            g_r.add_color_stop_rgb(1.0, *hex_rgb("#1E3152"))
            ctx.set_source(g_r)
            ctx.fill()

    # Soft icy valley mist
    mist = cairo.LinearGradient(0, SH * 0.48, 0, SH * 0.72)
    mist.add_color_stop_rgba(0.0, *hex_rgb("#D2E6F8"), 0.0)
    mist.add_color_stop_rgba(0.6, *hex_rgb("#D2E6F8"), 0.28)
    mist.add_color_stop_rgba(1.0, *hex_rgb("#D2E6F8"), 0.0)
    ctx.set_source(mist)
    ctx.rectangle(0, SH * 0.48, SW, SH * 0.24)
    ctx.fill()

    # Mid-distant frosty ridges
    _trace_periodic_area(ctx, lambda x: _periodic_y(x, SH * 0.59, [(1, 16.0, 0.5), (2, 12.0, 2.0), (3, 7.0, 0.8)]))
    g_m = cairo.LinearGradient(0, SH * 0.52, 0, SH * 0.88)
    g_m.add_color_stop_rgb(0.0, *hex_rgb("#BBD8F2"))
    g_m.add_color_stop_rgb(0.55, *hex_rgb("#688CB8"))
    g_m.add_color_stop_rgb(1.0, *hex_rgb("#334D75"))
    ctx.set_source(g_m)
    ctx.fill()

    # Nearer glowing moonlit snow hills
    _trace_periodic_area(ctx, lambda x: _periodic_y(x, SH * 0.70, [(2, 13.0, 0.3), (3, 8.0, 2.4), (1, 6.0, 1.2)]))
    g_n = cairo.LinearGradient(0, SH * 0.64, 0, SH)
    g_n.add_color_stop_rgb(0.0, *hex_rgb("#F2F8FF"))
    g_n.add_color_stop_rgb(0.45, *hex_rgb("#B8D4EE"))
    g_n.add_color_stop_rgb(1.0, *hex_rgb("#6B91B8"))
    ctx.set_source(g_n)
    ctx.fill()

    hi = tmp_dir / "winter_mountains_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=1.4, opaque=False)


def _draw_3d_winter_pine(ctx: cairo.Context, cx: float, base_y: float, sc: float) -> None:
    _soft_sphere(ctx, cx, base_y + 2, 30 * sc, 6 * sc, hex_rgb("#38587E"), hex_rgb("#38587E"), hex_rgb("#38587E"), alpha=0.22)
    tw = 9 * sc
    g_t = cairo.LinearGradient(cx - tw, base_y, cx + tw, base_y)
    g_t.add_color_stop_rgb(0.0, *hex_rgb("#735C52"))
    g_t.add_color_stop_rgb(1.0, *hex_rgb("#3E302C"))
    ctx.rectangle(cx - tw * 0.5, base_y - 25 * sc, tw, 27 * sc)
    ctx.set_source(g_t)
    ctx.fill()

    tiers = [
        (base_y - 18 * sc, 39 * sc, 35 * sc),
        (base_y - 43 * sc, 33 * sc, 34 * sc),
        (base_y - 68 * sc, 26 * sc, 33 * sc),
        (base_y - 90 * sc, 17 * sc, 28 * sc),
    ]
    for ty, hw, h in tiers:
        ctx.new_path()
        ctx.move_to(cx, ty - h)
        ctx.curve_to(cx + hw * 0.50, ty - h * 0.28, cx + hw * 0.90, ty - h * 0.06, cx + hw, ty)
        ctx.curve_to(cx + hw * 0.40, ty + 9 * sc, cx - hw * 0.40, ty + 9 * sc, cx - hw, ty)
        ctx.curve_to(cx - hw * 0.90, ty - h * 0.06, cx - hw * 0.50, ty - h * 0.28, cx, ty - h)
        ctx.close_path()
        g = cairo.RadialGradient(cx - hw * 0.25, ty - h * 0.5, 2, cx + hw * 0.1, ty, hw * 1.35)
        g.add_color_stop_rgb(0.0, *hex_rgb("#548B96"))
        g.add_color_stop_rgb(0.55, *hex_rgb("#2C5868"))
        g.add_color_stop_rgb(1.0, *hex_rgb("#193748"))
        ctx.set_source(g)
        ctx.fill()

        # Pillowy sculpted 3D snow cap draped smoothly over each tier
        ctx.new_path()
        ctx.move_to(cx, ty - h - 1)
        ctx.curve_to(cx + hw * 0.46, ty - h * 0.42, cx + hw * 0.78, ty - h * 0.22, cx + hw * 0.88, ty - h * 0.14)
        ctx.curve_to(cx + hw * 0.56, ty - h * 0.02, cx + hw * 0.28, ty - h * 0.22, cx + hw * 0.08, ty - h * 0.08)
        ctx.curve_to(cx - hw * 0.12, ty + 1, cx - hw * 0.34, ty - h * 0.20, cx - hw * 0.56, ty - h * 0.06)
        ctx.curve_to(cx - hw * 0.76, ty + 1, cx - hw * 0.84, ty - h * 0.12, cx - hw * 0.88, ty - h * 0.14)
        ctx.curve_to(cx - hw * 0.78, ty - h * 0.22, cx - hw * 0.46, ty - h * 0.42, cx, ty - h - 1)
        ctx.close_path()
        gs = cairo.LinearGradient(cx, ty - h, cx, ty)
        gs.add_color_stop_rgb(0.0, *hex_rgb("#FFFFFF"))
        gs.add_color_stop_rgb(0.65, *hex_rgb("#E2F1FF"))
        gs.add_color_stop_rgb(1.0, *hex_rgb("#A8C8E6"))
        ctx.set_source(gs)
        ctx.fill()


def render_winter_trees(out_path: Path, tmp_dir: Path) -> None:
    """Seamless 3D frosted evergreens, moonlit snow hills & groomed powdery ski track."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    def snow_y(x: float) -> float:
        return _periodic_y(x, SH * 0.77, [(2, 5.0, 0.5), (3, 3.0, 2.0)])

    _trace_periodic_area(ctx, lambda x: snow_y(x) - 14)
    g_b = cairo.LinearGradient(0, SH * 0.72, 0, SH * 0.88)
    g_b.add_color_stop_rgb(0.0, *hex_rgb("#D8EAFA"))
    g_b.add_color_stop_rgb(1.0, *hex_rgb("#93B8DC"))
    ctx.set_source(g_b)
    ctx.fill()

    pines = [
        (56, 0.88), (138, 0.98), (226, 0.92), (318, 1.02), (410, 0.88),
        (502, 1.00), (596, 0.90), (690, 0.96), (765, 0.84),
    ]
    for ox in (0.0, -SW, SW):
        for tx, sc in pines:
            _draw_3d_winter_pine(ctx, tx + ox, snow_y(tx % SW) - 2, sc)

    _trace_periodic_area(ctx, snow_y)
    g_s = cairo.LinearGradient(0, SH * 0.75, 0, SH)
    g_s.add_color_stop_rgb(0.0, *hex_rgb("#F7FBFF"))
    g_s.add_color_stop_rgb(0.40, *hex_rgb("#D4E7F8"))
    g_s.add_color_stop_rgb(1.0, *hex_rgb("#92B7DC"))
    ctx.set_source(g_s)
    ctx.fill()

    for ox in (0.0, -SW, SW):
        for bx, br in ((96, 21), (182, 17), (274, 22), (366, 18), (458, 21), (550, 17), (644, 22), (728, 17)):
            _soft_sphere(ctx, bx + ox, snow_y(bx % SW) + 3, br * 1.4, br * 0.65, hex_rgb("#FFFFFF"), hex_rgb("#EAF4FF"), hex_rgb("#BBD5EE"))

    def trail_top(x: float) -> float:
        return _periodic_y(x, SH * 0.850, [(2, 1.8, 0.4), (3, 1.0, 1.8)])

    def trail_bot(x: float) -> float:
        return _periodic_y(x, SH * 0.956, [(2, 1.6, 1.1), (3, 1.0, 0.3)])

    _trace_periodic_band(ctx, trail_top, trail_bot)
    g_tr = cairo.LinearGradient(0, SH * 0.84, 0, SH * 0.96)
    g_tr.add_color_stop_rgb(0.0, *hex_rgb("#FFFFFF"))
    g_tr.add_color_stop_rgb(0.45, *hex_rgb("#E2F0FF"))
    g_tr.add_color_stop_rgb(1.0, *hex_rgb("#B4D0EB"))
    ctx.set_source(g_tr)
    ctx.fill()

    # Soft recessed twin ski-track grooves
    for offset in (0.032, 0.056):
        ctx.new_path()
        for i in range(121):
            x = SW * i / 120
            y = trail_top(x) + SH * offset
            if i == 0:
                ctx.move_to(x, y)
            else:
                ctx.line_to(x, y)
        ctx.set_source_rgba(*hex_rgb("#88AFD4"), 0.42)
        ctx.set_line_width(3.4)
        ctx.stroke()

    hi = tmp_dir / "winter_trees_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=0.4, opaque=False)


def render_winter_wind(out_path: Path, tmp_dir: Path) -> None:
    """BIG sweeping S-curved anime gale ribbons & curling wind spirals behind the hamster."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    # Bold sweeping gale ribbons filling the sky and valley height
    ribbons = [
        (0.14, 340, 26, 26.0, 0.62, 20),
        (0.28, 420, 32, 34.0, 0.72, 280),
        (0.45, 380, 28, 28.0, 0.68, 520),
        (0.62, 440, 34, 32.0, 0.76, 110),
        (0.79, 360, 26, 24.0, 0.62, 420),
        # Fast bright cyan/white speed cores
        (0.20, 280, 9.0, 8.0, 0.88, 180),
        (0.36, 320, 10.5, 9.0, 0.92, 580),
        (0.54, 300, 9.5, 7.5, 0.86, 60),
        (0.71, 340, 11.0, 9.0, 0.90, 340),
        (0.86, 260, 8.5, 7.0, 0.82, 510),
    ]
    for ox in (0.0, -SW, SW):
        for y_f, length, lw, amp, op, x0 in ribbons:
            sx = x0 + ox
            sy = SH * y_f
            grad = cairo.LinearGradient(sx, sy, sx + length, sy)
            grad.add_color_stop_rgba(0.0, *hex_rgb("#7DD3FC"), 0.0)
            grad.add_color_stop_rgba(0.24, *hex_rgb("#BAE6FD"), op * 0.88)
            grad.add_color_stop_rgba(0.55, *hex_rgb("#FFFFFF"), op)
            grad.add_color_stop_rgba(0.82, *hex_rgb("#60C5FA"), op * 0.78)
            grad.add_color_stop_rgba(1.0, *hex_rgb("#7DD3FC"), 0.0)
            ctx.new_path()
            ctx.move_to(sx, sy)
            ctx.curve_to(sx + length * 0.30, sy - amp, sx + length * 0.70, sy + amp, sx + length, sy)
            ctx.set_source(grad)
            ctx.set_line_width(lw)
            ctx.stroke()

    # Curling anime gale swirl loops for unmistakable storm energy
    for ox in (0.0, -SW, SW):
        for cx, cy_f, r, op in ((210, 0.24, 30, 0.56), (590, 0.42, 34, 0.62), (380, 0.68, 28, 0.52)):
            cy = SH * cy_f
            ctx.new_path()
            ctx.move_to(cx + ox - r * 2.4, cy + r * 0.25)
            ctx.curve_to(cx + ox - r * 0.8, cy + r * 0.25, cx + ox + r * 0.9, cy + r * 0.2, cx + ox + r * 0.85, cy - r * 0.65)
            ctx.curve_to(cx + ox + r * 0.8, cy - r * 1.15, cx + ox + r * 0.05, cy - r * 1.05, cx + ox - r * 0.05, cy - r * 0.52)
            ctx.set_source_rgba(*hex_rgb("#E0F2FE"), op)
            ctx.set_line_width(8.5)
            ctx.stroke()

    # Dense blowing snow puffs
    rng = random.Random(77)
    for ox in (0.0, -SW, SW):
        for _ in range(38):
            fx = rng.uniform(0, SW) + ox
            fy = rng.uniform(SH * 0.05, SH * 0.95)
            fr = rng.uniform(3.0, 9.0)
            fa = rng.uniform(0.42, 0.88)
            _soft_sphere(ctx, fx, fy, fr, fr, hex_rgb("#FFFFFF"), hex_rgb("#E4F2FF"), hex_rgb("#BAE6FD"), alpha=fa)

    hi = tmp_dir / "winter_wind_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=0.35, opaque=False)


def render_winter_wind_front(out_path: Path, tmp_dir: Path) -> None:
    """Fast foreground howling wind-cut swooshes & driving snow streaks across the hamster."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    streaks = [
        (0.12, 260, 12.0, -14.0, 0.68, 80),
        (0.26, 320, 15.0, 18.0, 0.62, 460),
        (0.42, 220, 7.5, -8.0, 0.72, 260),
        (0.58, 290, 10.0, 12.0, 0.64, 610),
        (0.75, 340, 16.0, -16.0, 0.74, 150),
        (0.89, 280, 12.0, 10.0, 0.68, 490),
    ]
    for ox in (0.0, -SW, SW):
        for y_f, length, lw, amp, op, x0 in streaks:
            sx = x0 + ox
            sy = SH * y_f
            grad = cairo.LinearGradient(sx, sy, sx + length, sy)
            grad.add_color_stop_rgba(0.0, *hex_rgb("#FFFFFF"), 0.0)
            grad.add_color_stop_rgba(0.32, *hex_rgb("#E0F2FE"), op * 0.72)
            grad.add_color_stop_rgba(0.60, *hex_rgb("#FFFFFF"), op)
            grad.add_color_stop_rgba(1.0, *hex_rgb("#BAE6FD"), 0.0)
            ctx.new_path()
            ctx.move_to(sx, sy)
            ctx.curve_to(sx + length * 0.35, sy + amp, sx + length * 0.68, sy - amp * 0.6, sx + length, sy)
            ctx.set_source(grad)
            ctx.set_line_width(lw)
            ctx.stroke()

    hi = tmp_dir / "winter_wind_front_hi.png"
    surface.write_to_png(str(hi))
    downsample(hi, out_path, TILE_W, TILE_H, blur=0.25, opaque=False)


# ---------------------------------------------------------------------------
# Left-facing summer runners and winter skiers
# ---------------------------------------------------------------------------

# Contact starts in frames: near front, near hind, far front, far hind.
# Each planted paw moves with a 400px trail tile over 144 ticks at 65% scale.
GAITS = {
    "walk": ((0, 9, 6, 3), 7, 8),
    "trot": ((0, 6, 6, 0), 6, 12),
    "bound": ((0, 5, 1, 5), 3, 16),
}
TRAIL_STEP = TILE_W / (144 * 0.65)


def gait_offset(frame: int, gait: str, paw: int) -> tuple[float, float]:
    """Travel with the trail during contact, then curl back under the belly."""
    starts, contact, lift = GAITS[gait]
    t = (frame - starts[paw]) % FRAMES
    reach = TRAIL_STEP * contact / 2
    if t <= contact:
        return TRAIL_STEP * t - reach, 0.0
    swing = math.pi * (t - contact) / (FRAMES - contact)
    # Carry through after push-off and reach ahead before touchdown.
    return reach * math.cos(swing) + 4 * math.sin(2 * swing), lift * math.sin(swing)


class Cel:
    """Draw in native sprite pixels, with rounded ink joins on the fur tips."""

    def __init__(self, spec):
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
        self.ctx = cairo.Context(self.surface)
        self.ctx.scale(SCALE, SCALE)
        self.ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        self.ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        self.spec = spec

    def paint(self, fill, width, ink):
        c = self.ctx
        if fill:
            c.set_source_rgb(*hex_rgb(fill))
            c.fill_preserve()
        if width:
            c.set_source_rgb(*hex_rgb(ink or self.spec["ink"]))
            c.set_line_width(width)
            c.stroke()
        else:
            c.new_path()

    def path(self, fill, start, *segments, width=2.8, ink=None, closed=True):
        c = self.ctx
        c.move_to(*start)
        for points in segments:
            if len(points) == 2:
                c.line_to(*points)
            else:
                c.curve_to(*points)
        if fill and closed:
            c.close_path()
        self.paint(fill, width, ink)

    def oval(self, fill, x, y, rx, ry, width=0):
        c = self.ctx
        c.save()
        c.translate(x, y)
        c.scale(rx, ry)
        c.arc(0, 0, 1, 0, math.tau)
        c.restore()
        self.paint(fill, width, None)

    def ear(self, x, y, tilt):
        c = self.ctx
        c.save()
        c.translate(x, y)
        c.rotate(tilt)
        self.oval(self.spec["coat"], 0, 0, 17, 20, 3)
        self.oval("#ad5553", 0, 1, 11.8, 14)
        self.oval("#ffa798", 0, 4, 10.8, 11)
        self.path(None, (-7, 5), (-4, 0, 1, 0, 3, 5), width=1.7, ink="#db786d")
        c.restore()

    def eye(self, x, y, scale):
        c = self.ctx
        c.save()
        c.translate(x, y)
        c.scale(scale, 1)
        self.oval("#fffdf5", 0, 0, 11, 14, 2.2)
        self.oval("#291d2b", -1, -1, 10, 13.5)
        self.oval(self.spec["iris"], -1, 5, 7.8, 6.6)
        self.oval("#201923", -2, -2, 7, 10)
        self.oval("#ffffff", -4, -6, 4.3, 4.3)
        self.oval("#fffbea", 4, 5, 2, 2)
        self.path(None, (-10, -6), (-7, -17, 6, -18, 12, -7), width=3)
        c.restore()

    def face(self, phase, ski):
        s = self.spec
        cream = s["belly"]
        self.ear(42, 66, -0.6)
        self.path(s["coat"], (19, 105), (19, 74, 43, 54, 75, 56),
                  (99, 56, 122, 75, 124, 105), (136, 119, 128, 143, 101, 149),
                  (70, 158, 24, 150, 17, 131), (13, 123, 14, 112, 19, 105), width=3.3)
        self.path(cream, (20, 112), (28, 104, 44, 111, 52, 105),
                  (68, 97, 84, 114, 108, 106), (103, 111),
                  (111, 110, 119, 110, 124, 114), (134, 139, 105, 151, 75, 150),
                  (44, 150, 9, 142, 20, 112), width=0)
        if not ski:
            self.path(s["shade"], (45, 65), (53, 62, 62, 59, 76, 59),
                      (72, 69, 67, 73, 60, 77), (61, 70), (49, 78), width=0)
            self.path(s["coat"], (64, 58), (66, 52, 75, 48, 83, 49),
                      (78, 52), (85, 52, 91, 53, 96, 59), width=2.5)
            self.path(None, (65, 58), (74, 56, 85, 57, 94, 60), ink=s["coat"], width=4)
            self.ear(106, 69, 0.58 + 0.09 * math.sin(phase - 0.6))
            self.path(s["coat"], (88, 80), (95, 77, 103, 78, 109, 86),
                      (105, 85), (116, 99), width=0)
            self.path(None, (89, 80), (96, 76, 104, 79, 109, 86), width=2)
        self.eye(34, 101, 0.74)
        self.eye(79, 101, 1)
        for x, r in ((26, 6), (93, 10)):
            self.oval("#ffb1a1", x, 120, r, 4.7)
            for dx in (-2, 2):
                self.path(None, (x+dx, 118), (x+dx-2, 121), width=1.3, ink="#e77974")
        self.path("#71313d", (47, 125), (51, 139, 60, 137, 61, 125), width=2)
        self.oval("#ff9190", 54, 131, 3.4, 2)
        self.path(None, (42, 123), (44, 128, 51, 127, 53, 121),
                  (54, 127, 63, 128, 65, 122), width=2.2)
        self.path("#f48c82", (48, 116), (48, 113, 58, 113, 58, 116),
                  (56, 122, 51, 122, 48, 116), width=2)
        for x, direction in ((32, -1), (89, 1)):
            for dy in (-4, 7):
                self.path(None, (x, 126 + dy * 0.3), (x + direction * 25, 126 + dy),
                          width=1.5, ink="#674346")
        if ski:
            self.hat_and_goggles(phase)

    def hat_and_goggles(self, phase):
        s = self.spec
        self.path(s["beanie"], (24, 75), (31, 25, 102, 18, 120, 76))
        for x in (42, 61, 81, 102):
            self.path(None, (x, 66), (x, 54, 73, 38, 75, 37), ink=s["beanie_lo"], width=2)
        self.oval("#fff6df", 76 + 3 * math.sin(phase), 30, 11, 11, 2.6)
        self.path("#fff6df", (19, 79), (14, 61, 32, 57, 69, 57),
                  (111, 56, 128, 68, 123, 85), (92, 73, 48, 69, 19, 79))
        self.path("#37405a", (80, 95), (121, 88), (126, 101), (80, 109))
        for x, r in ((34, 18), (79, 24)):
            self.oval("#34445c", x, 99, r, 21, 2.8)
            self.oval("#53c9e7", x, 99, r-4, 17)
            self.oval("#21416a", x, 96, r-4, 13)
            self.path(None, (x-7, 102), (x, 88), ink="#e8ffff", width=5)
            self.path(None, (x+1, 102), (x+7, 90), ink="#96eeff", width=2)

    def paw(self, x, y, far):
        c = self.ctx
        c.save()
        c.translate(x, y)
        self.path(self.spec["belly_shade" if far else "belly"], (-7, -23),
                  (-6, -14, -17, -13, -14, -5), (-13, 1, 2, 1, 6, -3),
                  (12, -8, 10, -17, 9, -23), width=2.6, closed=False)
        self.path(None, (-8, -2), (-7, -6), width=1.5)
        c.restore()

    def ski(self, y, far):
        self.path(self.spec["ski_far" if far else "ski"], (8, y-10),
                  (16, y, 25, y, 40, y), (188, y), (185, y+6), (32, y+6),
                  (17, y+6, 8, y, 8, y-10))


def draw_hamster_frame(spec: dict, frame: int, gait: str):
    cel = Cel(spec)
    c = cel.ctx
    overdrive = gait == "ski"
    phase = math.tau * frame / FRAMES
    # The shoulders compress after each strike; the head follows a beat later.
    beat = phase if overdrive or gait == "bound" else phase * 2
    amplitude = {"walk": 1.4, "trot": 2.6, "bound": 5, "ski": 2.6}[gait]
    bounce = amplitude * math.sin(beat)
    ground = 169 if overdrive else 178
    c.push_group()
    cel.oval("#50364b", 104, 175 if overdrive else 176, 66, 5)
    c.pop_group_to_source()
    c.paint_with_alpha(0.32)
    if overdrive:
        cel.ski(163, True)

    def feet(far):
        for paw, x in enumerate((75, 146), start=2 if far else 0):
            dx, lift = (0, 0) if overdrive else gait_offset(frame, gait, paw)
            depth = (6 if overdrive else 2) if far else 0
            cel.paw(x + dx - (9 if far else 0), ground - lift - depth, far)

    feet(True)
    c.save()
    c.translate(0, bounce - (6 if overdrive else 0))
    cel.oval(spec["belly"], 177, 127, 10, 9, 2.8)
    cel.path(spec["coat"], (72, 135), (74, 68, 166, 72, 176, 126),
             (187, 174, 103, 168, 78, 152), width=3.2)
    cel.path(spec["shade"], (137, 92), (171, 101, 182, 132, 170, 146),
             (161, 154, 146, 158, 121, 158), (157, 141, 163, 120, 137, 92), width=0)
    cel.path(spec["belly"], (91, 142), (121, 150, 151, 139, 172, 141),
             (160, 166, 108, 164, 91, 155), width=0)
    flutter = 6 * math.sin(phase - 0.8)
    cel.path(spec["beanie"], (103, 103), (139, 74, 155, 96, 186, 75+flutter),
             (180, 87+flutter), (190, 91+flutter), (162, 109, 143, 89, 116, 117))
    cel.path(spec["beanie_lo"], (79, 144), (112, 136, 115, 105, 124, 100),
             (144, 120, 118, 163, 82, 155))
    c.translate(0, 0.88 * amplitude * math.sin(beat - 0.55) - bounce)
    cel.face(phase, overdrive)
    c.restore()
    feet(False)
    if overdrive:
        cel.ski(169, False)
    return cel.surface


def render_runner_sheet(spec: dict, out_path: Path, tmp_dir: Path, overdrive: bool = False) -> None:
    rows = ("ski",) if overdrive else ("walk", "trot", "bound")
    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, S * FRAMES, S * len(rows))
    ctx = cairo.Context(sheet)
    for row, gait in enumerate(rows):
        for frame in range(FRAMES):
            ctx.set_source_surface(draw_hamster_frame(spec, frame, gait), frame * S, row * S)
            ctx.paint()
    hi = tmp_dir / out_path.name
    sheet.write_to_png(str(hi))
    downsample(hi, out_path, SIZE * FRAMES, SIZE * len(rows))


# ---------------------------------------------------------------------------
# Crisp pixel-art taskbar icons matching the kawaii flat-cel chubby hamster
# ---------------------------------------------------------------------------

def _write_pixel_frames(out_dir: Path, palette: dict, base_frames: list[list[str]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    pw, ph, scale = 24, 20, 4  # 96x80
    for idx, grid in enumerate(base_frames):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw * scale, ph * scale)
        ctx = cairo.Context(surf)
        ctx.set_antialias(cairo.ANTIALIAS_NONE)
        for y, row in enumerate(grid):
            row = row.ljust(pw, ".")[:pw]
            for x, ch in enumerate(row):
                col = palette.get(ch)
                if col is None:
                    continue
                ctx.set_source_rgb(*col)
                ctx.rectangle(x * scale, y * scale, scale, scale)
                ctx.fill()
        surf.write_to_png(str(out_dir / f"{idx:02d}.png"))


def render_bar_mark_summer(out_dir: Path) -> None:
    palette = {
        ".": None,
        "O": hex_rgb("#1C1512"),  # crisp espresso-black outline
        "C": hex_rgb("#F8B647"),  # golden-honey coat
        "I": hex_rgb("#E7D5BC"),  # warm cream-beige inner ear
        "B": hex_rgb("#FFF9EE"),  # creamy white blaze & cheek/flank
        "S": hex_rgb("#DFC8A4"),  # flat warm-tan belly cel-shadow
        "E": hex_rgb("#141010"),  # glossy black oval eye
        "W": hex_rgb("#FFFFFF"),  # crisp white eye sparkle
        "N": hex_rgb("#F2A469"),  # rounded peach-tan nose
        "T": hex_rgb("#EB5658"),  # coral-red open tongue
    }
    def make_frame(shift_y: int, legs: list[str]) -> list[str]:
        body = [
            "......OOO...OOO.........",
            ".....OCICO.OCICO........",
            "....OOBBBOCOOCCOOO......",
            "...OCCBBBCCCCCCCCCOO....",
            "..OOCBBEWBCCCEWCCCCCO...",
            "..OCBBBEWBBCCEECCCCCCO..",
            "..OBBBBBBNNBBBBCCCCCOOO.",
            ".OBBBBBBOTOBBBBBBBBBCCO.",
            ".OBBBBBBBBBBBBBBBBBBOO..",
            "..OBBBBBBBBBBBSSSSSBO...",
            "...OOOBBBBOOOOBBBOOO....",
        ]
        rows = ["." * 24 for _ in range(shift_y)] + body + legs
        return (rows + ["." * 24] * 20)[:20]

    base_frames = [
        make_frame(4, ["....OCCO..OCCO..OCO.....", ".....OO....OO....OO....."]),
        make_frame(3, [".....OCCO.OCCO...OCO....", "......OO...OO.....OO...."]),
        make_frame(4, ["...OCCO...OCCO..OCO.....", "....OO.....OO....OO....."]),
        make_frame(5, ["....OCCO..OCCO..OCO.....", ".....OO....OO....OO....."]),
        make_frame(4, [".....OCO..OCCO..OCCO....", "......OO...OO....OO....."]),
        make_frame(3, ["....OCO...OCCO..OCCO....", ".....OO....OO....OO....."]),
    ]
    _write_pixel_frames(out_dir, palette, base_frames)


def render_bar_mark_winter(out_dir: Path) -> None:
    palette = {
        ".": None,
        "O": hex_rgb("#1C1512"),  # crisp espresso-black outline
        "C": hex_rgb("#F8B647"),  # golden-honey coat
        "B": hex_rgb("#FFF9EE"),  # creamy white cheek/flank
        "S": hex_rgb("#DFC8A4"),  # flat warm-tan belly cel-shadow
        "N": hex_rgb("#F2A469"),  # peach-tan nose
        "T": hex_rgb("#EB5658"),  # coral-red open tongue
        "R": hex_rgb("#E34B5A"),  # crimson knit beanie & skis
        "D": hex_rgb("#B5313E"),  # beanie shade
        "W": hex_rgb("#FAF5EC"),  # cream cuff, pom-pom & lens glint
        "L": hex_rgb("#5ED6FF"),  # bright sky-cyan ski goggles
        "K": hex_rgb("#2A3446"),  # dark slate goggle frame
    }
    def make_frame(shift_y: int, legs: list[str]) -> list[str]:
        body = [
            "...........OWWO.........",
            "........OORRRRRDOO......",
            ".......ORRRRRRRRDDO.....",
            "......OOWWWWWWWWWOO.....",
            "...OOKKKKKKKKKKKKCCOO...",
            "..OKKLWLWWLLWLWWKKCCCO..",
            "..OKKLLWWLLLLWWLKKKKKOO.",
            "..OBBKKKKKKKKKKKCCCCOOO.",
            ".OBBBBBONNBBBBBBBBBBCCO.",
            ".OBBBBBOTOBBBBBBBBBBBOO.",
            "..OBBBBBBBBBBBSSSSSBO...",
            "...OOOBBBBOOOOBBBOOO....",
        ]
        rows = ["." * 24 for _ in range(shift_y)] + body + legs
        return (rows + ["." * 24] * 20)[:20]

    base_frames = [
        make_frame(3, ["...ORRRRO.ORRRRO.ORRO...", "....OOOO...OOOO...OO...."]),
        make_frame(2, ["....ORRRROORRRRO.ORRO...", ".....OOOOOOOOOO...OO...."]),
        make_frame(3, ["..ORRRRO..ORRRRO.ORRO...", "...OOOO....OOOO...OO...."]),
        make_frame(4, ["...ORRRRO.ORRRRO.ORRO...", "....OOOO...OOOO...OO...."]),
        make_frame(3, ["....ORRO..ORRRRO.ORRRRO.", ".....OO....OOOO...OOOO.."]),
        make_frame(2, ["...ORRO...ORRRRO.ORRRRO.", "....OO.....OOOO...OOOO.."]),
    ]
    _write_pixel_frames(out_dir, palette, base_frames)


MOCHI_SPEC = {
    "name": "mochi",
    "ink": "#42232b",
    "shade": "#d98239",
    "iris": "#df9045",
    "coat": "#F8B647",
    "belly": "#FFF9EE",
    "belly_shade": "#DFC8A4",
    "beanie": "#E34B5A",
    "beanie_lo": "#B5313E",
    "ski": "#E34B5A",
    "ski_far": "#A62836",
}

SORA_SPEC = {
    "name": "sora",
    "ink": "#29233c",
    "shade": "#6785bc",
    "iris": "#53bcbd",
    "coat": "#97B7DE",
    "belly": "#F8FAFE",
    "belly_shade": "#C9D6E8",
    "beanie": "#4A84D4",
    "beanie_lo": "#2F5FA3",
    "ski": "#4A84D4",
    "ski_far": "#264F8A",
}


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        render_summer_sky(ASSETS / "summer-sky.png", tmp_dir)
        render_summer_clouds(ASSETS / "summer-clouds.png", tmp_dir)
        render_winter_sky(ASSETS / "winter-sky.png", tmp_dir)
        render_summer_mountains(ASSETS / "summer-mountains.png", tmp_dir)
        render_summer_trees(ASSETS / "summer-trees.png", tmp_dir)
        render_winter_mountains(ASSETS / "winter-mountains.png", tmp_dir)
        render_winter_trees(ASSETS / "winter-trees.png", tmp_dir)
        render_winter_wind(ASSETS / "winter-wind.png", tmp_dir)
        render_winter_wind_front(ASSETS / "winter-wind-front.png", tmp_dir)
        render_runner_sheet(MOCHI_SPEC, ASSETS / "mochi-runner-sheet.png", tmp_dir, overdrive=False)
        render_runner_sheet(SORA_SPEC, ASSETS / "sora-runner-sheet.png", tmp_dir, overdrive=False)
        render_runner_sheet(MOCHI_SPEC, ASSETS / "mochi-overdrive-sheet.png", tmp_dir, overdrive=True)
        render_runner_sheet(SORA_SPEC, ASSETS / "sora-overdrive-sheet.png", tmp_dir, overdrive=True)
        render_bar_mark_summer(ASSETS / "bar-mark")
        render_bar_mark_winter(ASSETS / "bar-mark-winter")
    wheel = ASSETS / "wheel.png"
    if wheel.exists():
        wheel.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
