#!/usr/bin/env python3
"""Synthesizes 5 crisp automotive tactile UI sound effects for Bus Simulator Viet Nam (v0.1.16)."""

import math
import os
import struct
import wave

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "audio")
SAMPLE_RATE = 22050


def write_wav(filename: str, samples: list[float]) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(round(clamped * 32767.0))))
        wf.writeframes(bytes(frames))
    print(f"Generated {filename} ({os.path.getsize(path)} bytes)")


def synth_click() -> list[float]:
    dur = 0.048
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 95.0)
        body = 0.55 * math.sin(2.0 * math.pi * (820.0 - 340.0 * t / dur) * t)
        snap = 0.35 * math.sin(2.0 * math.pi * 2450.0 * t) * math.exp(-t * 240.0)
        out.append((body + snap) * env * 0.85)
    return out


def synth_toggle() -> list[float]:
    dur = 0.068
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env1 = math.exp(-t * 110.0)
        p1 = 0.45 * math.sin(2.0 * math.pi * 640.0 * t) * env1
        p2 = 0.0
        if t >= 0.018:
            t2 = t - 0.018
            env2 = math.exp(-t2 * 85.0)
            p2 = 0.52 * math.sin(2.0 * math.pi * 1120.0 * t2) * env2
        out.append((p1 + p2) * 0.82)
    return out


def synth_tab() -> list[float]:
    dur = 0.056
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 82.0)
        f = 720.0 + 480.0 * (t / dur)
        sig = 0.52 * math.sin(2.0 * math.pi * f * t) + 0.22 * math.sin(2.0 * math.pi * 1680.0 * t) * math.exp(-t * 190.0)
        out.append(sig * env * 0.80)
    return out


def synth_back() -> list[float]:
    dur = 0.072
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 68.0)
        f = 680.0 - 310.0 * (t / dur)
        sig = 0.58 * math.sin(2.0 * math.pi * f * t) + 0.18 * math.sin(2.0 * math.pi * 320.0 * t)
        out.append(sig * env * 0.78)
    return out


def synth_confirm() -> list[float]:
    dur = 0.145
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        # Two crisp automotive relay chime steps (C5 -> G5)
        s = 0.0
        if t < 0.065:
            e1 = math.sin(min(1.0, t / 0.004) * math.pi * 0.5) * math.exp(-t * 36.0)
            s += 0.45 * math.sin(2.0 * math.pi * 523.25 * t) * e1
            s += 0.18 * math.sin(2.0 * math.pi * 1046.5 * t) * e1
        if t >= 0.042:
            t2 = t - 0.042
            e2 = math.sin(min(1.0, t2 / 0.005) * math.pi * 0.5) * math.exp(-t2 * 24.0)
            s += 0.50 * math.sin(2.0 * math.pi * 783.99 * t2) * e2
            s += 0.20 * math.sin(2.0 * math.pi * 1567.98 * t2) * e2
        out.append(s * 0.78)
    return out


def main() -> None:
    write_wav("ui_click.wav", synth_click())
    write_wav("ui_toggle.wav", synth_toggle())
    write_wav("ui_tab.wav", synth_tab())
    write_wav("ui_back.wav", synth_back())
    write_wav("ui_confirm.wav", synth_confirm())


if __name__ == "__main__":
    main()
