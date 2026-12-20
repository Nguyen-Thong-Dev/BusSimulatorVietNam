#!/usr/bin/env python3
"""Generate lightweight 16-bit mono 22050 Hz PCM WAV SFX for Bus Simulator Viet Nam v0.1.0.

Zero external dependencies (Python stdlib only). Produces 10 authentic heavy Vietnamese
sleeper-bus audio clips totaling well under 2.5 MB inside assets/audio/.
"""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 22050
TWO_PI = 2.0 * math.pi
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "audio"))


def soft_clip(x: float, drive: float = 1.0) -> float:
    return math.tanh(x * drive)


def normalize_and_write_wav(filename: str, samples: list[float], peak_target: float = 0.88) -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)

    # Remove DC offset
    if samples:
        mean_val = sum(samples) / len(samples)
        samples = [s - mean_val for s in samples]

    peak = max((abs(s) for s in samples), default=1.0)
    scale = (peak_target / peak) if peak > 1e-6 else 1.0

    pcm_frames = bytearray(len(samples) * 2)
    for i, s in enumerate(samples):
        v = max(-1.0, min(1.0, s * scale))
        ival = int(round(v * 32767.0))
        struct.pack_into("<h", pcm_frames, i * 2, ival)

    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_frames)

    return os.path.getsize(path)


def make_periodic_noise(num_samples: int, duration: float, min_hz: float, max_hz: float,
                        num_partials: int, seed: int) -> list[float]:
    """Generate band-limited noise that wraps seamlessly across the exact loop duration."""
    rng = random.Random(seed)
    k_min = max(1, int(round(min_hz * duration)))
    k_max = max(k_min + 1, int(round(max_hz * duration)))
    partials = []
    for _ in range(num_partials):
        k = rng.randint(k_min, k_max)
        amp = rng.uniform(0.35, 1.0) / math.sqrt(num_partials)
        phase = rng.uniform(0.0, TWO_PI)
        partials.append((k, amp, phase))

    out = [0.0] * num_samples
    inv_n = 1.0 / float(num_samples)
    for i in range(num_samples):
        u = i * inv_n
        acc = 0.0
        for k, amp, phase in partials:
            acc += amp * math.sin(TWO_PI * k * u + phase)
        out[i] = acc
    return out


def gen_diesel_idle() -> list[float]:
    """Seamless 2.0s deep 6-cylinder heavy coach diesel thrum loop (~650 RPM)."""
    duration = 2.0
    n = int(SAMPLE_RATE * duration)
    # 650 RPM -> 6-cyl 4-stroke firing frequency = 32.5 Hz -> 65 exact cycles in 2.0s
    f_fire = 32.5
    f_crank = 11.0  # ~660 RPM crank sub-harmonic -> 22 exact cycles
    chatter = make_periodic_noise(n, duration, 180.0, 950.0, 48, seed=101)
    air_bed = make_periodic_noise(n, duration, 60.0, 260.0, 28, seed=102)

    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        # Deep exhaust fundamental + harmonics (all integer multiples of 0.5 Hz)
        sub = 0.34 * math.sin(TWO_PI * f_crank * t)
        h1 = 0.58 * math.sin(TWO_PI * f_fire * t)
        h2 = 0.38 * math.sin(TWO_PI * (f_fire * 2.0) * t + 0.4)
        h3 = 0.24 * math.sin(TWO_PI * (f_fire * 3.0) * t + 1.1)
        h4 = 0.16 * math.sin(TWO_PI * (f_fire * 4.0) * t + 0.2)
        h6 = 0.10 * math.sin(TWO_PI * (f_fire * 6.0) * t + 2.0)

        # Characteristic heavy diesel injector knock pulse synchronized with firing
        pulse_phase = (f_fire * t) % 1.0
        knock_env = math.exp(-pulse_phase * 9.5)
        knock = knock_env * (0.26 * math.sin(TWO_PI * 195.0 * t) + 0.22 * chatter[i])

        # Slow governor idle lope (1.0 Hz = 2 exact cycles)
        lope = 1.0 + 0.06 * math.sin(TWO_PI * 1.0 * t)

        raw = lope * (sub + h1 + h2 + h3 + h4 + h6 + knock) + 0.16 * air_bed[i]
        out[i] = soft_clip(raw, 1.35)
    return out


def gen_diesel_load() -> list[float]:
    """Seamless 2.0s throaty turbo-diesel climb growl (~1600 RPM)."""
    duration = 2.0
    n = int(SAMPLE_RATE * duration)
    # 1600 RPM -> firing frequency = 80.0 Hz (160 exact cycles in 2.0s)
    f_fire = 80.0
    f_half = 40.0
    growl_noise = make_periodic_noise(n, duration, 220.0, 1450.0, 64, seed=201)
    turbo_air = make_periodic_noise(n, duration, 1500.0, 4200.0, 36, seed=202)

    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        base = (
            0.35 * math.sin(TWO_PI * f_half * t)
            + 0.62 * math.sin(TWO_PI * f_fire * t)
            + 0.44 * math.sin(TWO_PI * (f_fire * 2.0) * t + 0.3)
            + 0.30 * math.sin(TWO_PI * (f_fire * 3.0) * t + 1.2)
            + 0.22 * math.sin(TWO_PI * (f_fire * 4.0) * t + 0.7)
            + 0.14 * math.sin(TWO_PI * (f_fire * 5.0) * t + 2.1)
            + 0.10 * math.sin(TWO_PI * (f_fire * 6.0) * t + 0.5)
        )
        # Firing-modulated combustion bark
        mod = 0.65 + 0.35 * math.sin(TWO_PI * f_fire * t)
        bark = 0.32 * mod * growl_noise[i]

        # Subtle heavy coach turbocharger spool whistle (1480 Hz + 2960 Hz, exact integer cycles)
        turbo_mod = 0.85 + 0.15 * math.sin(TWO_PI * 1.5 * t)
        turbo = turbo_mod * (
            0.095 * math.sin(TWO_PI * 1480.0 * t)
            + 0.040 * math.sin(TWO_PI * 2960.0 * t + 0.6)
            + 0.065 * turbo_air[i]
        )

        out[i] = soft_clip(base + bark + turbo, 1.55)
    return out


def gen_air_brake_hiss() -> list[float]:
    """0.45s realistic pneumatic service brake release hiss."""
    duration = 0.45
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(301)

    # High-pass + resonant band shaping on white noise
    out = [0.0] * n
    prev_x = 0.0
    bp_y1 = 0.0
    bp_y2 = 0.0
    # Resonant bandpass around ~3400 Hz
    w0 = TWO_PI * 3400.0 / SAMPLE_RATE
    r = 0.78
    a1 = -2.0 * r * math.cos(w0)
    a2 = r * r

    for i in range(n):
        t = i / float(SAMPLE_RATE)
        x = rng.uniform(-1.0, 1.0)
        hp = x - 0.86 * prev_x
        prev_x = x

        bp = hp - a1 * bp_y1 - a2 * bp_y2
        bp_y2 = bp_y1
        bp_y1 = bp

        # Fast valve attack + smooth pneumatic pressure bleed
        attack = min(1.0, t / 0.014)
        decay = math.exp(-t * 7.2)
        tail_fade = min(1.0, max(0.0, (duration - t) / 0.04))
        env = attack * decay * tail_fade

        # Brief metallic exhaust pop in first 25ms
        pop = 0.28 * math.exp(-t * 95.0) * math.sin(TWO_PI * 460.0 * t)
        out[i] = soft_clip(env * (0.55 * hp + 0.28 * bp) + pop, 1.2)
    return out


def gen_parking_brake_pssh() -> list[float]:
    """0.75s heavy bus parking brake spring-valve exhaust blast."""
    duration = 0.75
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(401)

    out = [0.0] * n
    prev_x = 0.0
    bp1_y1 = 0.0
    bp1_y2 = 0.0
    w1 = TWO_PI * 2150.0 / SAMPLE_RATE
    r1 = 0.82
    a1 = -2.0 * r1 * math.cos(w1)
    a2 = r1 * r1

    for i in range(n):
        t = i / float(SAMPLE_RATE)
        x = rng.uniform(-1.0, 1.0)
        hp = x - 0.72 * prev_x
        prev_x = x

        bp = hp - a1 * bp1_y1 - a2 * bp1_y2
        bp1_y2 = bp1_y1
        bp1_y1 = bp

        # Heavy spring-brake valve initial thump
        thump_freq = 155.0 - 85.0 * min(1.0, t / 0.06)
        thump = 0.55 * math.exp(-t * 38.0) * math.sin(TWO_PI * thump_freq * t)

        # Strong sustained pneumatic blast tapering smoothly
        attack = min(1.0, t / 0.012)
        if t < 0.22:
            sustain = 1.0 - 0.15 * (t / 0.22)
        else:
            sustain = 0.85 * math.exp(-(t - 0.22) * 5.2)
        tail_fade = min(1.0, max(0.0, (duration - t) / 0.06))
        env = attack * sustain * tail_fade

        out[i] = soft_clip(thump + env * (0.62 * hp + 0.30 * bp), 1.35)
    return out


def gen_retarder_whine() -> list[float]:
    """Seamless 1.5s hydraulic/eddy-current mountain retarder hum loop."""
    duration = 1.5
    n = int(SAMPLE_RATE * duration)
    fluid_whoosh = make_periodic_noise(n, duration, 300.0, 1800.0, 40, seed=501)

    out = [0.0] * n
    # All frequencies exact multiples of 1/1.5 = 0.6667 Hz (even integers are always exact!)
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        # Subtle slow modulation (2.0 Hz = 3 exact cycles)
        shimmer = 0.92 + 0.08 * math.sin(TWO_PI * 2.0 * t)
        tone = (
            0.36 * math.sin(TWO_PI * 220.0 * t)
            + 0.45 * math.sin(TWO_PI * 440.0 * t + 0.5)
            + 0.24 * math.sin(TWO_PI * 660.0 * t + 1.1)
            + 0.18 * math.sin(TWO_PI * 880.0 * t + 0.2)
            + 0.09 * math.sin(TWO_PI * 1320.0 * t + 1.7)
        )
        out[i] = soft_clip(shimmer * tone + 0.22 * fluid_whoosh[i], 1.15)
    return out


def gen_suspension_thump() -> list[float]:
    """0.28s heavy air-bag chassis thump/rattle over speed bumps & potholes."""
    duration = 0.28
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(601)

    out = [0.0] * n
    lp = 0.0
    bp_y1 = 0.0
    bp_y2 = 0.0
    w_rat = TWO_PI * 520.0 / SAMPLE_RATE
    r_rat = 0.80
    a1 = -2.0 * r_rat * math.cos(w_rat)
    a2 = r_rat * r_rat

    phase = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        # Primary deep air-bag & tire impact (96 Hz dropping to 36 Hz)
        freq = 36.0 + 60.0 * math.exp(-t * 24.0)
        phase += TWO_PI * freq / SAMPLE_RATE
        impact = math.exp(-t * 15.0) * math.sin(phase)

        # Secondary damped rebound bounce around t = 0.095s
        rebound = 0.0
        if t > 0.075:
            dt = t - 0.075
            rebound = 0.38 * math.exp(-dt * 20.0) * math.sin(TWO_PI * 48.0 * dt)

        # Brief interior luggage-rack / window chassis rattle
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + 0.25 * (noise - lp)
        bp = lp - a1 * bp_y1 - a2 * bp_y2
        bp_y2 = bp_y1
        bp_y1 = bp
        rattle_env = math.exp(-abs(t - 0.045) * 28.0)

        tail_fade = min(1.0, max(0.0, (duration - t) / 0.03))
        out[i] = soft_clip((0.85 * impact + rebound + 0.16 * rattle_env * bp) * tail_fade, 1.4)
    return out


def gen_air_horn_vn() -> list[float]:
    """Seamless-sustain 1.4s rich dual/triple-chord heavy Vietnamese bus air horn."""
    duration = 1.4
    n = int(SAMPLE_RATE * duration)
    # Frequencies chosen as exact integer cycles over 1.4s (f * 1.4 = integer):
    # 350 Hz (490 cyc), 440 Hz (616 cyc), 525 Hz (735 cyc) -> classic heavy VN F-major trumpet chord
    chord = [
        (350.0, 0.52, 0.0),
        (440.0, 0.48, 0.7),
        (525.0, 0.38, 1.5),
    ]
    air_buzz = make_periodic_noise(n, duration, 900.0, 3200.0, 32, seed=701)

    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        # Slight air-compressor flutter (5 Hz = 7 exact cycles in 1.4s)
        vibrato = 1.0 + 0.035 * math.sin(TWO_PI * 5.0 * t)
        sig = 0.0
        for f0, gain, ph in chord:
            # Brassy sawtooth-like rich harmonic stack (up to 6 harmonics)
            horn_voice = (
                1.00 * math.sin(TWO_PI * f0 * t + ph)
                + 0.62 * math.sin(TWO_PI * f0 * 2.0 * t + ph * 1.3)
                + 0.42 * math.sin(TWO_PI * f0 * 3.0 * t + ph * 0.8)
                + 0.26 * math.sin(TWO_PI * f0 * 4.0 * t + ph * 1.7)
                + 0.16 * math.sin(TWO_PI * f0 * 5.0 * t + ph * 0.4)
                + 0.09 * math.sin(TWO_PI * f0 * 6.0 * t + ph * 2.1)
            )
            sig += gain * horn_voice
        out[i] = soft_clip(vibrato * sig * 0.55 + 0.06 * air_buzz[i], 1.65)
    return out


def gen_door_pneumatic() -> list[float]:
    """0.65s hydraulic/pneumatic bus door air-valve slide & seal latch."""
    duration = 0.65
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(801)

    out = [0.0] * n
    prev_x = 0.0
    lp = 0.0
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        x = rng.uniform(-1.0, 1.0)
        hp = x - 0.84 * prev_x
        prev_x = x
        lp = lp + 0.18 * (x - lp)

        # 1. Solenoid air puff at start (0.0 - 0.18s)
        puff_env = min(1.0, t / 0.015) * math.exp(-t * 14.0)
        puff = 0.58 * puff_env * hp

        # 2. Pneumatic actuator rail slide hum (0.08 - 0.54s)
        slide_env = 0.0
        if 0.06 <= t <= 0.56:
            u = (t - 0.06) / 0.50
            slide_env = math.sin(math.pi * u)
        slide_tone = (
            0.22 * math.sin(TWO_PI * (190.0 + 45.0 * math.sin(math.pi * t / duration)) * t)
            + 0.14 * math.sin(TWO_PI * 385.0 * t)
            + 0.25 * lp
        )
        slide = slide_env * slide_tone

        # 3. Soft rubber-seal latch thud around t = 0.53s
        latch = 0.0
        if t >= 0.50:
            dt = t - 0.50
            latch = 0.48 * math.exp(-dt * 32.0) * math.sin(TWO_PI * 92.0 * dt)

        tail_fade = min(1.0, max(0.0, (duration - t) / 0.025))
        out[i] = soft_clip((puff + slide + latch) * tail_fade, 1.25)
    return out


def gen_turn_tick() -> list[float]:
    """0.08s crisp dashboard turn-signal relay click."""
    duration = 0.08
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(901)

    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        snap = math.exp(-t * 280.0) * (
            0.70 * math.sin(TWO_PI * 1650.0 * t)
            + 0.48 * math.sin(TWO_PI * 3200.0 * t)
            + 0.35 * rng.uniform(-1.0, 1.0)
        )
        body = math.exp(-t * 85.0) * 0.45 * math.sin(TWO_PI * 610.0 * t)
        tail_fade = min(1.0, max(0.0, (duration - t) / 0.01))
        out[i] = soft_clip((snap + body) * tail_fade, 1.2)
    return out


def gen_low_air_beep() -> list[float]:
    """0.22s cockpit low-air-pressure warning piezo chime."""
    duration = 0.22
    n = int(SAMPLE_RATE * duration)

    out = [0.0] * n
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        attack = min(1.0, t / 0.008)
        release = min(1.0, max(0.0, (duration - t) / 0.028))
        env = attack * release
        tone = (
            0.78 * math.sin(TWO_PI * 2420.0 * t)
            + 0.22 * math.sin(TWO_PI * 4840.0 * t + 0.4)
            + 0.12 * math.sin(TWO_PI * 1210.0 * t)
        )
        out[i] = soft_clip(env * tone, 1.1)
    return out


def main() -> int:
    generators = [
        ("diesel_idle.wav", gen_diesel_idle, 0.84),
        ("diesel_load.wav", gen_diesel_load, 0.86),
        ("air_brake_hiss.wav", gen_air_brake_hiss, 0.86),
        ("parking_brake_pssh.wav", gen_parking_brake_pssh, 0.88),
        ("retarder_whine.wav", gen_retarder_whine, 0.80),
        ("suspension_thump.wav", gen_suspension_thump, 0.90),
        ("air_horn_vn.wav", gen_air_horn_vn, 0.88),
        ("door_pneumatic.wav", gen_door_pneumatic, 0.84),
        ("turn_tick.wav", gen_turn_tick, 0.84),
        ("low_air_beep.wav", gen_low_air_beep, 0.80),
    ]

    total_bytes = 0
    for fname, fn, target in generators:
        samples = fn()
        size = normalize_and_write_wav(fname, samples, peak_target=target)
        total_bytes += size
        dur_s = len(samples) / float(SAMPLE_RATE)
        print(f"[SFX] Generated {fname:<24} {dur_s:4.2f}s  {size:7d} bytes")

    mb = total_bytes / (1024.0 * 1024.0)
    print(f"[SFX] Total: {len(generators)} WAV files, {total_bytes} bytes ({mb:.2f} MB, budget < 2.50 MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
