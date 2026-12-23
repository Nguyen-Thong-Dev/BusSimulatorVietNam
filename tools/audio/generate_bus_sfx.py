#!/usr/bin/env python3
"""Procedural Synthesized Bus Audio Generator for Bus Simulator Viet Nam (v0.1.12).

Pure Python standard library only (wave, math, struct, random, os).
Generates 12 crisp, loop-clean mono 16-bit 22050 Hz PCM WAV files (< 0.55 MB total)
into res://assets/audio/.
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


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def normalize_and_write(filename: str, samples: list, peak_gain: float = 0.88) -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    peak = 0.0
    for s in samples:
        a = abs(s)
        if a > peak:
            peak = a
    scale = (peak_gain / peak) if peak > 1e-6 else 1.0

    pcm = bytearray(len(samples) * 2)
    for i, s in enumerate(samples):
        val = int(round(clamp(s * scale, -1.0, 1.0) * 32767.0))
        struct.pack_into("<h", pcm, i * 2, val)

    out_path = os.path.join(OUT_DIR, filename)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)
    return os.path.getsize(out_path)


def loop_periodic_noise(n: int, seed: int, cutoff_hz: float, hp_hz: float = 0.0) -> list:
    """Generates seamless periodic filtered noise wrapped cleanly over n samples."""
    rng = random.Random(seed)
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    # 2-pass circular one-pole low-pass so start/end match seamlessly
    alpha_lp = TWO_PI * cutoff_hz / (TWO_PI * cutoff_hz + SAMPLE_RATE)
    buf = list(raw)
    y = 0.0
    for _ in range(2):
        for i in range(n):
            y += alpha_lp * (buf[i] - y)
            buf[i] = y
    if hp_hz > 1.0:
        alpha_hp = SAMPLE_RATE / (SAMPLE_RATE + TWO_PI * hp_hz)
        hp_y = 0.0
        prev_x = buf[-1]
        for _ in range(2):
            for i in range(n):
                x = buf[i]
                hp_y = alpha_hp * (hp_y + x - prev_x)
                prev_x = x
                buf[i] = hp_y
    return buf


def gen_diesel_idle() -> list:
    """Seamless 1.50s loop: warm 9.5L 6-cylinder diesel idle (~620 RPM -> 31 Hz firing)."""
    dur = 1.50
    n = int(round(dur * SAMPLE_RATE))
    # Ensure exact integer cycles over dur (cycles / dur = exact Hz)
    # 31.333 Hz = 47 cycles / 1.5s (6-cyl 4-stroke at 626.7 RPM: 3 firing strokes/rev)
    c_fire = 47.0
    c_crank = 16.0  # ~10.67 Hz crank cadence
    c_chug = 3.0    # gentle idle governor breathe
    rumble_noise = loop_periodic_noise(n, seed=101, cutoff_hz=180.0, hp_hz=28.0)
    clatter_noise = loop_periodic_noise(n, seed=102, cutoff_hz=1550.0, hp_hz=520.0)

    out = [0.0] * n
    for i in range(n):
        u = float(i) / float(n)
        gov = 1.0 + 0.06 * math.sin(TWO_PI * c_chug * u)
        p_fire = TWO_PI * c_fire * u
        p_crank = TWO_PI * c_crank * u

        # Warm low diesel fundamental + 2nd/3rd/4th harmonics + injector pulse
        body = (
            0.54 * math.sin(p_fire)
            + 0.34 * math.sin(2.0 * p_fire + 0.45)
            + 0.20 * math.sin(3.0 * p_fire + 1.10)
            + 0.11 * math.sin(4.0 * p_fire + 0.30)
            + 0.16 * math.sin(p_crank)
            + 0.08 * math.sin(6.0 * p_fire + 0.80)
        )
        # Subtle compression pulse shaping (diesel knock character)
        knock_env = pow(0.5 + 0.5 * math.sin(p_fire), 3.0)
        knock = clatter_noise[i] * (0.14 + 0.24 * knock_env)
        s = (body * 0.72 + rumble_noise[i] * 0.34 + knock) * gov
        out[i] = math.tanh(s * 1.15)
    return out


def gen_diesel_load() -> list:
    """Seamless 1.50s loop: throaty 9.5L I6 turbo diesel under pulling load (~1400 RPM base)."""
    dur = 1.50
    n = int(round(dur * SAMPLE_RATE))
    # 70.0 Hz firing = 105 cycles / 1.5s (1400 RPM for 6-cylinder 4-stroke)
    c_fire = 105.0
    c_crank = 35.0  # 23.33 Hz
    intake_noise = loop_periodic_noise(n, seed=201, cutoff_hz=820.0, hp_hz=140.0)
    exhaust_noise = loop_periodic_noise(n, seed=202, cutoff_hz=310.0, hp_hz=45.0)

    out = [0.0] * n
    for i in range(n):
        u = float(i) / float(n)
        pf = TWO_PI * c_fire * u
        pc = TWO_PI * c_crank * u

        # Rich throaty I6 growl with stronger mid harmonics and exhaust resonance
        growl = (
            0.46 * math.sin(pf)
            + 0.38 * math.sin(2.0 * pf + 0.25)
            + 0.27 * math.sin(3.0 * pf + 0.90)
            + 0.17 * math.sin(4.0 * pf + 1.45)
            + 0.10 * math.sin(5.0 * pf + 0.50)
            + 0.22 * math.sin(pc + 0.2)
            + 0.12 * math.sin(1.5 * pf)
        )
        pulse = 0.65 + 0.35 * math.sin(pf)
        s = growl * 0.70 + exhaust_noise[i] * 0.42 * pulse + intake_noise[i] * 0.22
        out[i] = math.tanh(s * 1.32)
    return out


def gen_turbo_whistle() -> list:
    """Seamless 1.00s loop: smooth turbocharger compressor spool whine."""
    dur = 1.00
    n = int(round(dur * SAMPLE_RATE))
    air_whoosh = loop_periodic_noise(n, seed=301, cutoff_hz=3600.0, hp_hz=1100.0)

    out = [0.0] * n
    for i in range(n):
        u = float(i) / float(n)
        # Integer cycles for seamless loop: 1680 Hz primary + 3360 Hz soft harmonic + gentle shimmer
        shimmer = 1.0 + 0.04 * math.sin(TWO_PI * 4.0 * u)
        tone = (
            0.62 * math.sin(TWO_PI * 1680.0 * u)
            + 0.22 * math.sin(TWO_PI * 3360.0 * u + 0.4)
            + 0.14 * math.sin(TWO_PI * 840.0 * u + 0.7)
        )
        out[i] = (tone * 0.74 + air_whoosh[i] * 0.28) * shimmer
    return out


def gen_retarder_whine() -> list:
    """Seamless 1.00s loop: heavy-coach hydraulic/eddy-current retarder hum."""
    dur = 1.00
    n = int(round(dur * SAMPLE_RATE))
    fluid_rush = loop_periodic_noise(n, seed=401, cutoff_hz=1200.0, hp_hz=260.0)

    out = [0.0] * n
    for i in range(n):
        u = float(i) / float(n)
        # Distinctive droning gear/stator whine (312 Hz + 624 Hz + 936 Hz)
        mod = 1.0 + 0.05 * math.sin(TWO_PI * 6.0 * u)
        tone = (
            0.52 * math.sin(TWO_PI * 312.0 * u)
            + 0.34 * math.sin(TWO_PI * 624.0 * u + 0.35)
            + 0.18 * math.sin(TWO_PI * 936.0 * u + 1.0)
            + 0.12 * math.sin(TWO_PI * 156.0 * u)
        )
        out[i] = math.tanh((tone * 0.72 + fluid_rush[i] * 0.30) * mod)
    return out


def gen_air_brake_hiss() -> list:
    """One-shot 0.45s: crisp compressed-air brake exhaust hiss."""
    dur = 0.45
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(501)
    out = [0.0] * n
    lp1 = 0.0
    hp1 = 0.0
    prev_x = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        # Fast burst attack (8 ms) then pneumatic bleed decay
        attack = min(1.0, t / 0.008)
        decay = math.exp(-t * 6.8)
        tail_fade = min(1.0, (dur - t) / 0.03)
        env = attack * decay * max(0.0, tail_fade)

        w = rng.uniform(-1.0, 1.0)
        lp1 += 0.58 * (w - lp1)
        hp1 = 0.84 * (hp1 + lp1 - prev_x)
        prev_x = lp1

        # High pressurized nozzle whistle component
        nozzle = 0.12 * math.sin(TWO_PI * (2400.0 - 900.0 * t) * t) * math.exp(-t * 9.0)
        out[i] = (hp1 * 1.15 + nozzle) * env
    return out


def gen_parking_brake_pssh() -> list:
    """One-shot 0.65s: deep pneumatic spring-brake parking valve release pssh."""
    dur = 0.65
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(601)
    out = [0.0] * n
    lp = 0.0
    hp = 0.0
    prev_x = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        # Initial brass valve mechanical clunk (0..0.04s)
        valve = 0.0
        if t < 0.06:
            valve = (
                0.55 * math.sin(TWO_PI * 190.0 * t)
                + 0.30 * math.sin(TWO_PI * 520.0 * t)
            ) * math.exp(-t * 62.0)

        # Deep two-stage pressurized air dump
        attack = min(1.0, max(0.0, (t - 0.012) / 0.015))
        decay = math.exp(-max(0.0, t - 0.012) * 4.4)
        tail = min(1.0, max(0.0, (dur - t) / 0.04))
        env = attack * decay * tail

        w = rng.uniform(-1.0, 1.0)
        lp += 0.44 * (w - lp)
        hp = 0.90 * (hp + lp - prev_x)
        prev_x = lp
        # Low chesty air resonance
        chuff = 0.25 * math.sin(TWO_PI * (340.0 - 150.0 * t) * t) * math.exp(-t * 7.5)
        out[i] = math.tanh(valve + (hp * 1.18 + chuff) * env)
    return out


def gen_door_pneumatic() -> list:
    """One-shot 0.85s: swing-plug pneumatic bus door air-actuation hiss + gentle latch."""
    dur = 0.85
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(701)
    out = [0.0] * n
    lp = 0.0
    hp = 0.0
    prev_x = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        # Initial pneumatic cylinder release (0.0 .. 0.32s)
        hiss_a = min(1.0, t / 0.015) * math.exp(-t * 5.2)
        # Secondary cushion exhaust near end of stroke (0.48 .. 0.78s)
        t2 = max(0.0, t - 0.48)
        hiss_b = (min(1.0, t2 / 0.025) * math.exp(-t2 * 9.5)) if t >= 0.48 else 0.0

        w = rng.uniform(-1.0, 1.0)
        lp += 0.38 * (w - lp)
        hp = 0.88 * (hp + lp - prev_x)
        prev_x = lp

        # Gentle rubber-sealed mechanical door latch at t=0.68s
        latch = 0.0
        if t >= 0.68:
            tl = t - 0.68
            latch = (
                0.48 * math.sin(TWO_PI * 135.0 * tl) * math.exp(-tl * 38.0)
                + 0.24 * math.sin(TWO_PI * 460.0 * tl) * math.exp(-tl * 70.0)
            )
        tail = min(1.0, max(0.0, (dur - t) / 0.04))
        out[i] = math.tanh((hp * (0.95 * hiss_a + 0.55 * hiss_b) + latch) * tail)
    return out


def gen_luggage_latch() -> list:
    """One-shot 0.35s: mechanical luggage bay gas-strut lift & crisp latch click."""
    dur = 0.35
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(801)
    out = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        # Crisp latch click at t=0.0..0.05s
        click = (
            0.65 * math.sin(TWO_PI * 1120.0 * t) * math.exp(-t * 95.0)
            + 0.42 * math.sin(TWO_PI * 265.0 * t) * math.exp(-t * 48.0)
        )
        # Smooth gas-strut whoosh (0.04..0.33s)
        w = rng.uniform(-1.0, 1.0)
        lp += 0.24 * (w - lp)
        ts = max(0.0, t - 0.04)
        strut_env = (min(1.0, ts / 0.03) * math.exp(-ts * 7.0)) if t >= 0.04 else 0.0
        # Soft stop clack at t=0.24s
        stop = 0.0
        if t >= 0.24:
            te = t - 0.24
            stop = 0.28 * math.sin(TWO_PI * 310.0 * te) * math.exp(-te * 55.0)
        tail = min(1.0, max(0.0, (dur - t) / 0.03))
        out[i] = math.tanh((click + lp * 0.72 * strut_env + stop) * tail)
    return out


def gen_suspension_thump() -> list:
    """One-shot 0.25s: muffled heavy ECAS air-bellows suspension bump thump."""
    dur = 0.25
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(901)
    out = [0.0] * n
    lp = 0.0
    phase = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        freq = 36.0 + 62.0 * math.exp(-t * 24.0)
        phase += TWO_PI * freq / float(SAMPLE_RATE)
        attack = min(1.0, t / 0.006)
        decay = math.exp(-t * 16.5)
        tail = min(1.0, max(0.0, (dur - t) / 0.025))
        thud = math.sin(phase) * 0.85 + 0.25 * math.sin(phase * 1.95)
        w = rng.uniform(-1.0, 1.0)
        lp += 0.08 * (w - lp)
        out[i] = math.tanh((thud + lp * 0.45) * attack * decay * tail)
    return out


def gen_low_air_beep() -> list:
    """One-shot 0.22s: crisp dashboard pneumatic low-air warning buzzer tone."""
    dur = 0.22
    n = int(round(dur * SAMPLE_RATE))
    out = [0.0] * n
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        attack = min(1.0, t / 0.008)
        release = min(1.0, max(0.0, (dur - t) / 0.018))
        env = attack * release
        tone = (
            0.70 * math.sin(TWO_PI * 2420.0 * t)
            + 0.22 * math.sin(TWO_PI * 4840.0 * t)
            + 0.12 * math.sin(TWO_PI * 1210.0 * t)
        )
        out[i] = tone * env
    return out


def gen_turn_tick() -> list:
    """One-shot 0.08s: crisp mechanical turn-signal relay click."""
    dur = 0.08
    n = int(round(dur * SAMPLE_RATE))
    rng = random.Random(1101)
    out = [0.0] * n
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        env = math.exp(-t * 95.0)
        tail = min(1.0, max(0.0, (dur - t) / 0.01))
        click = (
            0.55 * math.sin(TWO_PI * 1680.0 * t)
            + 0.35 * math.sin(TWO_PI * 3320.0 * t)
            + 0.25 * rng.uniform(-1.0, 1.0) * math.exp(-t * 160.0)
        )
        out[i] = click * env * tail
    return out


def _brass_horn_voice(phase: float) -> float:
    """Brassy multi-harmonic trumpet timbre for authentic Vietnamese bus air horn."""
    s = (
        0.52 * math.sin(phase)
        + 0.36 * math.sin(2.0 * phase + 0.15)
        + 0.26 * math.sin(3.0 * phase + 0.40)
        + 0.17 * math.sin(4.0 * phase + 0.20)
        + 0.10 * math.sin(5.0 * phase + 0.55)
        + 0.06 * math.sin(6.0 * phase)
    )
    return math.tanh(s * 1.18)


def gen_air_horn_vn() -> list:
    """Loopable 1.30s: iconic Vietnamese 3-tone melodic coach air horn (coi hoi ngan)."""
    dur = 1.30
    n = int(round(dur * SAMPLE_RATE))
    # 3-step bright VN highway melodic motif: D5 (587.33 Hz) -> F#5 (739.99 Hz) -> A5 (880.00 Hz)
    # layered with a twin warm low trumpet (D4/A4) for authentic 3-trumpet resonance.
    segments = [
        (0.00, 0.24, 587.33, 293.66),
        (0.26, 0.52, 739.99, 369.99),
        (0.54, 1.24, 880.00, 440.00),
    ]
    out = [0.0] * n
    ph_hi = 0.0
    ph_hi2 = 0.0
    ph_lo = 0.0
    for i in range(n):
        t = float(i) / float(SAMPLE_RATE)
        freq_hi = 587.33
        freq_lo = 293.66
        env = 0.0
        for s0, s1, fh, fl in segments:
            if s0 <= t <= s1:
                freq_hi = fh
                freq_lo = fl
                a = min(1.0, (t - s0) / 0.016)
                r = min(1.0, (s1 - t) / 0.028)
                # Subtle natural air-pressure vibrato on held third note
                vib = 1.0 + (0.006 * math.sin(TWO_PI * 6.5 * (t - s0)) if (s1 - s0) > 0.4 else 0.0)
                freq_hi *= vib
                freq_lo *= vib
                env = a * r
                break

        ph_hi += TWO_PI * freq_hi / float(SAMPLE_RATE)
        ph_hi2 += TWO_PI * (freq_hi * 1.0045) / float(SAMPLE_RATE)  # twin-horn chorus shimmer
        ph_lo += TWO_PI * freq_lo / float(SAMPLE_RATE)

        if env > 0.0:
            v = (
                0.50 * _brass_horn_voice(ph_hi)
                + 0.32 * _brass_horn_voice(ph_hi2)
                + 0.34 * _brass_horn_voice(ph_lo)
            )
            out[i] = math.tanh(v * 1.10) * env
        else:
            out[i] = 0.0

    # Ensure exact zero at loop boundaries for glitch-free LOOP_FORWARD
    fade_len = 64
    for i in range(fade_len):
        k = float(i) / float(fade_len)
        out[i] *= k
        out[n - 1 - i] *= k
    return out


def main() -> int:
    jobs = [
        ("diesel_idle.wav", gen_diesel_idle, 0.85),
        ("diesel_load.wav", gen_diesel_load, 0.88),
        ("turbo_whistle.wav", gen_turbo_whistle, 0.78),
        ("retarder_whine.wav", gen_retarder_whine, 0.80),
        ("air_brake_hiss.wav", gen_air_brake_hiss, 0.88),
        ("parking_brake_pssh.wav", gen_parking_brake_pssh, 0.90),
        ("door_pneumatic.wav", gen_door_pneumatic, 0.86),
        ("luggage_latch.wav", gen_luggage_latch, 0.86),
        ("suspension_thump.wav", gen_suspension_thump, 0.90),
        ("low_air_beep.wav", gen_low_air_beep, 0.82),
        ("turn_tick.wav", gen_turn_tick, 0.84),
        ("air_horn_vn.wav", gen_air_horn_vn, 0.90),
    ]

    total_bytes = 0
    for fname, fn, gain in jobs:
        samples = fn()
        sz = normalize_and_write(fname, samples, peak_gain=gain)
        total_bytes += sz
        print(f"[SFX] {fname:24s} -> {sz:7d} bytes ({sz / 1024.0:6.1f} KB, {len(samples) / SAMPLE_RATE:.2f}s)")

    print(
        f"[OK] Generated {len(jobs)} mono 16-bit {SAMPLE_RATE}Hz WAVs in {OUT_DIR}: "
        f"{total_bytes} bytes ({total_bytes / 1024.0:.1f} KB / {total_bytes / (1024.0 * 1024.0):.3f} MB)"
    )
    if total_bytes >= 600 * 1024:
        print("[FAIL] Total WAV payload exceeds 600 KB budget!")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
