#!/usr/bin/env python3
"""Procedural Coach Audio Generator for v0.1.21+ (Bus Simulator Viet Nam).

Pure Python standard library only (math, os, random, struct, wave).
Synthesizes the 2 new mono 16-bit 22050 Hz PCM WAV coach audio assets
while leaving all 12 existing WAV files in assets/audio/ completely untouched:
  - assets/audio/engine_starter.wav   (~1.15s heavy 9.5L I6 diesel crank + ignition catch)
  - assets/audio/collision_impact.wav (~0.65s heavy coach metallic thud + crunch + rattle)
"""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 22050
TWO_PI = 2.0 * math.pi
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "audio")
MAX_FILE_BYTES = 150 * 1024


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def remove_dc_and_fade(samples: list, fade_in_s: float, fade_out_s: float) -> list:
    n = len(samples)
    if n == 0:
        return samples
    mean = sum(samples) / float(n)
    out = [s - mean for s in samples]
    fi = min(n // 4, max(1, int(round(fade_in_s * SAMPLE_RATE))))
    fo = min(n // 2, max(1, int(round(fade_out_s * SAMPLE_RATE))))
    for i in range(fi):
        k = 0.5 - 0.5 * math.cos(math.pi * float(i) / float(fi))
        out[i] *= k
    for i in range(fo):
        k = 0.5 - 0.5 * math.cos(math.pi * float(i) / float(fo))
        out[n - 1 - i] *= k
    return out


def normalize_and_write(filename: str, samples: list, peak_gain: float = 0.88) -> tuple:
    os.makedirs(OUT_DIR, exist_ok=True)
    peak = 0.0
    for s in samples:
        a = abs(s)
        if a > peak:
            peak = a
    scale = (peak_gain / peak) if peak > 1e-6 else 1.0

    pcm = bytearray(len(samples) * 2)
    max_i16 = 0
    for i, s in enumerate(samples):
        val = int(round(clamp(s * scale, -1.0, 1.0) * 32767.0))
        if abs(val) > max_i16:
            max_i16 = abs(val)
        struct.pack_into("<h", pcm, i * 2, val)

    out_path = os.path.join(OUT_DIR, filename)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)
    return os.path.getsize(out_path), max_i16


def gen_engine_starter() -> list:
    """One-shot 1.15s: heavy 9.5L 6-cyl diesel starter crank pulses + ignition catch thump."""
    dur = 1.15
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(2101)

    out = [0.0] * n
    crank_ph = 0.0
    motor_ph = 0.0
    gear_ph = 0.0
    catch_ph = 0.0
    fire_ph = 0.0

    lp_rumble = 0.0
    lp_clatter = 0.0
    hp_clatter = 0.0
    prev_clatter = 0.0

    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)

        # Filtered noise primitives for mechanical clatter & intake chug
        w = rng.uniform(-1.0, 1.0)
        lp_rumble += 0.065 * (w - lp_rumble)
        lp_clatter += 0.36 * (w - lp_clatter)
        hp_clatter = 0.84 * (hp_clatter + lp_clatter - prev_clatter)
        prev_clatter = lp_clatter

        # Phase A (0.00..0.05s): Solenoid relay click & starter pinion engagement clunk
        solenoid = 0.0
        if t < 0.07:
            solenoid = (
                0.48 * math.sin(TWO_PI * 165.0 * t) * math.exp(-t * 48.0)
                + 0.30 * math.sin(TWO_PI * 840.0 * t) * math.exp(-t * 92.0)
                + 0.22 * math.sin(TWO_PI * 1760.0 * t) * math.exp(-t * 135.0)
            )

        # Phase B (0.03..1.03s): Rhythmic diesel compression cranking ("chug-chug-chug")
        crank_sig = 0.0
        if 0.025 <= t <= 1.04:
            tc = t - 0.025
            crank_progress = clamp(tc / 0.85, 0.0, 1.0)
            # 4 rhythmic compression pulses accelerating slightly as inertia builds
            crank_hz = 4.05 + 1.35 * crank_progress
            crank_ph += TWO_PI * crank_hz / float(SAMPLE_RATE)
            comp = pow(0.5 + 0.5 * math.sin(crank_ph - 0.55), 2.3)

            # High-torque starter electric motor pitch dips on each cylinder compression crest
            unload_lift = 1.0 + 0.16 * clamp((t - 0.86) / 0.14, 0.0, 1.0)
            motor_hz = (232.0 + 58.0 * crank_progress) * (1.0 - 0.19 * comp) * unload_lift
            motor_ph += TWO_PI * motor_hz / float(SAMPLE_RATE)
            gear_ph += TWO_PI * (motor_hz * 5.85) / float(SAMPLE_RATE)

            crank_in = clamp(tc / 0.035, 0.0, 1.0)
            crank_out = clamp((1.03 - t) / 0.16, 0.0, 1.0)
            crank_env = crank_in * crank_out

            motor_tone = (
                0.42 * math.sin(motor_ph)
                + 0.28 * math.sin(2.0 * motor_ph + 0.30)
                + 0.16 * math.sin(3.0 * motor_ph + 0.85)
                + 0.08 * math.sin(4.0 * motor_ph + 0.15)
                + 0.07 * math.sin(gear_ph)
            )
            # Heavy cylinder compression chesty chug + mechanical valve/piston rattle
            chug_low = (
                0.56 * math.sin(crank_ph * 8.0)
                + 0.32 * math.sin(crank_ph * 16.0 + 0.4)
            ) * (0.20 + 0.80 * comp)
            mech_clatter = hp_clatter * (0.14 + 0.42 * comp) + lp_rumble * (0.30 + 0.65 * comp)

            crank_sig = (motor_tone * (0.48 + 0.36 * comp) + chug_low * 0.54 + mech_clatter * 0.48) * crank_env

        # Phase C (0.82..1.15s): Heavy diesel ignition catch thump + brief firing bark
        catch_sig = 0.0
        if t >= 0.82:
            tf = t - 0.82
            catch_in = clamp(tf / 0.016, 0.0, 1.0)
            catch_tail = clamp((dur - t) / 0.14, 0.0, 1.0)
            # Swept sub-bass first cylinder catch punch (72 Hz -> 32 Hz)
            catch_hz = 32.0 + 42.0 * math.exp(-tf * 14.0)
            catch_ph += TWO_PI * catch_hz / float(SAMPLE_RATE)
            catch_thump = (
                0.78 * math.sin(catch_ph)
                + 0.36 * math.sin(2.0 * catch_ph + 0.35)
            ) * math.exp(-tf * 7.2)

            # First 6-cylinder firing roar settling toward ~31.3 Hz warm diesel idle
            fire_hz = 31.5 + 14.0 * math.exp(-tf * 9.0)
            fire_ph += TWO_PI * fire_hz / float(SAMPLE_RATE)
            bark = (
                0.46 * math.sin(fire_ph)
                + 0.34 * math.sin(2.0 * fire_ph + 0.40)
                + 0.22 * math.sin(3.0 * fire_ph + 0.95)
                + 0.13 * math.sin(4.0 * fire_ph + 0.25)
                + 0.32 * lp_rumble
                + 0.22 * hp_clatter * math.exp(-tf * 8.5)
            ) * math.exp(-tf * 3.4)
            catch_sig = (catch_thump * 0.92 + bark * 0.72) * catch_in * catch_tail

        out[i] = math.tanh((solenoid + crank_sig + catch_sig) * 1.18)

    return remove_dc_and_fade(out, fade_in_s=0.006, fade_out_s=0.065)


def gen_collision_impact() -> list:
    """One-shot 0.65s: heavy metallic coach body thud + low crunch + short rattle decay."""
    dur = 0.65
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(2102)

    out = [0.0] * n
    thud_ph = 0.0
    lp_crunch = 0.0
    lp_mid = 0.0
    hp_mid = 0.0
    prev_mid = 0.0
    lp_rattle = 0.0
    hp_rattle = 0.0
    prev_rattle = 0.0

    # Inharmonic coach body panel & steel frame modal frequencies (Hz, weight, decay_rate)
    metal_modes = [
        (268.0, 0.34, 18.0),
        (414.0, 0.26, 22.0),
        (672.0, 0.21, 27.0),
        (1088.0, 0.16, 34.0),
        (1640.0, 0.11, 42.0),
        (2440.0, 0.07, 52.0),
    ]
    # Secondary cabin/chassis rattle micro-burst timestamps (s, gain, decay)
    rattle_hits = [
        (0.105, 0.44, 24.0),
        (0.210, 0.30, 21.0),
        (0.340, 0.18, 17.0),
    ]

    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)

        w = rng.uniform(-1.0, 1.0)
        lp_crunch += 0.15 * (w - lp_crunch)
        lp_mid += 0.48 * (w - lp_mid)
        hp_mid = 0.86 * (hp_mid + lp_mid - prev_mid)
        prev_mid = lp_mid
        lp_rattle += 0.65 * (w - lp_rattle)
        hp_rattle = 0.90 * (hp_rattle + lp_rattle - prev_rattle)
        prev_rattle = lp_rattle

        # Layer 1: Heavy 15-ton coach structural bass thud
        attack = clamp(t / 0.003, 0.0, 1.0)
        thud_hz = 32.0 + 68.0 * math.exp(-t * 22.0)
        thud_ph += TWO_PI * thud_hz / float(SAMPLE_RATE)
        body_thud = (
            0.88 * math.sin(thud_ph)
            + 0.36 * math.sin(1.52 * thud_ph + 0.25)
            + 0.22 * math.sin(2.14 * thud_ph + 0.70)
        ) * math.exp(-t * 11.8)

        # Layer 2: Multi-stage sheet-metal crunch & structural frame ring
        crunch_env = (
            math.exp(-t * 14.0)
            + 0.62 * (math.exp(-(t - 0.026) * 20.0) if t >= 0.026 else 0.0)
            + 0.40 * (math.exp(-(t - 0.064) * 22.0) if t >= 0.064 else 0.0)
        )
        crunch_noise = (lp_crunch * 0.95 + hp_mid * 0.78) * crunch_env

        metal_ring = 0.0
        for freq, wt, dec in metal_modes:
            metal_ring += wt * math.sin(TWO_PI * freq * t + 0.3) * math.exp(-t * dec)

        # Layer 3: Short damped metallic / fiberglass rattle decay
        rattle_sig = 0.0
        for t0, gain, dec in rattle_hits:
            if t >= t0:
                tr = t - t0
                r_env = clamp(tr / 0.005, 0.0, 1.0) * math.exp(-tr * dec)
                r_tone = (
                    0.45 * math.sin(TWO_PI * 535.0 * tr)
                    + 0.35 * math.sin(TWO_PI * 1310.0 * tr + 0.6)
                    + 0.20 * math.sin(TWO_PI * 2680.0 * tr + 1.1)
                )
                rattle_sig += gain * (r_tone * 0.46 + hp_rattle * 0.82) * r_env

        s = (body_thud * 0.96 + crunch_noise * 0.66 + metal_ring * 0.48 + rattle_sig * 0.52) * attack
        out[i] = math.tanh(s * 1.24)

    return remove_dc_and_fade(out, fade_in_s=0.0025, fade_out_s=0.050)


def main() -> int:
    jobs = [
        ("engine_starter.wav", gen_engine_starter, 0.88),
        ("collision_impact.wav", gen_collision_impact, 0.90),
    ]

    total_bytes = 0
    for fname, fn, gain in jobs:
        samples = fn()
        sz, max_i16 = normalize_and_write(fname, samples, peak_gain=gain)
        total_bytes += sz
        dur_s = len(samples) / float(SAMPLE_RATE)
        print(
            f"[COACH_AUDIO] {fname:24s} -> {sz:7d} bytes "
            f"({sz / 1024.0:5.1f} KB, {dur_s:.2f}s, peak={max_i16}/32767)"
        )
        if sz >= MAX_FILE_BYTES:
            print(f"[FAIL] {fname} exceeds {MAX_FILE_BYTES} byte cap!")
            return 1
        if max_i16 >= 32767:
            print(f"[FAIL] {fname} clipped (peak={max_i16})!")
            return 1

    print(
        f"[OK] Generated {len(jobs)} new mono 16-bit {SAMPLE_RATE}Hz WAVs in {OUT_DIR} "
        f"(total={total_bytes} bytes / {total_bytes / 1024.0:.1f} KB; existing 12 WAVs untouched)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
