"""Cockpit v2 NumPy texel composer (runs inside Blender; uses bpy.data.images + NumPy, no PIL).

Inputs (float bake images): cv2_pos, cv2_nrm, cv2_misc, cv2_rim, cv2_orig, cv2_ao
Tiling CC0 sources: leather_white (Poly Haven), leather_red_02 (Poly Haven) - grain/roughness only.
Outputs: cv2_albedo (sRGB bytes), cv2_orm (R=AO, G=rough, B=metal), cv2_height (float, mm).
"""
import math

import bpy
import numpy as np

import cv2_build as B
import cv2_scene as S

R = 2048
RNG = np.random.default_rng(20261224)

# linear albedo, roughness, metallic per class (neutral greys; ADR-0004 Sunset crush-safe floors)
CLASS_PBR = {
    B.C_UPPER: (0.0285, 0.92, 0.0),
    B.C_LOWER: (0.0500, 0.68, 0.0),
    B.C_HOOD: (0.0260, 0.92, 0.0),
    B.C_GRAPHITE: (0.1000, 0.42, 0.0),
    B.C_LEATHER: (0.0300, 0.52, 0.0),
    B.C_SATIN: (0.0320, 0.44, 0.0),
    B.C_METAL: (0.6000, 0.24, 1.0),
    B.C_FLOOR: (None, 0.74, 0.0),
    B.C_FABRIC: (None, 0.92, 0.0),
    B.C_VINYL: (0.0360, 0.58, 0.0),
    B.C_RUBBER: (0.0260, 0.88, 0.0),
    14: (0.0220, 0.55, 0.0),   # round 2: stitched seat seams (black leather)
    15: (0.0270, 0.46, 0.0),   # round 2: black leather seat cushions / backrest / headrest / bolsters
}
C_SEAT_SEAM = 14
C_SEAT = 15


def _px(name):
    im = bpy.data.images[name]
    a = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def _mips(tex):
    out = [tex]
    while out[-1].shape[0] > 32:
        t = out[-1]
        out.append(0.25 * (t[0::2, 0::2] + t[1::2, 0::2] + t[0::2, 1::2] + t[1::2, 1::2]))
    return out


def _bilinear(tex, u, v):
    h, w = tex.shape[:2]
    x = (u % 1.0) * w - 0.5
    y = (v % 1.0) * h - 0.5
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = (x - x0)[..., None] if tex.ndim == 3 else (x - x0)
    fy = (y - y0)[..., None] if tex.ndim == 3 else (y - y0)
    x0 %= w
    y0 %= h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    return (tex[y0, x0] * (1 - fx) * (1 - fy) + tex[y0, x1] * fx * (1 - fy)
            + tex[y1, x0] * (1 - fx) * fy + tex[y1, x1] * fx * fy)


def _tri(mips, P, N, tile, target_density):
    """Triplanar sample of a mip pyramid; mip chosen so source density ~ target texel density."""
    src_density = mips[0].shape[0] / tile
    lvl = int(np.clip(math.floor(math.log2(max(src_density / max(target_density, 1.0), 1.0))), 0, len(mips) - 1))
    tex = mips[lvl]
    w = np.abs(N) ** 4
    w /= np.maximum(w.sum(-1, keepdims=True), 1e-6)
    sx = _bilinear(tex, P[..., 1] / tile, P[..., 2] / tile)
    sy = _bilinear(tex, P[..., 0] / tile + 0.37, P[..., 2] / tile + 0.11)
    sz = _bilinear(tex, P[..., 0] / tile + 0.71, P[..., 1] / tile + 0.53)
    if tex.ndim == 3:
        return sx * w[..., 0:1] + sy * w[..., 1:2] + sz * w[..., 2:3]
    return sx * w[..., 0] + sy * w[..., 1] + sz * w[..., 2]


def _smooth_noise(n=256, cutoff=10.0):
    z = RNG.standard_normal((n, n)).astype(np.float32)
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f)
    filt = np.exp(-((fx ** 2 + fy ** 2) * (n / cutoff) ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(z) * filt)).astype(np.float32)
    out -= out.min()
    out /= max(out.max(), 1e-6)
    return out


def _gray(name):
    a = _px(name)[..., :3].mean(-1)
    return a.astype(np.float32)


def _lin2srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _angdiff(a, b):
    return (a - b + np.pi) % (2.0 * np.pi) - np.pi


def compose(stitch_pitch=0.0060, write=True):
    pos = _px("cv2_pos")[..., :3] - np.array([2.0, 0.0, 0.0], np.float32)
    nrm = _px("cv2_nrm")[..., :3] * 2.0 - 1.0
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6)
    misc = _px("cv2_misc")
    cls = np.rint(misc[..., 0] - 1.0).astype(np.int32)
    edge_dot = misc[..., 1]
    rim = _px("cv2_rim")
    theta = rim[..., 0] - 4.0
    rv = rim[..., 1] - 0.5
    orig = _px("cv2_orig")[..., :3]
    ao = np.clip(_px("cv2_ao")[..., 0], 0.0, 1.0)

    H, W = cls.shape
    albedo = np.zeros((H, W, 3), np.float32)
    rough = np.full((H, W), 0.75, np.float32)
    metal = np.zeros((H, W), np.float32)
    height = np.zeros((H, W), np.float32)

    # --- base per class
    for c, (alb, rg, mt) in CLASS_PBR.items():
        m = cls == c
        if not m.any():
            continue
        if alb is None:
            albedo[m] = orig[m]
        else:
            albedo[m] = alb
        rough[m] = rg
        metal[m] = mt
    bg = cls < 0
    albedo[bg] = CLASS_PBR[B.C_LOWER][0]

    # --- CC0 grain sources (Poly Haven leather_white / leather_red_02), mip-filtered to texel density
    lw_disp = _mips(_gray("leather_white_Displacement"))
    lw_rough = _mips(_gray("leather_white_Rough"))
    lr_disp = _mips(_gray("leather_red_02_Displacement"))
    lr_rough = _mips(_gray("leather_red_02_Rough"))
    noise = _mips(_smooth_noise(256, 9.0))
    noise_hi = _mips(_smooth_noise(256, 40.0))

    def grain(src_d, src_r, mask, tile, dens, amp_mm, rough_amp):
        if not mask.any():
            return
        P = pos[mask]
        N = nrm[mask]
        d = _tri(src_d, P, N, tile, dens)
        r = _tri(src_r, P, N, tile, dens)
        height[mask] += (d - d.mean()) * amp_mm * 2.0
        rough[mask] += (r - r.mean()) * rough_amp

    grain(lw_disp, lw_rough, cls == B.C_UPPER, 0.40, 470.0, 0.16, 0.10)
    grain(lw_disp, lw_rough, cls == B.C_HOOD, 0.35, 470.0, 0.10, 0.08)
    grain(lr_disp, lr_rough, cls == B.C_LOWER, 0.30, 500.0, 0.34, 0.14)
    grain(lr_disp, lr_rough, cls == B.C_GRAPHITE, 0.22, 460.0, 0.12, 0.10)
    grain(lw_disp, lw_rough, cls == B.C_LEATHER, 0.16, 980.0, 0.22, 0.16)
    grain(lw_disp, lw_rough, cls == B.C_VINYL, 0.25, 500.0, 0.15, 0.10)

    # --- low-frequency tonal / roughness variation (kills the flat CG look)
    lf = _tri(noise, pos, nrm, 0.9, 400.0) - 0.5
    hf = _tri(noise_hi, pos, nrm, 0.35, 400.0) - 0.5
    plast = np.isin(cls, [B.C_UPPER, B.C_LOWER, B.C_HOOD, B.C_GRAPHITE, B.C_SATIN, B.C_VINYL, B.C_LEATHER])
    albedo[plast] *= (1.0 + 0.10 * lf[plast])[:, None]
    rough[plast] += 0.05 * hf[plast]

    # --- brushed metal: concentric (spun) on the wheel, horizontal streaks elsewhere
    mm = cls == B.C_METAL
    if mm.any():
        streak = _smooth_noise(4096, 900.0)[0]
        streak = (streak - streak.mean()) / max(streak.std(), 1e-6)
        rel = pos - np.array(S.WHEEL_PIVOT, np.float32)
        ax = np.array(S.STEER_AXIS, np.float32)
        a = rel @ ax
        radial = np.linalg.norm(rel - a[..., None] * ax, axis=-1)
        on_wheel = (np.linalg.norm(rel, axis=-1) < 0.30) & (np.abs(a) < 0.08)
        coord = np.where(on_wheel, radial, pos[..., 2] + 0.07 * pos[..., 0])
        idx = ((coord * 4000.0) % 4096).astype(np.int64)
        s = streak[idx]
        rough[mm] = 0.24 + 0.03 * s[mm]
        albedo[mm] *= (1.0 + 0.03 * s[mm])[:, None]
        height[mm] += 0.004 * s[mm]

    # --- steering wheel leather: stitched seam + grip shine at 10h / 2h
    lm = (cls == B.C_LEATHER) & (np.abs(rv) < 0.2)
    if lm.any():
        av = np.abs(rv)
        row = np.exp(-((av - 0.0028) / 0.00080) ** 2)
        arc = 0.240 * theta / stitch_pitch
        phase = arc + np.sign(rv) * (av - 0.0028) / stitch_pitch * 2.2
        dash = ((phase % 1.0) < 0.64).astype(np.float32)
        stitch = np.clip(row * dash * 1.4, 0.0, 1.0)
        groove = np.exp(-(av / 0.0008) ** 2)
        stitch_col = 0.30
        sl = lm & (stitch > 0.01)
        albedo[sl] = albedo[sl] * (1.0 - stitch[sl, None]) + stitch_col * stitch[sl, None]
        rough[sl] = rough[sl] * (1.0 - stitch[sl]) + 0.72 * stitch[sl]
        height[lm] += 0.35 * stitch[lm] - 0.55 * groove[lm]
        albedo[lm] *= (1.0 - 0.55 * groove[lm])[:, None]
        th = theta % (2.0 * np.pi)
        shine = (np.exp(-(_angdiff(th, math.radians(30.0)) / math.radians(24.0)) ** 2)
                 + np.exp(-(_angdiff(th, math.radians(150.0)) / math.radians(24.0)) ** 2)
                 + 0.45 * np.exp(-(_angdiff(th, math.radians(-5.0)) / math.radians(18.0)) ** 2)
                 + 0.45 * np.exp(-(_angdiff(th, math.radians(185.0)) / math.radians(18.0)) ** 2))
        shine = np.clip(shine, 0.0, 1.0) * (1.0 - 0.6 * groove)
        rough[lm] -= 0.20 * shine[lm]
        albedo[lm] *= (1.0 - 0.10 * shine[lm])[:, None]

    # --- round 2: black leather driver seat (grain, sheen, entry-bolster wear) + stitched seams
    st = cls == C_SEAT
    ss = cls == C_SEAT_SEAM
    if st.any() or ss.any():
        seat = st | ss
        grain(lw_disp, lw_rough, seat, 0.20, 550.0, 0.20, 0.14)
        albedo[seat] *= (1.0 + 0.12 * lf[seat])[:, None]
        # wear-shine on the left (entry) bolster: smoother, slightly lighter, mottled
        wear = seat & (pos[..., 0] < -0.80) & (nrm[..., 2] > -0.2)
        mott = np.clip(0.6 + 0.8 * hf, 0.0, 1.0)
        rough[wear] -= 0.26 * mott[wear]
        albedo[wear] *= (1.0 + 0.30 * mott[wear])[:, None]
        # convex leather edges catch light (piping roll)
        e2 = np.clip((0.995 - edge_dot) / 0.04, 0.0, 1.0)
        rough[st] -= 0.08 * e2[st]
        albedo[st] *= (1.0 + 0.25 * e2[st])[:, None]
        # grey stitches on the seam walls (not in the groove bottom)
        p = 0.0062
        dsh = (((pos[..., 0] / p) % 1.0 < 0.62) ^ ((pos[..., 1] / p) % 1.0 < 0.62) ^ ((pos[..., 2] / p) % 1.0 < 0.62))
        wall = _smoothstep(0.42, 0.62, ao)
        stitch = ss & dsh & (wall > 0.15)
        k_s = np.clip(1.2 * wall, 0.0, 1.0)
        albedo[stitch] = albedo[stitch] * (1.0 - k_s[stitch, None]) + 0.30 * k_s[stitch, None]
        rough[stitch] = 0.72
        height[stitch] += 0.25

    # --- rubber pedal pad ribs
    rb = cls == B.C_RUBBER
    if rb.any():
        rib = 0.5 + 0.5 * np.cos(2.0 * np.pi * (pos[..., 2] * 0.74 + pos[..., 1] * 0.67) / 0.007)
        height[rb] += 0.55 * rib[rb]

    # --- panel shut lines (world-space cut planes, driver-facing fascia & A-pillar trims)
    fascia = (cls == B.C_LOWER) & (pos[..., 1] > 5.0) & (nrm[..., 1] < -0.30)
    seams = []
    seams.append((fascia & (pos[..., 0] > -1.15) & (pos[..., 0] < 0.40), np.abs(pos[..., 2] - 1.300)))
    for xs in (-0.985, -0.295):
        seams.append((fascia & (pos[..., 2] > 1.02) & (pos[..., 2] < 1.30), np.abs(pos[..., 0] - xs)))
    pillar = (cls == B.C_LOWER) & (pos[..., 0] < -1.02) & (pos[..., 1] > 4.75)
    for zs in (1.775, 2.360):
        seams.append((pillar, np.abs(pos[..., 2] - zs)))
    console = (cls == B.C_LOWER) & (pos[..., 0] < -0.80) & (pos[..., 1] > 4.40) & (pos[..., 1] < 5.20) & (nrm[..., 2] > 0.55) & (pos[..., 2] < 1.60)
    seams.append((console, np.abs(pos[..., 0] + 1.075)))
    seams.append((console, np.abs(pos[..., 1] - 4.62)))
    for msk, dist in seams:
        g = np.exp(-(dist / 0.0016) ** 2) * msk
        halo = np.exp(-(dist / 0.0060) ** 2) * msk
        albedo *= np.clip(1.0 - 0.85 * g - 0.22 * halo, 0.05, 1.0)[..., None]
        height -= 1.1 * g
        rough += 0.05 * g

    # --- edge wear on convex plastic edges (bevel-vs-true normal), only where open (AO high)
    edge = np.clip((0.992 - edge_dot) / 0.05, 0.0, 1.0) * _smoothstep(0.78, 0.92, ao)
    ew = plast & (cls != B.C_LEATHER)
    albedo[ew] *= (1.0 + 0.45 * edge[ew])[:, None]
    rough[ew] -= 0.12 * edge[ew]

    # --- dust in crevices / corners (new but used)
    dusty = np.isin(cls, [B.C_UPPER, B.C_LOWER, B.C_HOOD, B.C_GRAPHITE, B.C_SATIN, B.C_FLOOR, B.C_VINYL])
    upf = np.clip(nrm[..., 2], 0.0, 1.0)
    dmask = _smoothstep(0.86, 0.45, ao) * (0.55 + 0.45 * (lf + 0.5)) * (0.45 + 0.55 * upf)
    dust_col = np.array([0.090, 0.084, 0.074], np.float32)
    k = (0.50 * dmask)[..., None] * dusty[..., None]
    albedo = albedo * (1.0 - k) + dust_col * k
    rough += 0.10 * dmask * dusty

    # --- floor / driver step scuffs (walking direction ~ Y)
    fl = cls == B.C_FLOOR
    if fl.any():
        P2 = pos.copy()
        P2[..., 0] *= 6.0
        sc = _tri(noise_hi, P2, nrm, 0.5, 300.0)
        scuff = _smoothstep(0.62, 0.80, sc) * fl
        albedo = albedo * (1.0 - 0.30 * scuff[..., None]) + 0.11 * 0.30 * scuff[..., None]
        rough += 0.12 * scuff

    # --- AO into albedo (gentle direct shading) + ORM.R (ambient, clamped >=0.65 to prevent Sunset crush)
    albedo *= (0.45 + 0.55 * np.power(ao, 1.0))[..., None]

    # --- reserved right strip (u > 0.9685, 65 px): lower half = panel-gap cross-profile for the
    #     seam strips (light chamfer | near-black gap | light chamfer), upper half = hidden charcoal
    uu = (np.arange(W) + 0.5) / W
    vv = (np.arange(H) + 0.5) / H
    U2 = np.broadcast_to(uu[None, :], (H, W))
    V2 = np.broadcast_to(vv[:, None], (H, W))
    strip = U2 > 0.9685
    prof = strip & (V2 < 0.5)
    hid = strip & (V2 >= 0.5)
    dark = prof & (U2 >= 0.9755) & (U2 <= 0.9935)   # round 2b: 75 % dark core, thin chamfer highlights
    hil = prof & ~dark
    albedo[hid] = CLASS_PBR[B.C_LOWER][0]
    rough[hid] = 0.75
    albedo[hil] = 0.105
    rough[hil] = 0.45
    albedo[dark] = 0.0030
    rough[dark] = 0.95
    metal[strip] = 0.0
    height[strip] = 0.0
    ao_out = np.where(hid | hil, 1.0, np.where(dark, 0.25, 0.65 + 0.35 * ao))

    rough = np.clip(rough, 0.18, 0.97)
    metal = np.clip(metal, 0.0, 1.0)
    stats = {
        "albedo_srgb_mean": {int(c): float(_lin2srgb(albedo[cls == c]).mean() * 255) for c in CLASS_PBR if (cls == c).any()},
        "rough_mean": {int(c): round(float(rough[cls == c].mean()), 3) for c in CLASS_PBR if (cls == c).any()},
        "ao_mean": round(float(ao.mean()), 3),
    }
    if write:
        _write("cv2_albedo", np.dstack([_lin2srgb(albedo), np.ones((H, W), np.float32)]), float_buf=False, cs="sRGB")
        _write("cv2_orm", np.dstack([ao_out, rough, metal, np.ones((H, W), np.float32)]), float_buf=False, cs="Non-Color")
        _write("cv2_height", np.dstack([height, height, height, np.ones((H, W), np.float32)]), float_buf=True, cs="Non-Color")
    return stats


def _write(name, arr, float_buf, cs):
    h, w = arr.shape[:2]
    im = bpy.data.images.get(name)
    if im is not None and (im.size[0] != w or im.is_float != float_buf):
        bpy.data.images.remove(im)
        im = None
    if im is None:
        im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=float_buf)
    im.colorspace_settings.name = cs
    im.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    im.update()
    return im
