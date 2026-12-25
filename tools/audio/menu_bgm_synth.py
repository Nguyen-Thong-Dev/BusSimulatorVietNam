#!/usr/bin/env python3
"""Modern Electronic / Melodic Deep House / Future-Pop Synthesizer Engine v3 (Bus Simulator Viet Nam).

100% pure mathematical/DSP electronic synthesis in Python + NumPy (zero external samples,
zero third-party copyrighted audio, ZERO guitars). Styled after modern AAA mobile vehicle
simulator soundtracks (Truck Simulator: Ultimate - sleek, inspiring, confident, modern):
  - Wide 7-voice Supersaw Atmospheric Pads with true tempo-synced Sidechain Pumping
  - Glossy Filter-Swept Stereo Synth Plucks & Arpeggios (Deadmau5 / Progressive House style)
  - Thick Modern Electronic Sub-Bass & Warm Pluck Bass (mono-safe sub + harmonic warmth)
  - Crisp Modern House Piano / Electric Keys (warm spacious mid-register, never squeaky)
  - Sleek Electronic Drum Machine (punchy 4x4 house kick, wide clap, crisp finger-snap,
    tight snare, metallic 16th closed/open hi-hats, stereo riser sweeps & sub drop impacts)
  - Lush Wide Stereo Plate/Hall Reverb, Dotted-8th Stereo Delay & Clean Mastering
"""

from __future__ import annotations

import math
import wave
from typing import Optional, Sequence, Tuple

import numpy as np

SR = 44100
TWO_PI = 2.0 * math.pi


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def pan_gains(pan: float) -> Tuple[float, float]:
    p = max(-1.0, min(1.0, pan))
    ang = (p + 1.0) * (math.pi * 0.25)
    return math.cos(ang), math.sin(ang)


def mix_stereo(buf: np.ndarray, mono: np.ndarray, start_s: float, gain: float = 1.0, pan: float = 0.0) -> None:
    idx = int(round(start_s * SR))
    if idx >= buf.shape[1] or mono.size == 0:
        return
    src_start = 0
    if idx < 0:
        src_start = -idx
        idx = 0
    length = min(buf.shape[1] - idx, mono.size - src_start)
    if length <= 0:
        return
    seg = mono[src_start : src_start + length]
    gl, gr = pan_gains(pan)
    buf[0, idx : idx + length] += seg * (gain * gl)
    buf[1, idx : idx + length] += seg * (gain * gr)


def mix_stereo_pair(buf: np.ndarray, stereo: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    idx = int(round(start_s * SR))
    if idx >= buf.shape[1] or stereo.shape[1] == 0:
        return
    src_start = 0
    if idx < 0:
        src_start = -idx
        idx = 0
    length = min(buf.shape[1] - idx, stereo.shape[1] - src_start)
    if length <= 0:
        return
    buf[:, idx : idx + length] += stereo[:, src_start : src_start + length] * gain


def fft_eq_filter(
    audio: np.ndarray,
    hp_hz: float = 0.0,
    lp_hz: float = 0.0,
    peaks: Optional[Sequence[Tuple[float, float, float]]] = None,
    tilt_db: float = 0.0,
) -> np.ndarray:
    is_stereo = audio.ndim == 2
    n = audio.shape[-1]
    if n < 16:
        return audio.copy()
    nfft = 1 << (n - 1).bit_length()
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    resp = np.ones_like(freqs, dtype=np.float64)

    if hp_hz > 1.0:
        r = np.maximum(freqs, 1e-4) / hp_hz
        resp *= (r ** 2) / np.sqrt(1.0 + r ** 4)
        resp[0] = 0.0
    if lp_hz > 10.0:
        r = freqs / lp_hz
        resp *= 1.0 / np.sqrt(1.0 + r ** 4)
    if peaks:
        for fc, gdb, q in peaks:
            if abs(gdb) < 0.01 or fc <= 0.0:
                continue
            bw = max(fc / max(q, 0.2), 10.0)
            bell = np.exp(-0.5 * ((freqs - fc) / bw) ** 2)
            resp *= 10.0 ** ((gdb * bell) / 20.0)
    if abs(tilt_db) > 0.01:
        octaves = np.log2(np.maximum(freqs, 20.0) / 1000.0)
        resp *= 10.0 ** ((tilt_db * np.clip(octaves / 4.0, -1.0, 1.0)) / 20.0)

    if is_stereo:
        out = np.zeros_like(audio, dtype=np.float64)
        for ch in range(audio.shape[0]):
            out[ch] = np.fft.irfft(np.fft.rfft(audio[ch], n=nfft) * resp, n=nfft)[:n]
        return out
    return np.fft.irfft(np.fft.rfft(audio, n=nfft) * resp, n=nfft)[:n]


def apply_sidechain_duck(
    audio: np.ndarray,
    kick_times_s: Sequence[float],
    depth: float = 0.62,
    release_s: float = 0.16,
    attack_s: float = 0.006,
) -> np.ndarray:
    """Authentic EDM / Melodic Deep House sidechain pumping synced to exact kick hits."""
    n = audio.shape[-1]
    env = np.ones(n, dtype=np.float64)
    att_n = max(1, int(round(attack_s * SR)))
    rel_n = max(1, int(round(release_s * SR)))
    att_curve = np.linspace(0.0, 1.0, att_n, dtype=np.float64)
    # Smooth curved recovery back to 1.0
    rel_t = np.linspace(0.0, 1.0, rel_n, dtype=np.float64)
    rel_curve = (1.0 - rel_t) ** 1.65

    for kt in kick_times_s:
        idx = int(round(kt * SR))
        if idx >= n:
            continue
        # Quick dip into duck
        a_start = max(0, idx - att_n)
        a_len = idx - a_start
        if a_len > 0:
            duck_a = 1.0 - depth * att_curve[att_n - a_len :]
            env[a_start:idx] = np.minimum(env[a_start:idx], duck_a)
        # Curved pumping release
        r_end = min(n, idx + rel_n)
        r_len = r_end - idx
        if r_len > 0:
            duck_r = 1.0 - depth * rel_curve[:r_len]
            env[idx:r_end] = np.minimum(env[idx:r_end], duck_r)

    if audio.ndim == 2:
        out = audio.copy()
        out[0] *= env
        out[1] *= env
        return out
    return audio * env


def make_plate_hall_ir(rt60_s: float = 1.65, pre_delay_ms: float = 18.0, damping_hz: float = 4800.0, seed: int = 301) -> np.ndarray:
    """Unit-energy lush modern electronic stereo plate/hall reverb IR."""
    rng = np.random.default_rng(seed)
    ir_len = int(round((rt60_s * 1.10 + pre_delay_ms / 1000.0) * SR))
    t = np.arange(ir_len, dtype=np.float64) / SR
    pre = pre_delay_ms / 1000.0
    ir = np.zeros((2, ir_len), dtype=np.float64)

    for td, amp in [(0.010, 0.28), (0.019, -0.20), (0.031, 0.14), (0.046, -0.10)]:
        idx = int(round(td * SR))
        if idx < ir_len:
            ir[0, idx] += amp
    for td, amp in [(0.013, -0.26), (0.023, 0.21), (0.036, -0.13), (0.052, 0.09)]:
        idx = int(round(td * SR))
        if idx < ir_len:
            ir[1, idx] += amp

    tau = rt60_s / 6.907755
    tail_t = np.maximum(0.0, t - pre)
    env = np.where(t >= pre, np.exp(-tail_t / tau) * (1.0 - np.exp(-tail_t / 0.024)), 0.0)
    for ch in range(2):
        noise = rng.standard_normal(ir_len)
        warm = fft_eq_filter(noise, hp_hz=220.0, lp_hz=damping_hz) * env
        shimmer = fft_eq_filter(noise, hp_hz=damping_hz * 0.8, lp_hz=9800.0) * (env ** 1.75) * 0.34
        ir[ch] += (warm + shimmer) * 0.016
        energy = math.sqrt(float(np.sum(ir[ch] ** 2)) + 1e-12)
        ir[ch] /= max(energy, 1e-6)
    return ir


def apply_stereo_reverb(audio: np.ndarray, ir: np.ndarray, wet: float = 0.24, dry: float = 1.0) -> np.ndarray:
    n = audio.shape[1]
    m = ir.shape[1]
    nfft = 1 << (n + m - 2).bit_length()
    out = np.zeros_like(audio, dtype=np.float64)
    for ch in range(2):
        conv = np.fft.irfft(np.fft.rfft(audio[ch], n=nfft) * np.fft.rfft(ir[ch], n=nfft), n=nfft)[:n]
        out[ch] = dry * audio[ch] + wet * conv
    return out


def apply_stereo_delay(
    audio: np.ndarray,
    delay_l_s: float,
    delay_r_s: float,
    feedback: float = 0.32,
    wet: float = 0.22,
    lp_hz: float = 3600.0,
) -> np.ndarray:
    n = audio.shape[1]
    dl = int(round(delay_l_s * SR))
    dr = int(round(delay_r_s * SR))
    wet_buf = np.zeros_like(audio, dtype=np.float64)
    src = fft_eq_filter(audio, hp_hz=260.0, lp_hz=lp_hz)
    gain = 1.0
    for tap in range(1, 6):
        off_l = dl * tap
        off_r = dr * tap
        if off_l < n:
            wet_buf[0, off_l:] += src[0 if tap % 2 == 1 else 1, : n - off_l] * gain
        if off_r < n:
            wet_buf[1, off_r:] += src[1 if tap % 2 == 1 else 0, : n - off_r] * gain
        gain *= feedback
    return audio + wet * wet_buf


# ---------------------------------------------------------------------------
# Modern Electronic Drum Machine + Risers & Impacts
# ---------------------------------------------------------------------------

def synth_house_kick(vel: float = 0.94, deep: bool = True) -> np.ndarray:
    """Clean, deep, tight modern Melodic House / Electronic kick drum."""
    dur = 0.24
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f_hi = 150.0 if deep else 175.0
    f_lo = 46.0 if deep else 50.0
    freq = f_lo + (f_hi - f_lo) * np.exp(-t / 0.019)
    ph = np.cumsum(TWO_PI * freq / SR)
    sub = np.sin(ph) * np.exp(-t / 0.088)
    punch = 0.30 * np.sin(TWO_PI * 102.0 * t) * np.exp(-t / 0.022)
    click = 0.26 * np.sin(TWO_PI * 2400.0 * t) * np.exp(-t / 0.0022)
    sig = np.tanh((sub + punch + click) * 1.32) * (1.0 - np.exp(-t / 0.0008))
    pk = float(np.max(np.abs(sig)))
    return (sig / max(pk, 1e-6)) * vel


def synth_house_clap(vel: float = 0.78, seed: int = 12) -> np.ndarray:
    """Wide, crisp modern electronic pop/house handclap ([2, N])."""
    rng = np.random.default_rng(seed)
    dur = 0.19
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((2, n), dtype=np.float64)
    for ch in range(2):
        noise = fft_eq_filter(rng.standard_normal(n), hp_hz=850.0, lp_hz=6800.0, peaks=[(1850.0, 3.0, 1.3)])
        noise /= max(float(np.max(np.abs(noise))), 1e-6)
        env = np.zeros(n, dtype=np.float64)
        for k, off in enumerate([0.000, 0.0075 + ch * 0.0014, 0.0155 - ch * 0.0010, 0.0225]):
            dt = np.maximum(0.0, t - off)
            env += np.where(t >= off, (0.68 if k < 3 else 1.0) * np.exp(-dt / (0.0048 if k < 3 else 0.042)), 0.0)
        out[ch] = noise * env
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * vel


def synth_finger_snap(vel: float = 0.68, seed: int = 18) -> np.ndarray:
    """Sleek modern Future-Pop / Chill-House stereo finger snap ([2, N])."""
    rng = np.random.default_rng(seed)
    dur = 0.10
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((2, n), dtype=np.float64)
    for ch in range(2):
        # Iconic resonant 2.3 kHz snap pop + crisp 4.5 kHz transient
        pop = 0.72 * np.sin(TWO_PI * (2250.0 + ch * 80.0) * t) * np.exp(-t / 0.009)
        air = fft_eq_filter(rng.standard_normal(n), hp_hz=1800.0, lp_hz=7200.0)
        air /= max(float(np.max(np.abs(air))), 1e-6)
        off = 0.006 * ch
        dt = np.maximum(0.0, t - off)
        env = np.where(t >= off, np.exp(-dt / 0.014) * (1.0 - np.exp(-dt / 0.001)), 0.0)
        out[ch] = (pop + 0.65 * air) * env
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * vel


def synth_tight_snare(vel: float = 0.74, seed: int = 21) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.15
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f = 195.0 + 90.0 * np.exp(-t / 0.010)
    shell = 0.68 * np.sin(np.cumsum(TWO_PI * f / SR)) * np.exp(-t / 0.028)
    snap = fft_eq_filter(rng.standard_normal(n), hp_hz=1800.0, lp_hz=10000.0)
    snap /= max(float(np.max(np.abs(snap))), 1e-6)
    snap *= np.exp(-t / 0.044)
    sig = np.tanh((shell + 0.85 * snap) * 1.2)
    pk = float(np.max(np.abs(sig)))
    return (sig / max(pk, 1e-6)) * vel


def synth_house_hihat(vel: float = 0.40, open_hat: bool = False, seed: int = 33) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.24 if open_hat else 0.048
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    metal = np.zeros(n, dtype=np.float64)
    for fm in [3450.0, 4620.0, 5810.0, 7240.0, 8950.0, 10800.0]:
        metal += np.sign(np.sin(TWO_PI * fm * t + rng.uniform(0.0, TWO_PI)))
    metal = fft_eq_filter(metal / 6.0, hp_hz=6800.0, lp_hz=14500.0)
    air = fft_eq_filter(rng.standard_normal(n), hp_hz=7200.0, lp_hz=15000.0)
    air /= max(float(np.max(np.abs(air))), 1e-6)
    sig = (0.28 * metal + 0.72 * air) * (1.0 - np.exp(-t / 0.0010)) * np.exp(-t / (0.072 if open_hat else 0.011))
    pk = float(np.max(np.abs(sig)))
    return (sig / max(pk, 1e-6)) * vel


def synth_riser_sweep(dur_s: float, vel: float = 0.34, seed: int = 88) -> np.ndarray:
    """Glossy stereo white-noise upward filter sweep riser before Drop/Chorus ([2, N])."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    prog = t / max(dur_s, 1e-6)  # 0 -> 1
    out = np.zeros((2, n), dtype=np.float64)
    # Crossfade 4 rising frequency bands for silky continuous upward filter sweep!
    bands = [(300.0, 900.0), (800.0, 2200.0), (1900.0, 5200.0), (4200.0, 11500.0)]
    centers = [0.18, 0.45, 0.72, 0.94]
    for ch in range(2):
        w = rng.standard_normal(n)
        acc = np.zeros(n, dtype=np.float64)
        for (lo, hi), c in zip(bands, centers):
            b = fft_eq_filter(w, hp_hz=lo, lp_hz=hi)
            b /= max(math.sqrt(float(np.mean(b ** 2)) + 1e-12), 1e-6)
            weight = np.exp(-0.5 * ((prog - c) / 0.24) ** 2)
            acc += b * weight
        # Exponential crescendo right to the drop edge, clean cut at end
        env = (prog ** 2.2) * np.clip((1.0 - prog) / 0.015, 0.0, 1.0)
        out[ch] = acc * env
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * vel


def synth_drop_impact(vel: float = 0.50, seed: int = 91) -> np.ndarray:
    """Smooth modern electronic sub-boom + airy shimmer on Chorus/Drop beat 1 ([2, N])."""
    rng = np.random.default_rng(seed)
    dur = 1.4
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f = 42.0 + 48.0 * np.exp(-t / 0.08)
    sub = np.sin(np.cumsum(TWO_PI * f / SR)) * np.exp(-t / 0.42) * (1.0 - np.exp(-t / 0.008))
    out = np.zeros((2, n), dtype=np.float64)
    for ch in range(2):
        air = fft_eq_filter(rng.standard_normal(n), hp_hz=2600.0, lp_hz=11000.0)
        air /= max(float(np.max(np.abs(air))), 1e-6)
        out[ch] = 0.72 * sub + 0.48 * air * np.exp(-t / 0.38) * (1.0 - np.exp(-t / 0.005))
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * vel


# ---------------------------------------------------------------------------
# Modern Electronic Synths (ZERO Guitar, ZERO Cheesy Arcade Whistles!)
# ---------------------------------------------------------------------------

def synth_electronic_pluck(
    midi: float,
    dur_s: float,
    vel: float = 0.80,
    brightness: float = 0.75,
    pan: float = 0.0,
    seed: int = 1,
) -> np.ndarray:
    """Signature Deadmau5 / Progressive House / Truck Sim Ultimate stereo filter-swept synth pluck!

    4 slightly detuned warm saw voices whose upper harmonics sweep closed rapidly after attack,
    giving that sleek, glassy, expensive AAA electronic sound.
    """
    rng = np.random.default_rng(seed)
    rel_s = min(0.32, max(0.10, dur_s * 0.45))
    n = int(round((dur_s + rel_s) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    nyq = SR * 0.42

    detunes = [-10.0, -3.5, 3.5, 10.0]
    pans = [pan - 0.34, pan - 0.12, pan + 0.12, pan + 0.34]
    out = np.zeros((2, n), dtype=np.float64)

    # Filter-envelope speed: fast crisp snap on harmonics k >= 2
    max_h = int(round(6 + 10 * brightness))
    for dc, pn in zip(detunes, pans):
        f = f0 * (2.0 ** (dc / 1200.0))
        ph0 = rng.uniform(0.0, TWO_PI)
        v = np.zeros(n, dtype=np.float64)
        for k in range(1, max_h + 1):
            if f * k >= nyq:
                break
            # Classic resonant LP filter pluck envelope: high harmonics open at t=0 then sweep shut!
            k_tau = max(0.018, (0.28 + 0.20 * brightness) / (k ** 1.18))
            amp = (1.0 / (k ** 0.92)) * (1.0 if k == 1 else (0.25 + 0.75 * brightness))
            v += amp * np.sin(TWO_PI * f * k * t + ph0 * k) * np.exp(-t / k_tau)
        gl, gr = pan_gains(pn)
        out[0] += v * gl
        out[1] += v * gr

    out /= 4.0
    att = 1.0 - np.exp(-t / 0.0022)
    rel = np.ones(n, dtype=np.float64)
    rel_idx = int(round(dur_s * SR))
    if rel_idx < n:
        rt = np.arange(n - rel_idx, dtype=np.float64) / SR
        rel[rel_idx:] = np.exp(-rt / (rel_s * 0.32))
    env = att * rel * (0.35 + 0.65 * vel)
    out[0] *= env
    out[1] *= env
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * (0.45 + 0.55 * vel)


def synth_supersaw_pad(
    midis: Sequence[float],
    dur_s: float,
    vel: float = 0.65,
    brightness: float = 0.55,
    attack_s: float = 0.32,
    release_s: float = 0.65,
    seed: int = 44,
) -> np.ndarray:
    """Lush wide 7-voice stereo Supersaw atmospheric chord pad ([2, N])."""
    rng = np.random.default_rng(seed)
    n = int(round((dur_s + release_s) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((2, n), dtype=np.float64)
    nyq = SR * 0.42

    detunes = [-15.0, -9.0, -4.0, 0.0, 4.0, 9.0, 15.0]
    pans = [-0.82, -0.54, -0.24, 0.0, 0.24, 0.54, 0.82]
    max_h = 6 if brightness < 0.5 else 9

    for m in midis:
        f_base = midi_to_hz(m)
        for dc, pn in zip(detunes, pans):
            f = f_base * (2.0 ** (dc / 1200.0))
            ph0 = rng.uniform(0.0, TWO_PI)
            v = np.zeros(n, dtype=np.float64)
            for k in range(1, max_h + 1):
                if f * k >= nyq:
                    break
                v += (1.0 / (k ** (1.35 - 0.35 * brightness))) * np.sin(TWO_PI * f * k * t + ph0 * k)
            gl, gr = pan_gains(pn)
            out[0] += v * gl
            out[1] += v * gr

    out /= max(len(midis) * len(detunes) * 0.45, 1.0)
    att = np.clip(t / max(attack_s, 0.02), 0.0, 1.0)
    att = att * att * (3.0 - 2.0 * att)
    rel = np.ones(n, dtype=np.float64)
    rel_idx = int(round(dur_s * SR))
    if rel_idx < n:
        rt = np.arange(n - rel_idx, dtype=np.float64) / SR
        rel[rel_idx:] = np.exp(-rt / (release_s * 0.35))
    env = att * rel * vel
    out[0] *= env
    out[1] *= env
    return out


def synth_electronic_bass(midi: float, dur_s: float, vel: float = 0.88, style: str = "deep_house") -> np.ndarray:
    """Thick modern electronic sub + analog filter bass (mono, super clean & warm!)."""
    rel_s = 0.07
    n = int(round((dur_s + rel_s) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    ph = TWO_PI * f0 * t

    if style == "reese_warm":
        # Smooth modern deep-house warm sub + detuned Reese mid shimmer
        ph2 = TWO_PI * (f0 * 1.0045) * t + 0.9
        env_m = 0.35 + 0.65 * np.exp(-t / 0.22)
        sig = (
            1.00 * np.sin(ph)
            + 0.44 * (np.sin(2.0 * ph) + np.sin(2.0 * ph2)) * 0.5 * env_m
            + 0.24 * (np.sin(3.0 * ph) + np.sin(3.0 * ph2)) * 0.5 * env_m
            + 0.12 * np.sin(4.0 * ph) * np.exp(-t / 0.12)
        )
    elif style == "prog_rolling":
        # Punchy 16th-note progressive house bass pluck
        env_m = np.exp(-t / 0.075)
        sig = (
            1.00 * np.sin(ph)
            + 0.55 * np.sin(2.0 * ph) * (0.35 + 0.65 * env_m)
            + 0.36 * np.sin(3.0 * ph) * env_m
            + 0.22 * np.sin(4.0 * ph) * np.exp(-t / 0.045)
            + 0.12 * np.sin(5.0 * ph) * np.exp(-t / 0.030)
        )
    else:  # deep_house iconic rubbery warm FM bass
        fm_env = 1.15 * np.exp(-t / 0.085)
        sig = (
            1.00 * np.sin(ph + fm_env * np.sin(2.0 * ph))
            + 0.42 * np.sin(2.0 * ph) * (0.40 + 0.60 * np.exp(-t / 0.12))
            + 0.18 * np.sin(3.0 * ph) * np.exp(-t / 0.08)
        )

    sig = np.tanh(sig * 1.18) / 1.18
    att = 1.0 - np.exp(-t / 0.003)
    rel = np.ones(n, dtype=np.float64)
    rel_idx = int(round(dur_s * SR))
    if rel_idx < n:
        rt = np.arange(n - rel_idx, dtype=np.float64) / SR
        rel[rel_idx:] = np.exp(-rt / 0.028)
    pk = float(np.max(np.abs(sig)))
    return (sig / max(pk, 1e-6)) * att * rel * vel


def synth_house_piano(midi: float, dur_s: float, vel: float = 0.80, pan: float = 0.0) -> np.ndarray:
    """Clean, glossy modern acoustic-house piano (warm mid-register, bright attack, stereo [2, N])."""
    rel_s = min(0.65, max(0.18, dur_s * 0.40))
    n = int(round((dur_s + rel_s) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    nyq = SR * 0.43

    # Piano string stiffness inharmonicity + rapid high-partial hammer decay
    sig = np.zeros(n, dtype=np.float64)
    b_stiff = 0.00014
    tau_base = max(0.45, 2.2 - (midi - 48.0) * 0.025)
    for k in range(1, 11):
        inh = math.sqrt(1.0 + b_stiff * k * k)
        if f0 * k * inh >= nyq:
            break
        amp = (1.0 / (k ** (1.28 - 0.15 * vel))) * (1.0 if k <= 4 else 0.75)
        tau_k = tau_base / (k ** 1.15)
        sig += amp * np.sin(TWO_PI * f0 * k * inh * t) * np.exp(-t / tau_k)
    # Crisp felt hammer transient
    sig += 0.10 * vel * np.sin(TWO_PI * 1450.0 * t) * np.exp(-t / 0.005)
    sig = np.tanh(sig * 1.12) / 1.12

    att = 1.0 - np.exp(-t / 0.0025)
    rel = np.ones(n, dtype=np.float64)
    rel_idx = int(round(dur_s * SR))
    if rel_idx < n:
        rt = np.arange(n - rel_idx, dtype=np.float64) / SR
        rel[rel_idx:] = np.exp(-rt / (rel_s * 0.28))
    sig *= att * rel * (0.35 + 0.65 * vel)
    pk = float(np.max(np.abs(sig)))
    sig = (sig / max(pk, 1e-6)) * (0.45 + 0.55 * vel)

    gl, gr = pan_gains(pan)
    out = np.zeros((2, n), dtype=np.float64)
    out[0] = sig * gl
    out[1] = sig * gr
    return out


def synth_warm_lead_pluck(
    midi: float,
    dur_s: float,
    vel: float = 0.78,
    pan: float = 0.0,
    style: str = "kygo_bell",
    seed: int = 5,
) -> np.ndarray:
    """Spacious, classy modern electronic melody voice (warm glassy pluck / vocal-like pad lead)."""
    rng = np.random.default_rng(seed)
    rel_s = 0.35
    n = int(round((dur_s + rel_s) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)

    if style == "future_lead":
        # Lush detuned warm octave-layered progressive lead (NO thin whistle!)
        out = np.zeros((2, n), dtype=np.float64)
        for dc, pn in [(-11.0, pan - 0.38), (-4.0, pan - 0.14), (4.0, pan + 0.14), (11.0, pan + 0.38)]:
            f = f0 * (2.0 ** (dc / 1200.0))
            ph0 = rng.uniform(0.0, TWO_PI)
            b_env = 0.32 + 0.68 * np.exp(-t / 0.16)
            v = (
                1.00 * np.sin(TWO_PI * f * t + ph0)
                + 0.42 * np.sin(TWO_PI * 0.5 * f * t + ph0)  # warm sub-octave thickness!
                + 0.46 * np.sin(TWO_PI * 2.0 * f * t + ph0 * 2.0) * b_env
                + 0.22 * np.sin(TWO_PI * 3.0 * f * t + ph0 * 3.0) * (b_env ** 1.3)
                + 0.10 * np.sin(TWO_PI * 4.0 * f * t + ph0 * 4.0) * (b_env ** 1.8)
            )
            gl, gr = pan_gains(pn)
            out[0] += v * gl
            out[1] += v * gr
        out /= 4.0
        att = 1.0 - np.exp(-t / 0.012)
    else:  # kygo_bell / sleek tropical-house mallet-synth pluck
        out = np.zeros((2, n), dtype=np.float64)
        for dc, pn in [(-6.0, pan - 0.25), (6.0, pan + 0.25)]:
            f = f0 * (2.0 ** (dc / 1200.0))
            ph = TWO_PI * f * t + rng.uniform(0.0, 0.5)
            v = (
                1.00 * np.sin(ph) * np.exp(-t / 0.72)
                + 0.38 * np.sin(2.0 * ph) * np.exp(-t / 0.26)
                + 0.22 * np.sin(3.0 * ph) * np.exp(-t / 0.11)
                + 0.14 * np.sin(4.0 * ph) * np.exp(-t / 0.045)
            )
            gl, gr = pan_gains(pn)
            out[0] += v * gl
            out[1] += v * gr
        out /= 2.0
        att = 1.0 - np.exp(-t / 0.0025)

    rel = np.ones(n, dtype=np.float64)
    rel_idx = int(round(dur_s * SR))
    if rel_idx < n:
        rt = np.arange(n - rel_idx, dtype=np.float64) / SR
        rel[rel_idx:] = np.exp(-rt / (rel_s * 0.36))
    env = att * rel * vel
    out[0] *= env
    out[1] *= env
    pk = float(np.max(np.abs(out)))
    return (out / max(pk, 1e-6)) * (0.45 + 0.55 * vel)


# ---------------------------------------------------------------------------
# Modern Electronic Mastering & WAV Output
# ---------------------------------------------------------------------------

def master_electronic_track(
    audio: np.ndarray,
    target_rms_db: float = -13.5,
    ceiling_db: float = -1.0,
    fade_in_s: float = 0.03,
    fade_out_s: float = 1.10,
) -> Tuple[np.ndarray, dict]:
    x = audio.astype(np.float64, copy=True)
    x[0] -= np.mean(x[0])
    x[1] -= np.mean(x[1])

    # Modern AAA Electronic Mastering EQ: tight sub, clean low-mid pocket, silky glossy highs
    x = fft_eq_filter(
        x,
        hp_hz=28.0,
        lp_hz=16500.0,
        peaks=[(62.0, 1.5, 0.9), (280.0, -1.8, 1.1), (2600.0, 0.6, 1.0), (9500.0, 1.1, 0.9)],
        tilt_db=0.1,
    )

    rms = math.sqrt(float(np.mean(x ** 2)) + 1e-12)
    x *= db_to_lin(target_rms_db) / max(rms, 1e-9)

    ceil_lin = db_to_lin(ceiling_db)
    knee = ceil_lin * 0.72
    mag = np.abs(x)
    over = np.maximum(0.0, mag - knee)
    span = ceil_lin - knee
    compressed = knee + span * np.tanh(over / max(span, 1e-6))
    x = np.where(mag > knee, np.sign(x) * compressed, x)

    n = x.shape[1]
    fi = min(n // 10, max(1, int(round(fade_in_s * SR))))
    fo = min(n // 5, max(1, int(round(fade_out_s * SR))))
    x[:, :fi] *= 0.5 - 0.5 * np.cos(math.pi * np.arange(fi, dtype=np.float64) / fi)
    x[:, n - fo :] *= 0.5 + 0.5 * np.cos(math.pi * np.arange(fo, dtype=np.float64) / fo)

    final_rms = math.sqrt(float(np.mean(x ** 2)) + 1e-12)
    final_peak = float(np.max(np.abs(x)))
    clipped = int(np.sum(np.abs(x) >= 0.999))
    corr = float(
        np.dot(x[0], x[1])
        / (math.sqrt(float(np.dot(x[0], x[0]) * np.dot(x[1], x[1]))) + 1e-12)
    )
    metrics = {
        "duration_s": round(n / float(SR), 2),
        "rms_dbfs": round(20.0 * math.log10(max(final_rms, 1e-9)), 2),
        "peak_dbfs": round(20.0 * math.log10(max(final_peak, 1e-9)), 2),
        "clipped_samples": clipped,
        "stereo_corr": round(corr, 3),
    }
    return x, metrics


def write_stereo_wav(path: str, audio: np.ndarray) -> int:
    n = audio.shape[1]
    interleaved = np.empty(n * 2, dtype=np.float64)
    interleaved[0::2] = np.clip(audio[0], -1.0, 1.0)
    interleaved[1::2] = np.clip(audio[1], -1.0, 1.0)
    pcm16 = np.round(interleaved * 32767.0).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())
    return pcm16.nbytes + 44
