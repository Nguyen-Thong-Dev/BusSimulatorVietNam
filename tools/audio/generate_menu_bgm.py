#!/usr/bin/env python3
"""Truck Simulator: Ultimate-Style Electronic BGM Composer (Bus Simulator Viet Nam v0.1.26).

100% original, royalty-free, ZERO-GUITAR modern electronic simulator soundtrack (Stereo 44.1 kHz):
  1. bgm_menu_empire   : "De Che Nha Xe" (Fleet Empire) - 120 BPM Melodic Deep House (~82s)
  2. bgm_menu_pulse    : "Nhip Cao Toc" (Highway Pulse) - 124 BPM Progressive Synth (~83s)
  3. bgm_menu_terminal : "Ben Xe Hien Dai" (Neon Terminal) - 112 BPM Modern Future-Pop / Chill-House (~83s)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from typing import Dict, List, Sequence, Tuple

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from menu_bgm_synth import (
    SR,
    apply_sidechain_duck,
    apply_stereo_delay,
    apply_stereo_reverb,
    fft_eq_filter,
    make_plate_hall_ir,
    master_electronic_track,
    mix_stereo,
    mix_stereo_pair,
    synth_drop_impact,
    synth_electronic_bass,
    synth_electronic_pluck,
    synth_finger_snap,
    synth_house_clap,
    synth_house_hihat,
    synth_house_kick,
    synth_house_piano,
    synth_riser_sweep,
    synth_supersaw_pad,
    synth_tight_snare,
    synth_warm_lead_pluck,
    write_stereo_wav,
)

BLENDER_EXE = (
    os.environ.get("BLENDER_EXE")
    or shutil.which("blender")
    or r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
)


def add_pluck_chord(
    stem: np.ndarray,
    midis: Sequence[float],
    t0: float,
    dur_s: float,
    vel: float,
    brightness: float,
    rng: np.random.Generator,
    gain: float = 0.20,
) -> None:
    """Glossy stereo chord pluck (all voices tightly aligned like a real hardware synth!)."""
    for i, m in enumerate(midis):
        pan = (i - (len(midis) - 1) * 0.5) * 0.14
        tone = synth_electronic_pluck(
            midi=m, dur_s=dur_s, vel=vel, brightness=brightness,
            pan=pan, seed=int(rng.integers(1, 1_000_000)),
        )
        mix_stereo_pair(stem, tone, t0, gain=gain)


def add_piano_chord(
    stem: np.ndarray,
    midis: Sequence[float],
    t0: float,
    dur_s: float,
    vel: float,
    gain: float = 0.22,
) -> None:
    """Clean modern House piano chord with subtle natural roll."""
    for i, m in enumerate(midis):
        pan = -0.18 + (i / max(1, len(midis) - 1)) * 0.36
        tone = synth_house_piano(midi=m, dur_s=dur_s, vel=vel, pan=pan)
        mix_stereo_pair(stem, tone, t0 + i * 0.007, gain=gain)


def add_spacious_melody(
    stem: np.ndarray,
    events: Sequence[Tuple[float, float, float, float]],
    t_bar: float,
    beat_s: float,
    style: str,
    rng: np.random.Generator,
    pan: float = 0.0,
    gain: float = 0.30,
) -> None:
    """Spacious, classy electronic hook: (beat_pos, midi, dur_beats, vel)."""
    for bp, m, db, vel in events:
        t0 = t_bar + bp * beat_s
        dur = max(0.14, db * beat_s)
        if style == "piano":
            tone = synth_house_piano(midi=m, dur_s=dur, vel=vel, pan=pan)
        else:
            tone = synth_warm_lead_pluck(
                midi=m, dur_s=dur, vel=vel, pan=pan, style=style,
                seed=int(rng.integers(1, 1_000_000)),
            )
        mix_stereo_pair(stem, tone, t0, gain=gain)


def add_build_snare_roll(stem: np.ndarray, t_bar: float, beat_s: float, is_last_bar: bool, rng: np.random.Generator) -> None:
    """Sleek electronic build-up snare crescendo (8ths -> 16ths before drop)."""
    if not is_last_bar:
        for s in range(8):
            v = 0.36 + 0.34 * (s / 7.0)
            mix_stereo(stem, synth_tight_snare(v, seed=int(rng.integers(1, 99999))), t_bar + s * 0.5 * beat_s, gain=0.34)
    else:
        for s in range(12):  # leaves final beat clean for dramatic drop breath!
            v = 0.44 + 0.44 * (s / 11.0)
            mix_stereo(stem, synth_tight_snare(v, seed=int(rng.integers(1, 99999))), t_bar + s * 0.25 * beat_s, gain=0.38)
        mix_stereo_pair(stem, synth_house_clap(0.84, seed=int(rng.integers(1, 99999))), t_bar + 3.0 * beat_s, gain=0.40)


# ===========================================================================
# TRACK 1: DE CHE NHA XE (Fleet Empire) - 120 BPM Melodic Deep House, 40 bars (~82s)
# ===========================================================================

def compose_track_1_empire() -> Tuple[np.ndarray, dict]:
    bpm = 120.0
    beat_s = 60.0 / bpm  # 0.500s
    bar_s = beat_s * 4.0  # 2.000s
    n_bars = 40
    total_s = n_bars * bar_s + 1.8
    n_samples = int(round(total_s * SR))
    rng = np.random.default_rng(2621)

    # Inspiring Melodic Deep House voicings (Fmaj9 -> G6 -> Am9 -> Em7/G & Cmaj9)
    # Kept cleanly in warm mid-register (no mud, no squeak!)
    chords: Dict[str, Tuple[int, List[int], List[int]]] = {
        # name: (bass_midi, pad_midis, pluck_midis)
        "Fmaj9": (41, [53, 57, 60, 64], [57, 60, 64, 67]),
        "G6":    (43, [55, 59, 62, 64], [59, 62, 64, 67]),
        "Am9":   (45, [55, 59, 60, 64], [57, 60, 64, 67]),
        "Em7":   (40, [55, 59, 62, 64], [55, 59, 62, 67]),
        "Cmaj9": (36, [52, 55, 59, 62], [55, 59, 62, 64]),
        "Dm9":   (38, [53, 57, 60, 64], [57, 60, 64, 69]),
    }

    progression = [
        # Intro (0-3): sleek filtered plucks + 4x4 deep kick
        "Fmaj9", "G6", "Am9", "Em7",
        # Groove Verse (4-11): deep FM bass + hats + spacious piano
        "Fmaj9", "G6", "Am9", "Cmaj9",
        "Fmaj9", "G6", "Am9", "Em7",
        # Build-Up (12-15): opening plucks + riser sweep
        "Fmaj9", "G6", "Am9", "G6",
        # Drop 1 / Showcase Chorus (16-23): sidechained supersaw + full groove + breathing hook
        "Fmaj9", "G6", "Am9", "Cmaj9",
        "Fmaj9", "G6", "Am9", "Em7",
        # Atmospheric Breakdown (24-27) + Build 2 (28-31)
        "Dm9", "Fmaj9", "Cmaj9", "G6",
        "Fmaj9", "G6", "Am9", "G6",
        # Final Drop 2 & Sleek Outro (32-39)
        "Fmaj9", "G6", "Am9", "Cmaj9",
        "Fmaj9", "G6", "Cmaj9", "Cmaj9",
    ]

    stem_drums = np.zeros((2, n_samples), dtype=np.float64)
    stem_fx = np.zeros((2, n_samples), dtype=np.float64)
    stem_bass = np.zeros((2, n_samples), dtype=np.float64)
    stem_pads = np.zeros((2, n_samples), dtype=np.float64)
    stem_plucks = np.zeros((2, n_samples), dtype=np.float64)
    stem_piano = np.zeros((2, n_samples), dtype=np.float64)
    stem_lead = np.zeros((2, n_samples), dtype=np.float64)
    kick_times: List[float] = []

    # Rhythmic modern deep-house chord pluck hits (syncopated sleek pulse)
    pluck_pat = [(0.0, 0.35, 0.84), (0.75, 0.30, 0.72), (1.5, 0.35, 0.80), (2.25, 0.30, 0.70), (3.0, 0.35, 0.78), (3.5, 0.25, 0.66)]

    for bar, cname in enumerate(progression):
        t_bar = bar * bar_s
        bass_m, pad_m, plk_m = chords[cname]
        in_intro = bar < 4
        in_verse = 4 <= bar < 12
        in_build = (12 <= bar < 16) or (28 <= bar < 32)
        in_drop = (16 <= bar < 24) or (32 <= bar < 39)
        in_break = 24 <= bar < 28
        is_end = bar == 39

        # 1. Modern Electronic House Drums
        if is_end:
            mix_stereo(stem_drums, synth_house_kick(0.92, deep=True), t_bar, gain=0.52)
            mix_stereo_pair(stem_fx, synth_drop_impact(0.45, seed=199), t_bar, gain=0.32)
            kick_times.append(t_bar)
        elif in_break:
            # Atmospheric classy finger-snaps on 2 & 4
            for sb in [1.0, 3.0]:
                mix_stereo_pair(stem_drums, synth_finger_snap(0.70, seed=100 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.34)
        elif in_build:
            # Kick drops out on last 2 bars of build for sleek anticipation!
            if bar in (12, 13, 28, 29):
                for kb in [0.0, 1.0, 2.0, 3.0]:
                    mix_stereo(stem_drums, synth_house_kick(0.86, deep=True), t_bar + kb * beat_s, gain=0.46)
                    kick_times.append(t_bar + kb * beat_s)
            if bar in (14, 15, 30, 31):
                add_build_snare_roll(stem_drums, t_bar, beat_s, is_last_bar=(bar in (15, 31)), rng=rng)
            if bar in (14, 30):
                mix_stereo_pair(stem_fx, synth_riser_sweep(bar_s * 2.0, vel=0.42, seed=200 + bar), t_bar, gain=0.34)
        else:
            # Clean 4-on-the-floor Melodic Deep House kick!
            for kb in [0.0, 1.0, 2.0, 3.0]:
                mix_stereo(stem_drums, synth_house_kick(0.94, deep=True), t_bar + kb * beat_s, gain=0.52)
                kick_times.append(t_bar + kb * beat_s)
            # Crisp clap / snap on 2 & 4
            for sb in [1.0, 3.0]:
                if in_intro:
                    mix_stereo_pair(stem_drums, synth_finger_snap(0.72, seed=300 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.36)
                else:
                    mix_stereo_pair(stem_drums, synth_house_clap(0.80 if in_drop else 0.66, seed=350 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.38)
            # Sleek modern 16th hi-hats + off-beat open hat in Verse & Drop
            if not in_intro or bar >= 2:
                for s in range(16):
                    bp = s * 0.25
                    is_open = (s in (2, 6, 10, 14)) and in_drop
                    v_hh = 0.44 if is_open else (0.34 if s % 4 == 2 else (0.24 if s % 2 == 0 else 0.14))
                    if in_intro:
                        v_hh *= 0.65
                    mix_stereo(stem_drums, synth_house_hihat(v_hh, open_hat=is_open, seed=400 + bar * 32 + s), t_bar + bp * beat_s, gain=0.22, pan=0.18 if s % 2 == 0 else -0.14)
            if bar in (16, 32):
                mix_stereo_pair(stem_fx, synth_drop_impact(0.56, seed=500 + bar), t_bar, gain=0.38)

        # 2. Thick Modern Deep-House Sub/FM Bass
        if is_end:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 1.1, 0.88, "reese_warm"), t_bar, gain=0.50)
        elif in_verse or in_drop:
            # Signature syncopated deep-house rubbery bassline!
            b_hits = [(0.0, 0.72, 0.90), (0.75, 0.65, 0.82), (1.5, 0.65, 0.84), (2.25, 0.65, 0.80), (3.0, 0.75, 0.86)]
            for bp, db, bv in b_hits:
                mix_stereo(stem_bass, synth_electronic_bass(bass_m, db * beat_s, bv, "deep_house"), t_bar + bp * beat_s, gain=0.48)
        elif in_break:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 0.95, 0.78, "reese_warm"), t_bar, gain=0.44)

        # 3. Wide Lush Supersaw Atmospheric Pads (sidechained to kick!)
        if in_drop or in_break or in_build or is_end:
            br = 0.66 if in_drop else (0.42 + 0.08 * (bar % 4) if in_build else 0.40)
            pad = synth_supersaw_pad(pad_m, bar_s * (1.2 if is_end else 0.98), vel=0.72 if in_drop else 0.56, brightness=br, attack_s=0.18 if in_drop else 0.45, release_s=0.80, seed=600 + bar)
            mix_stereo_pair(stem_pads, pad, t_bar, gain=0.36 if in_drop else 0.28)
        elif in_intro or in_verse:
            pad = synth_supersaw_pad(pad_m[:3], bar_s * 0.98, vel=0.44, brightness=0.32, attack_s=0.50, release_s=0.60, seed=600 + bar)
            mix_stereo_pair(stem_pads, pad, t_bar, gain=0.22)

        # 4. Glossy Filter-Swept Electronic Chord Plucks (Truck Sim Ultimate backbone!)
        if not in_break and not is_end:
            plk_bright = 0.76 if in_drop else (0.45 + 0.12 * (bar % 4) if in_build else (0.42 if in_intro else 0.58))
            for bp, db, pv in pluck_pat:
                add_pluck_chord(stem_plucks, plk_m, t_bar + bp * beat_s, db * beat_s, pv, plk_bright, rng, gain=0.17 if in_drop else 0.15)
        elif is_end:
            add_pluck_chord(stem_plucks, plk_m + [72], t_bar, beat_s * 1.8, 0.86, 0.72, rng, gain=0.20)

        # 5. Clean Modern House Piano Chords (Verse, Breakdown & Drop warmth)
        if in_break or is_end:
            add_piano_chord(stem_piano, pad_m + [pad_m[0] + 12], t_bar, bar_s * 0.95, 0.80, gain=0.24)
        elif in_verse:
            add_piano_chord(stem_piano, pad_m, t_bar, beat_s * 1.6, 0.74, gain=0.20)
            add_piano_chord(stem_piano, pad_m, t_bar + 2.5 * beat_s, beat_s * 1.2, 0.66, gain=0.18)

    # 6. Spacious, Breathing, Confident Electronic Hooks (warm register G4..E5 - ZERO arcade squeak!)
    # Notice the generous space between notes - sleek, modern, relaxing & inspiring!
    hook_verse = {
        4:  [(0.0, 69, 1.25, 0.78), (1.5, 72, 1.5, 0.82)],
        5:  [(0.0, 71, 1.25, 0.78), (2.0, 67, 1.5, 0.74)],
        6:  [(0.0, 69, 1.5, 0.80), (2.0, 72, 1.0, 0.78), (3.0, 74, 0.9, 0.80)],
        7:  [(0.0, 76, 2.2, 0.82)],
        8:  [(0.0, 72, 1.25, 0.80), (1.5, 74, 1.5, 0.82)],
        9:  [(0.0, 71, 1.25, 0.78), (2.0, 67, 1.5, 0.74)],
        10: [(0.0, 69, 1.5, 0.80), (2.5, 72, 1.2, 0.78)],
        11: [(0.0, 71, 2.2, 0.78)],
    }
    hook_drop = [
        [(0.0, 72, 1.0, 0.84), (1.5, 76, 1.25, 0.88), (3.0, 74, 0.85, 0.82)],
        [(0.0, 74, 1.25, 0.86), (1.5, 71, 1.5, 0.82)],
        [(0.0, 72, 1.0, 0.84), (1.5, 76, 1.25, 0.88), (3.0, 79, 0.9, 0.90)],
        [(0.0, 76, 2.4, 0.86)],
        [(0.0, 72, 1.0, 0.84), (1.5, 74, 1.25, 0.86), (3.0, 76, 0.85, 0.88)],
        [(0.0, 74, 1.25, 0.86), (1.5, 71, 1.5, 0.82)],
        [(0.0, 72, 1.5, 0.86), (2.0, 74, 1.0, 0.84), (3.0, 72, 0.9, 0.82)],
        [(0.0, 71, 2.2, 0.82)],
    ]
    hook_break = {
        24: [(0.5, 72, 1.5, 0.78), (2.5, 74, 1.3, 0.80)],
        25: [(0.0, 76, 2.5, 0.82)],
        26: [(0.5, 74, 1.5, 0.78), (2.5, 72, 1.3, 0.76)],
        27: [(0.0, 71, 2.6, 0.78)],
    }

    for b, evs in hook_verse.items():
        add_spacious_melody(stem_lead, evs, b * bar_s, beat_s, "piano", rng, pan=0.06, gain=0.28)
    for drop_start in (16, 32):
        for off, evs in enumerate(hook_drop):
            if drop_start + off < 39:
                add_spacious_melody(stem_lead, evs, (drop_start + off) * bar_s, beat_s, "kygo_bell", rng, pan=0.04, gain=0.30)
                add_spacious_melody(stem_lead, evs, (drop_start + off) * bar_s, beat_s, "piano", rng, pan=-0.06, gain=0.16)
    for b, evs in hook_break.items():
        add_spacious_melody(stem_lead, evs, b * bar_s, beat_s, "piano", rng, pan=0.0, gain=0.30)
    add_spacious_melody(stem_lead, [(0.0, 72, 3.2, 0.84)], 39 * bar_s, beat_s, "kygo_bell", rng, pan=0.0, gain=0.30)

    # Stem EQ + Stereo Dotted-8th Delay + Unit-Energy Plate Reverb + REAL SIDECHAIN PUMPING!
    stem_drums = fft_eq_filter(stem_drums, hp_hz=32.0, lp_hz=15500.0, peaks=[(65.0, 1.2, 1.0)])
    stem_bass = fft_eq_filter(stem_bass, hp_hz=28.0, lp_hz=720.0, peaks=[(60.0, 1.6, 0.9), (260.0, 0.8, 1.2)])
    stem_pads = fft_eq_filter(stem_pads, hp_hz=160.0, lp_hz=3400.0, peaks=[(320.0, -2.0, 1.1)])
    stem_plucks = fft_eq_filter(stem_plucks, hp_hz=200.0, lp_hz=8800.0, peaks=[(2400.0, 1.0, 1.2)])
    stem_piano = fft_eq_filter(stem_piano, hp_hz=150.0, lp_hz=7200.0, peaks=[(280.0, -1.5, 1.1)])
    stem_lead = fft_eq_filter(stem_lead, hp_hz=220.0, lp_hz=7800.0)

    stem_plucks = apply_stereo_delay(stem_plucks, beat_s * 0.75, beat_s * 0.5, feedback=0.30, wet=0.22, lp_hz=3400.0)
    stem_lead = apply_stereo_delay(stem_lead, beat_s * 0.75, beat_s * 0.5, feedback=0.34, wet=0.24, lp_hz=3200.0)

    ir = make_plate_hall_ir(rt60_s=1.65, pre_delay_ms=18.0, damping_hz=4600.0, seed=301)
    synth_bus = apply_stereo_reverb(stem_pads + stem_plucks + stem_piano + stem_lead, ir, wet=0.24, dry=1.0)

    # Apply signature modern Deep House sidechain pumping to pads/synths & bass!
    synth_bus = apply_sidechain_duck(synth_bus, kick_times, depth=0.58, release_s=0.17)
    stem_bass = apply_sidechain_duck(stem_bass, kick_times, depth=0.68, release_s=0.14)
    drums_verb = apply_stereo_reverb(stem_drums, ir, wet=0.09, dry=1.0)

    return master_electronic_track(synth_bus + stem_bass + drums_verb + stem_fx, target_rms_db=-13.4, ceiling_db=-1.0, fade_out_s=1.20)


# ===========================================================================
# TRACK 2: NHIP CAO TOC (Highway Pulse) - 124 BPM Progressive Synth, 42 bars (~83s)
# ===========================================================================

def compose_track_2_pulse() -> Tuple[np.ndarray, dict]:
    bpm = 124.0
    beat_s = 60.0 / bpm
    bar_s = beat_s * 4.0
    n_bars = 42
    total_s = n_bars * bar_s + 1.7
    n_samples = int(round(total_s * SR))
    rng = np.random.default_rng(2622)

    # Energetic uplifting G Major / E Minor Progressive House voicings!
    chords: Dict[str, Tuple[int, List[int], List[int]]] = {
        "Cmaj9": (36, [52, 55, 59, 62], [60, 64, 67, 71, 74]),
        "D6":    (38, [54, 57, 59, 62], [62, 66, 69, 71, 74]),
        "Em9":   (40, [55, 59, 62, 66], [64, 67, 71, 74, 76]),
        "Bm7":   (47, [54, 57, 59, 62], [59, 62, 66, 69, 74]),
        "Gadd9": (43, [55, 59, 62, 66], [62, 67, 71, 74, 76]),
        "Am9":   (45, [52, 55, 59, 60], [60, 64, 67, 71, 72]),
    }

    progression = [
        # Intro (0-3): signature rolling 16th highway synth arp + 4x4 kick
        "Cmaj9", "D6", "Em9", "Bm7",
        # Groove Verse (4-11): rolling progressive bass + crisp hats + synth plucks
        "Cmaj9", "D6", "Em9", "Gadd9",
        "Cmaj9", "D6", "Em9", "Bm7",
        # Build-Up 1 (12-15)
        "Am9", "Bm7", "Cmaj9", "D6",
        # Drop 1 - Highway Pulse Anthem (16-23)
        "Gadd9", "D6", "Em9", "Cmaj9",
        "Gadd9", "D6", "Em9", "D6",
        # Sleek Scenic Breakdown (24-27) + Build 2 (28-31)
        "Cmaj9", "D6", "Em9", "Gadd9",
        "Am9", "Bm7", "Cmaj9", "D6",
        # Final Euphoric Drop 2 (32-39) + Outro (40-41)
        "Gadd9", "D6", "Em9", "Cmaj9",
        "Gadd9", "D6", "Cmaj9", "D6",
        "Gadd9", "Gadd9",
    ]

    stem_drums = np.zeros((2, n_samples), dtype=np.float64)
    stem_fx = np.zeros((2, n_samples), dtype=np.float64)
    stem_bass = np.zeros((2, n_samples), dtype=np.float64)
    stem_pads = np.zeros((2, n_samples), dtype=np.float64)
    stem_arp = np.zeros((2, n_samples), dtype=np.float64)
    stem_lead = np.zeros((2, n_samples), dtype=np.float64)
    kick_times: List[float] = []

    arp_order = [0, 1, 2, 3, 4, 3, 2, 1, 0, 2, 3, 4, 2, 3, 1, 2]

    for bar, cname in enumerate(progression):
        t_bar = bar * bar_s
        bass_m, pad_m, arp_m = chords[cname]
        in_intro = bar < 4
        in_verse = 4 <= bar < 12
        in_build = (12 <= bar < 16) or (28 <= bar < 32)
        in_drop = (16 <= bar < 24) or (32 <= bar < 40)
        in_break = 24 <= bar < 28
        in_outro = bar >= 40

        # 1. Driving 124 BPM Progressive Electronic Drums
        if bar == 41:
            mix_stereo(stem_drums, synth_house_kick(0.94, deep=False), t_bar, gain=0.52)
            mix_stereo_pair(stem_fx, synth_drop_impact(0.46, seed=799), t_bar, gain=0.34)
            kick_times.append(t_bar)
        elif in_break:
            for sb in [1.0, 3.0]:
                mix_stereo_pair(stem_drums, synth_finger_snap(0.68, seed=700 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.32)
        elif in_build:
            if bar in (12, 13, 28, 29):
                for kb in [0.0, 1.0, 2.0, 3.0]:
                    mix_stereo(stem_drums, synth_house_kick(0.88, deep=False), t_bar + kb * beat_s, gain=0.46)
                    kick_times.append(t_bar + kb * beat_s)
            if bar in (14, 15, 30, 31):
                add_build_snare_roll(stem_drums, t_bar, beat_s, is_last_bar=(bar in (15, 31)), rng=rng)
            if bar in (14, 30):
                mix_stereo_pair(stem_fx, synth_riser_sweep(bar_s * 2.0, vel=0.46, seed=720 + bar), t_bar, gain=0.36)
        else:
            for kb in [0.0, 1.0, 2.0, 3.0]:
                mix_stereo(stem_drums, synth_house_kick(0.95, deep=False), t_bar + kb * beat_s, gain=0.52)
                kick_times.append(t_bar + kb * beat_s)
            for sb in [1.0, 3.0]:
                if not in_intro:
                    mix_stereo_pair(stem_drums, synth_house_clap(0.84 if in_drop else 0.68, seed=760 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.40)
            for s in range(16):
                bp = s * 0.25
                is_open = (s in (2, 6, 10, 14)) and (in_drop or bar == 40)
                v_hh = 0.48 if is_open else (0.34 if s % 4 == 2 else (0.24 if s % 2 == 0 else 0.14))
                if in_intro:
                    v_hh *= 0.65
                mix_stereo(stem_drums, synth_house_hihat(v_hh, open_hat=is_open, seed=800 + bar * 32 + s), t_bar + bp * beat_s, gain=0.23, pan=0.20 if s % 2 == 0 else -0.16)
            if bar in (16, 32):
                mix_stereo_pair(stem_fx, synth_drop_impact(0.60, seed=850 + bar), t_bar, gain=0.40)

        # 2. Rolling 16th-Note Progressive Electronic Bassline (pure highway speed!)
        if bar == 41:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 1.1, 0.90, "reese_warm"), t_bar, gain=0.50)
        elif in_verse or in_drop or bar == 40:
            # Iconic Deadmau5 / Progressive rolling off-beat 16th bass pulse!
            for s in range(16):
                if s % 4 == 0:
                    continue  # leaves exact room for kick punch + sidechain!
                bp = s * 0.25
                bm = bass_m + (12 if (in_drop and s % 4 == 2) else 0)
                bv = 0.88 if s % 4 == 2 else 0.72
                mix_stereo(stem_bass, synth_electronic_bass(bm, beat_s * 0.20, bv, "prog_rolling"), t_bar + bp * beat_s, gain=0.44)
        elif in_break:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 0.95, 0.80, "reese_warm"), t_bar, gain=0.44)

        # 3. Wide Sidechained Supersaw Chords (huge progressive atmosphere!)
        if in_drop or in_break or in_build or in_outro:
            br = 0.72 if in_drop else (0.44 + 0.09 * (bar % 4) if in_build else 0.42)
            pad = synth_supersaw_pad(pad_m, bar_s * (1.2 if bar == 41 else 0.98), vel=0.76 if in_drop else 0.56, brightness=br, attack_s=0.14 if in_drop else 0.45, release_s=0.75, seed=900 + bar)
            mix_stereo_pair(stem_pads, pad, t_bar, gain=0.38 if in_drop else 0.28)
        else:
            pad = synth_supersaw_pad(pad_m[:3], bar_s * 0.98, vel=0.46, brightness=0.36, attack_s=0.45, release_s=0.55, seed=900 + bar)
            mix_stereo_pair(stem_pads, pad, t_bar, gain=0.22)

        # 4. Signature Rolling 16th-Note Stereo Highway Arpeggio!
        if bar < 41:
            arp_br = 0.82 if in_drop else (0.45 + 0.11 * (bar % 4) if in_build else (0.48 if in_intro else (0.42 if in_break else 0.64)))
            step_inc = 2 if in_break else 1  # half-speed airy 8th arp in breakdown, crisp 16th elsewhere!
            for s in range(0, 16, step_inc):
                bp = s * 0.25
                m_arp = arp_m[arp_order[s] % len(arp_m)]
                vel_a = 0.82 if (s % 4 == 0) else (0.68 if s % 2 == 0 else 0.54)
                pan_a = -0.35 + 0.70 * ((s % 8) / 7.0)
                tone = synth_electronic_pluck(
                    midi=m_arp, dur_s=beat_s * (0.38 if in_break else 0.21), vel=vel_a,
                    brightness=arp_br, pan=pan_a, seed=1000 + bar * 32 + s,
                )
                mix_stereo_pair(stem_arp, tone, t_bar + bp * beat_s, gain=0.23 if in_drop else 0.20)
        else:
            add_pluck_chord(stem_arp, arp_m[:4], t_bar, beat_s * 1.8, 0.88, 0.76, rng, gain=0.20)

    # 5. Soaring, Spacious, Inspiring Progressive Drop Hook (warm rich future_lead, breathing phrasing!)
    hook_drop = [
        [(0.0, 74, 1.25, 0.86), (1.5, 76, 1.0, 0.86), (2.5, 79, 1.35, 0.90)],
        [(0.0, 78, 1.5, 0.86), (2.0, 74, 1.6, 0.82)],
        [(0.0, 76, 1.25, 0.86), (1.5, 74, 1.0, 0.84), (2.5, 71, 1.35, 0.84)],
        [(0.0, 72, 1.5, 0.84), (2.0, 74, 1.6, 0.86)],
        [(0.0, 74, 1.25, 0.88), (1.5, 76, 1.0, 0.88), (2.5, 79, 1.35, 0.92)],
        [(0.0, 81, 1.5, 0.90), (2.0, 78, 1.6, 0.86)],
        [(0.0, 79, 1.5, 0.90), (2.0, 76, 1.0, 0.84), (3.0, 74, 0.9, 0.84)],
        [(0.0, 74, 2.4, 0.86)],
    ]
    hook_verse = {
        4:  [(0.0, 71, 1.5, 0.78), (2.0, 74, 1.5, 0.80)],
        5:  [(0.0, 76, 2.2, 0.82)],
        6:  [(0.0, 74, 1.5, 0.80), (2.0, 71, 1.5, 0.78)],
        7:  [(0.0, 74, 2.2, 0.80)],
        8:  [(0.0, 76, 1.5, 0.82), (2.0, 79, 1.5, 0.84)],
        9:  [(0.0, 78, 2.2, 0.82)],
        10: [(0.0, 76, 1.5, 0.82), (2.0, 74, 1.5, 0.80)],
        11: [(0.0, 71, 2.2, 0.78)],
    }

    for b, evs in hook_verse.items():
        add_spacious_melody(stem_lead, evs, b * bar_s, beat_s, "piano", rng, pan=0.0, gain=0.28)
    for drop_start in (16, 32):
        for off, evs in enumerate(hook_drop):
            add_spacious_melody(stem_lead, evs, (drop_start + off) * bar_s, beat_s, "future_lead", rng, pan=0.0, gain=0.30)
    add_spacious_melody(stem_lead, [(0.0, 74, 1.5, 0.84), (2.0, 79, 1.6, 0.88)], 40 * bar_s, beat_s, "future_lead", rng, pan=0.0, gain=0.28)
    add_spacious_melody(stem_lead, [(0.0, 79, 3.2, 0.86)], 41 * bar_s, beat_s, "future_lead", rng, pan=0.0, gain=0.28)

    stem_drums = fft_eq_filter(stem_drums, hp_hz=32.0, lp_hz=15800.0, peaks=[(65.0, 1.2, 1.0)])
    stem_bass = fft_eq_filter(stem_bass, hp_hz=28.0, lp_hz=820.0, peaks=[(62.0, 1.6, 0.9), (320.0, 1.0, 1.2)])
    stem_pads = fft_eq_filter(stem_pads, hp_hz=170.0, lp_hz=3800.0, peaks=[(320.0, -2.0, 1.1)])
    stem_arp = fft_eq_filter(stem_arp, hp_hz=220.0, lp_hz=9600.0, peaks=[(2800.0, 1.2, 1.2)])
    stem_lead = fft_eq_filter(stem_lead, hp_hz=200.0, lp_hz=7600.0, peaks=[(1600.0, 0.8, 1.0)])

    stem_arp = apply_stereo_delay(stem_arp, beat_s * 0.75, beat_s * 0.5, feedback=0.28, wet=0.20, lp_hz=3800.0)
    stem_lead = apply_stereo_delay(stem_lead, beat_s * 0.75, beat_s * 0.5, feedback=0.34, wet=0.24, lp_hz=3200.0)

    ir = make_plate_hall_ir(rt60_s=1.75, pre_delay_ms=18.0, damping_hz=5000.0, seed=302)
    synth_bus = apply_stereo_reverb(stem_pads + stem_arp + stem_lead, ir, wet=0.24, dry=1.0)
    synth_bus = apply_sidechain_duck(synth_bus, kick_times, depth=0.62, release_s=0.16)
    stem_bass = apply_sidechain_duck(stem_bass, kick_times, depth=0.58, release_s=0.11)
    drums_verb = apply_stereo_reverb(stem_drums, ir, wet=0.09, dry=1.0)

    return master_electronic_track(synth_bus + stem_bass + drums_verb + stem_fx, target_rms_db=-13.3, ceiling_db=-1.0, fade_out_s=1.15)


# ===========================================================================
# TRACK 3: BEN XE HIEN DAI (Neon Terminal) - 112 BPM Modern Future-Pop / Chill-House (~83s)
# ===========================================================================

def compose_track_3_terminal() -> Tuple[np.ndarray, dict]:
    bpm = 112.0
    beat_s = 60.0 / bpm
    bar_s = beat_s * 4.0
    n_bars = 38
    total_s = n_bars * bar_s + 1.8
    n_samples = int(round(total_s * SR))
    rng = np.random.default_rng(2623)

    # Fresh, glossy, bright D Major Future-Pop / Chill-House voicings (ZERO sadness!)
    chords: Dict[str, Tuple[int, List[int], List[int]]] = {
        "Gmaj9": (43, [54, 57, 59, 62], [59, 62, 66, 69]),
        "A6":    (45, [52, 57, 61, 66], [61, 64, 66, 69]),
        "Bm9":   (47, [54, 57, 59, 61], [59, 61, 66, 69]),
        "F#m7":  (42, [54, 57, 61, 64], [57, 61, 64, 69]),
        "Dmaj9": (38, [54, 57, 61, 64], [57, 61, 64, 66]),
        "Em9":   (40, [55, 59, 62, 66], [59, 62, 66, 67]),
    }

    progression = [
        # Intro (0-3): glossy showroom piano + finger snaps + warm pad
        "Gmaj9", "A6", "Bm9", "F#m7",
        # Groove Verse (4-11): deep smooth Reese/sub bass + crisp snaps/claps + future plucks
        "Gmaj9", "A6", "Bm9", "Dmaj9",
        "Gmaj9", "A6", "Bm9", "F#m7",
        # Build (12-13): short crisp 2-bar electronic lift
        "Em9", "A6",
        # Drop 1 - Glossy Showroom Future-Pop Chorus (14-21)
        "Gmaj9", "A6", "Bm9", "Dmaj9",
        "Gmaj9", "A6", "Dmaj9", "A6",
        # Stylish Breakdown (22-25) + Build 2 (26-27)
        "Gmaj9", "F#m7", "Em9", "Dmaj9",
        "Em9", "A6",
        # Final Drop 2 (28-35) + Sleek Outro (36-37)
        "Gmaj9", "A6", "Bm9", "Dmaj9",
        "Gmaj9", "A6", "Dmaj9", "A6",
        "Gmaj9", "Dmaj9",
    ]

    stem_drums = np.zeros((2, n_samples), dtype=np.float64)
    stem_fx = np.zeros((2, n_samples), dtype=np.float64)
    stem_bass = np.zeros((2, n_samples), dtype=np.float64)
    stem_pads = np.zeros((2, n_samples), dtype=np.float64)
    stem_plucks = np.zeros((2, n_samples), dtype=np.float64)
    stem_piano = np.zeros((2, n_samples), dtype=np.float64)
    stem_lead = np.zeros((2, n_samples), dtype=np.float64)
    kick_times: List[float] = []

    future_pluck_pat = [(0.0, 0.45, 0.86), (0.75, 0.40, 0.78), (1.5, 0.45, 0.84), (2.5, 0.40, 0.78), (3.25, 0.40, 0.74)]

    for bar, cname in enumerate(progression):
        t_bar = bar * bar_s
        bass_m, pad_m, plk_m = chords[cname]
        in_intro = bar < 4
        in_verse = 4 <= bar < 12
        in_build = bar in (12, 13, 26, 27)
        in_drop = (14 <= bar < 22) or (28 <= bar < 36)
        in_break = 22 <= bar < 26
        is_end = bar == 37

        # 1. Sleek Future-Pop / Chill-House Electronic Beat (112 BPM!)
        if is_end:
            mix_stereo(stem_drums, synth_house_kick(0.90, deep=True), t_bar, gain=0.50)
            mix_stereo_pair(stem_fx, synth_drop_impact(0.44, seed=1299), t_bar, gain=0.32)
            kick_times.append(t_bar)
        elif in_break:
            for sb in [1.0, 3.0]:
                mix_stereo_pair(stem_drums, synth_finger_snap(0.72, seed=1100 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.36)
        elif in_build:
            add_build_snare_roll(stem_drums, t_bar, beat_s, is_last_bar=(bar in (13, 27)), rng=rng)
            if bar in (12, 26):
                mix_stereo_pair(stem_fx, synth_riser_sweep(bar_s * 2.0, vel=0.40, seed=1120 + bar), t_bar, gain=0.32)
        else:
            # Modern bouncy chill-house kick (4x4 in Drop, syncopated sleek kick in Verse/Intro!)
            k_pts = [0.0, 1.0, 2.0, 3.0] if in_drop else [0.0, 1.75, 2.5]
            if in_intro:
                k_pts = [0.0, 2.0]
            for kb in k_pts:
                mix_stereo(stem_drums, synth_house_kick(0.92, deep=True), t_bar + kb * beat_s, gain=0.50)
                kick_times.append(t_bar + kb * beat_s)
            # Signature Future-Pop layered finger-snap + soft wide clap on 2 & 4
            for sb in [1.0, 3.0]:
                mix_stereo_pair(stem_drums, synth_finger_snap(0.76, seed=1160 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.36)
                if in_drop or in_verse:
                    mix_stereo_pair(stem_drums, synth_house_clap(0.72 if in_drop else 0.50, seed=1180 + bar * 4 + int(sb)), t_bar + sb * beat_s, gain=0.34)
            # Crisp 16th hats
            if not in_intro or bar >= 2:
                for s in range(16):
                    bp = s * 0.25
                    is_open = (s in (6, 14)) and in_drop
                    v_hh = 0.42 if is_open else (0.30 if s % 4 == 2 else (0.20 if s % 2 == 0 else 0.12))
                    mix_stereo(stem_drums, synth_house_hihat(v_hh, open_hat=is_open, seed=1200 + bar * 32 + s), t_bar + bp * beat_s, gain=0.20, pan=0.20 if s % 2 == 0 else -0.16)
            if bar in (14, 28):
                mix_stereo_pair(stem_fx, synth_drop_impact(0.52, seed=1250 + bar), t_bar, gain=0.36)

        # 2. Silky Warm Electronic Sub / Reese Bass
        if is_end:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 1.15, 0.88, "reese_warm"), t_bar, gain=0.50)
        elif in_verse or in_drop or bar == 36:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, beat_s * 1.65, 0.88, "reese_warm"), t_bar, gain=0.48)
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, beat_s * 1.35, 0.84, "deep_house"), t_bar + 1.75 * beat_s, gain=0.46)
            mix_stereo(stem_bass, synth_electronic_bass(bass_m + 12 if bass_m <= 42 else bass_m, beat_s * 0.70, 0.76, "deep_house"), t_bar + 3.25 * beat_s, gain=0.40)
        elif in_break:
            mix_stereo(stem_bass, synth_electronic_bass(bass_m, bar_s * 0.95, 0.78, "reese_warm"), t_bar, gain=0.44)

        # 3. Glossy Atmospheric Supersaw Pad
        pad_vel = 0.68 if in_drop else (0.54 if (in_break or in_build) else 0.42)
        pad_br = 0.60 if in_drop else 0.36
        pad = synth_supersaw_pad(pad_m, bar_s * (1.2 if is_end else 0.98), vel=pad_vel, brightness=pad_br, attack_s=0.22 if in_drop else 0.50, release_s=0.80, seed=1300 + bar)
        mix_stereo_pair(stem_pads, pad, t_bar, gain=0.34 if in_drop else 0.24)

        # 4. Crisp Future-Pop Stereo Chord Plucks (Kygo / Showroom bounce!)
        if not in_break and not is_end:
            plk_br = 0.78 if in_drop else (0.52 + 0.14 * (bar % 2) if in_build else 0.54)
            for bp, db, pv in future_pluck_pat:
                add_pluck_chord(stem_plucks, plk_m, t_bar + bp * beat_s, db * beat_s, pv, plk_br, rng, gain=0.18 if in_drop else 0.15)
        elif is_end:
            add_pluck_chord(stem_plucks, plk_m + [74], t_bar, beat_s * 2.0, 0.86, 0.74, rng, gain=0.20)

        # 5. Sparkling Modern House Piano (Intro, Breakdown & Verse glow)
        if in_intro or in_break or is_end:
            add_piano_chord(stem_piano, pad_m + [pad_m[0] + 12], t_bar, bar_s * 0.92, 0.78, gain=0.23)
        elif in_verse:
            add_piano_chord(stem_piano, pad_m, t_bar, beat_s * 1.4, 0.72, gain=0.19)
            add_piano_chord(stem_piano, pad_m, t_bar + 2.5 * beat_s, beat_s * 1.2, 0.66, gain=0.17)

    # 6. Sleek, Airy, Optimistic Future-Pop Hook (spacious D Major, F#4..F#5 - pure showroom sunshine!)
    hook_verse = {
        4:  [(0.5, 74, 1.0, 0.80), (1.5, 76, 1.5, 0.82)],
        5:  [(0.0, 73, 1.25, 0.78), (2.0, 69, 1.5, 0.74)],
        6:  [(0.0, 71, 1.5, 0.80), (2.0, 74, 1.5, 0.82)],
        7:  [(0.0, 73, 2.2, 0.80)],
        8:  [(0.5, 74, 1.0, 0.80), (1.5, 78, 1.5, 0.84)],
        9:  [(0.0, 76, 1.25, 0.82), (2.0, 73, 1.5, 0.78)],
        10: [(0.0, 74, 1.5, 0.82), (2.0, 71, 1.5, 0.78)],
        11: [(0.0, 73, 2.2, 0.80)],
    }
    hook_drop = [
        [(0.0, 74, 1.0, 0.86), (1.5, 78, 1.25, 0.90), (3.0, 76, 0.85, 0.84)],
        [(0.0, 76, 1.25, 0.86), (1.5, 73, 1.5, 0.82)],
        [(0.0, 74, 1.0, 0.86), (1.5, 78, 1.25, 0.90), (3.0, 81, 0.9, 0.92)],
        [(0.0, 78, 2.4, 0.88)],
        [(0.0, 74, 1.0, 0.86), (1.5, 76, 1.25, 0.88), (3.0, 78, 0.85, 0.90)],
        [(0.0, 76, 1.25, 0.88), (1.5, 73, 1.5, 0.84)],
        [(0.0, 74, 1.5, 0.88), (2.0, 78, 1.0, 0.86), (3.0, 76, 0.9, 0.84)],
        [(0.0, 73, 2.2, 0.84)],
    ]
    hook_break = {
        22: [(0.5, 74, 1.5, 0.78), (2.5, 76, 1.3, 0.80)],
        23: [(0.0, 73, 2.5, 0.80)],
        24: [(0.5, 71, 1.5, 0.78), (2.5, 74, 1.3, 0.80)],
        25: [(0.0, 78, 2.6, 0.82)],
    }

    for b, evs in hook_verse.items():
        add_spacious_melody(stem_lead, evs, b * bar_s, beat_s, "kygo_bell", rng, pan=0.06, gain=0.28)
    for drop_start in (14, 28):
        for off, evs in enumerate(hook_drop):
            add_spacious_melody(stem_lead, evs, (drop_start + off) * bar_s, beat_s, "kygo_bell", rng, pan=0.04, gain=0.32)
            add_spacious_melody(stem_lead, evs, (drop_start + off) * bar_s, beat_s, "piano", rng, pan=-0.06, gain=0.16)
    for b, evs in hook_break.items():
        add_spacious_melody(stem_lead, evs, b * bar_s, beat_s, "piano", rng, pan=0.0, gain=0.30)
    add_spacious_melody(stem_lead, [(0.0, 74, 1.25, 0.84), (1.5, 78, 1.5, 0.86)], 36 * bar_s, beat_s, "kygo_bell", rng, pan=0.04, gain=0.30)
    add_spacious_melody(stem_lead, [(0.0, 74, 3.2, 0.86)], 37 * bar_s, beat_s, "kygo_bell", rng, pan=0.0, gain=0.30)

    stem_drums = fft_eq_filter(stem_drums, hp_hz=32.0, lp_hz=15500.0, peaks=[(65.0, 1.2, 1.0)])
    stem_bass = fft_eq_filter(stem_bass, hp_hz=28.0, lp_hz=680.0, peaks=[(58.0, 1.6, 0.9), (240.0, 0.9, 1.2)])
    stem_pads = fft_eq_filter(stem_pads, hp_hz=160.0, lp_hz=3200.0, peaks=[(310.0, -2.0, 1.1)])
    stem_plucks = fft_eq_filter(stem_plucks, hp_hz=200.0, lp_hz=9000.0, peaks=[(2500.0, 1.1, 1.2)])
    stem_piano = fft_eq_filter(stem_piano, hp_hz=150.0, lp_hz=7200.0, peaks=[(280.0, -1.5, 1.1)])
    stem_lead = fft_eq_filter(stem_lead, hp_hz=220.0, lp_hz=8000.0)

    stem_plucks = apply_stereo_delay(stem_plucks, beat_s * 0.75, beat_s * 0.5, feedback=0.32, wet=0.24, lp_hz=3400.0)
    stem_lead = apply_stereo_delay(stem_lead, beat_s * 0.75, beat_s * 0.5, feedback=0.34, wet=0.24, lp_hz=3400.0)

    ir = make_plate_hall_ir(rt60_s=1.80, pre_delay_ms=19.0, damping_hz=4600.0, seed=303)
    synth_bus = apply_stereo_reverb(stem_pads + stem_plucks + stem_piano + stem_lead, ir, wet=0.25, dry=1.0)
    synth_bus = apply_sidechain_duck(synth_bus, kick_times, depth=0.56, release_s=0.18)
    stem_bass = apply_sidechain_duck(stem_bass, kick_times, depth=0.64, release_s=0.15)
    drums_verb = apply_stereo_reverb(stem_drums, ir, wet=0.10, dry=1.0)

    return master_electronic_track(synth_bus + stem_bass + drums_verb + stem_fx, target_rms_db=-13.6, ceiling_db=-1.0, fade_out_s=1.20)


def encode_wavs_to_ogg_via_blender(pairs: List[Tuple[str, str]], bitrate: int = 112000) -> None:
    if not os.path.isfile(BLENDER_EXE):
        raise FileNotFoundError(f"Blender executable not found: {BLENDER_EXE}")
    cfg_path = os.path.join(SCRIPT_DIR, "_encode_cfg.json")
    helper_path = os.path.join(SCRIPT_DIR, "_encode_ogg_helper.py")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump({"pairs": pairs, "bitrate": bitrate}, f)
    with open(helper_path, "w", encoding="utf-8") as f:
        f.write(
            "import aud, json\n"
            f"with open({cfg_path!r}, 'r', encoding='utf-8') as fp:\n"
            "    cfg = json.load(fp)\n"
            "for src, dst in cfg['pairs']:\n"
            "    snd = aud.Sound.file(src)\n"
            "    snd.write(dst, rate=44100, channels=aud.CHANNELS_STEREO,\n"
            "              format=aud.FORMAT_FLOAT32, container=aud.CONTAINER_OGG,\n"
            "              codec=aud.CODEC_VORBIS, bitrate=int(cfg['bitrate']))\n"
            "print('OGG_ENCODE_OK', len(cfg['pairs']))\n"
        )
    try:
        proc = subprocess.run(
            [BLENDER_EXE, "--background", "--python", helper_path],
            capture_output=True, text=True, timeout=120, check=False,
        )
        if proc.returncode != 0 or "OGG_ENCODE_OK" not in proc.stdout:
            raise RuntimeError(f"Blender OGG encode failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    finally:
        for p in (cfg_path, helper_path):
            if os.path.isfile(p):
                os.remove(p)


def main() -> int:
    out_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "assets", "audio"))
    os.makedirs(out_dir, exist_ok=True)
    # Remove old guitar/pop-funk previews so only the 3 clean Truck Simulator Ultimate electronic tracks remain
    for old_name in ("bgm_menu_showroom", "bgm_menu_express", "bgm_menu_cruise", "bgm_menu_morning", "bgm_menu_highway", "bgm_menu_midnight"):
        for ext in (".wav", ".ogg"):
            op = os.path.join(out_dir, old_name + ext)
            if os.path.isfile(op):
                os.remove(op)

    tracks = [
        ("bgm_menu_empire", "De Che Nha Xe (Fleet Empire - Melodic Deep House)", compose_track_1_empire),
        ("bgm_menu_pulse", "Nhip Cao Toc (Highway Pulse - Progressive Synth)", compose_track_2_pulse),
        ("bgm_menu_terminal", "Ben Xe Hien Dai (Neon Terminal - Modern Future-Pop)", compose_track_3_terminal),
    ]
    report = []
    ogg_pairs: List[Tuple[str, str]] = []
    t_all = time.perf_counter()

    for slug, title, fn in tracks:
        t0 = time.perf_counter()
        audio, metrics = fn()
        wav_path = os.path.join(SCRIPT_DIR, f"_tmp_{slug}.wav")
        ogg_path = os.path.join(out_dir, f"{slug}.ogg")
        wav_bytes = write_stereo_wav(wav_path, audio)
        ogg_pairs.append((wav_path, ogg_path))
        dt = time.perf_counter() - t0
        entry = {"id": slug, "title": title, "wav_bytes": wav_bytes, "render_s": round(dt, 2), **metrics}
        report.append(entry)
        print(
            f"[RENDER] {slug}: {metrics['duration_s']}s | RMS={metrics['rms_dbfs']} dBFS | "
            f"Peak={metrics['peak_dbfs']} dBFS | Clips={metrics['clipped_samples']} | "
            f"Corr={metrics['stereo_corr']} | {dt:.2f}s"
        )

    print("[ENCODE] Encoding 3 electronic stereo WAVs -> 112 kbps Ogg Vorbis via Blender 5.3 aud...")
    encode_wavs_to_ogg_via_blender(ogg_pairs, bitrate=112000)

    total_ogg = 0
    for entry, (_, ogg_path) in zip(report, ogg_pairs):
        ogg_sz = os.path.getsize(ogg_path)
        total_ogg += ogg_sz
        entry["ogg_bytes"] = ogg_sz
        entry["ogg_mb"] = round(ogg_sz / (1024.0 * 1024.0), 2)
        print(f"[OGG]    {entry['id']}.ogg -> {ogg_sz:,} bytes ({entry['ogg_mb']:.2f} MB)")

    print(f"[DONE]   3 electronic tracks ready in {time.perf_counter() - t_all:.2f}s | Total OGG = {total_ogg / (1024.0 * 1024.0):.2f} MB")
    for wp, _ in ogg_pairs:
        if os.path.isfile(wp):
            os.remove(wp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
