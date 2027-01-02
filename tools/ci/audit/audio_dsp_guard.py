#!/usr/bin/env python3
"""Audio DSP & Container Static Audit Guard for Bus Simulator Viet Nam (ADR-0008 Rev 6.6).

100% Python stdlib (wave + array + struct, < 0.1 s, zero numpy/ffmpeg/soundfile):
  - Parses STREAM_SPECS (world/AudioManager.gd), TRACK_FILES (core/MenuBgm.gd), and
    UI_SFX_KEYS / HORN_PREVIEW_FILES (core/UISfx.gd); verifies assets/audio/ + .import files.
  - Audits WAV PCM metrics: sample rate, duration, clipping peak dBFS, DC offset, RMS floor,
    and looping WAV boundary wrap discontinuity.
  - Audits OGG files: OggS page framing, Vorbis ID header, and granule_position true duration.
"""

import array
import math
import os
import re
import struct
import sys
import time
import wave

from audit.common import IMPORT_UID_RE, REPO_ROOT, SOURCE_FILE_RE, _strip_gd_comments

AUDIO_SAMPLE_RATE_MIN = 22050
AUDIO_SAMPLE_RATE_MAX = 48000
WAV_MIN_DURATION_SEC = 0.02
WAV_MAX_PEAK_DBFS = -0.15
WAV_MAX_DC_OFFSET = 0.03
WAV_MIN_RMS_DBFS = -60.0
WAV_LOOP_MAX_WRAP_STEP = 0.25
OGG_MIN_DURATION_SEC = 0.05
OGG_MIN_CHANNELS = 1
OGG_MAX_CHANNELS = 2

_STREAM_SPEC_ROW_RE = re.compile(
    r'\[\s*["\']([^"\']+)["\']\s*,\s*["\']([^"\']+\.(?:wav|ogg))["\']\s*,\s*(true|false)\s*\]'
)
_QUOTED_STR_RE = re.compile(r'["\']([^"\']+)["\']')


def _extract_const_array_block(gd_text: str, const_name: str) -> str:
    """Return the bracketed [...] initializer for a GDScript const array, or empty string."""
    clean = _strip_gd_comments(gd_text)
    m = re.search(rf"\bconst\s+{re.escape(const_name)}\b[^=]*=\s*\[", clean)
    if not m:
        return ""
    start = m.end() - 1
    depth = 0
    for idx in range(start, len(clean)):
        if clean[idx] == "[":
            depth += 1
        elif clean[idx] == "]":
            depth -= 1
            if depth == 0:
                return clean[start : idx + 1]
    return ""


def parse_audio_references(repo_root: str) -> tuple:
    """Parse referenced audio files and looping WAVs from AudioManager, MenuBgm, and UISfx."""
    referenced, looping_wavs, parse_errors = {}, set(), []

    def _add(fname: str, src: str) -> None:
        referenced.setdefault(fname, set()).add(src)

    am_path = os.path.join(repo_root, "world", "AudioManager.gd")
    if os.path.isfile(am_path):
        try:
            block = _extract_const_array_block(open(am_path, "r", encoding="utf-8").read(), "STREAM_SPECS")
            rows = _STREAM_SPEC_ROW_RE.findall(block)
            if not rows:
                parse_errors.append("[AUDIO_DSP] Could not parse STREAM_SPECS in world/AudioManager.gd.")
            for _key, fname, loop_flag in rows:
                _add(fname, "world/AudioManager.gd:STREAM_SPECS")
                if loop_flag == "true" and fname.lower().endswith(".wav"):
                    looping_wavs.add(fname)
        except OSError as exc:
            parse_errors.append(f"[AUDIO_DSP] Failed reading world/AudioManager.gd: {exc}")

    bgm_path = os.path.join(repo_root, "core", "MenuBgm.gd")
    if os.path.isfile(bgm_path):
        try:
            block = _extract_const_array_block(open(bgm_path, "r", encoding="utf-8").read(), "TRACK_FILES")
            tracks = [s for s in _QUOTED_STR_RE.findall(block) if s.lower().endswith((".ogg", ".wav"))]
            if not tracks:
                parse_errors.append("[AUDIO_DSP] Could not parse TRACK_FILES in core/MenuBgm.gd.")
            for fname in tracks:
                _add(fname, "core/MenuBgm.gd:TRACK_FILES")
        except OSError as exc:
            parse_errors.append(f"[AUDIO_DSP] Failed reading core/MenuBgm.gd: {exc}")

    ui_path = os.path.join(repo_root, "core", "UISfx.gd")
    if os.path.isfile(ui_path):
        try:
            ui_text = open(ui_path, "r", encoding="utf-8").read()
            ui_keys = _QUOTED_STR_RE.findall(_extract_const_array_block(ui_text, "UI_SFX_KEYS"))
            if not ui_keys:
                parse_errors.append("[AUDIO_DSP] Could not parse UI_SFX_KEYS in core/UISfx.gd.")
            for key in ui_keys:
                _add(key if key.lower().endswith(".wav") else f"{key}.wav", "core/UISfx.gd:UI_SFX_KEYS")
            for fname in _QUOTED_STR_RE.findall(_extract_const_array_block(ui_text, "HORN_PREVIEW_FILES")):
                if fname.lower().endswith((".ogg", ".wav")):
                    _add(fname, "core/UISfx.gd:HORN_PREVIEW_FILES")
        except OSError as exc:
            parse_errors.append(f"[AUDIO_DSP] Failed reading core/UISfx.gd: {exc}")

    return referenced, looping_wavs, parse_errors


def _check_audio_import_file(audio_dir: str, fname: str, errors: list) -> None:
    """Verify assets/audio/<fname>.import exists and declares valid uid + source_file."""
    imp_path = os.path.join(audio_dir, f"{fname}.import")
    rel_imp = f"assets/audio/{fname}.import"
    if not os.path.isfile(imp_path):
        errors.append(f"[AUDIO_DSP] Missing .import metadata for referenced audio file: {rel_imp}")
        return
    try:
        imp_text = open(imp_path, "r", encoding="utf-8").read()
    except OSError as exc:
        errors.append(f"[AUDIO_DSP] Failed reading {rel_imp}: {exc}")
        return
    if not IMPORT_UID_RE.search(imp_text):
        errors.append(f"[AUDIO_DSP] Missing uid= in {rel_imp}")
    src_m = SOURCE_FILE_RE.search(imp_text)
    expected_src = f"assets/audio/{fname}"
    if not src_m or src_m.group(1).strip() != expected_src:
        found = src_m.group(1).strip() if src_m else "missing"
        errors.append(f"[AUDIO_DSP] Invalid source_file in {rel_imp} (expected res://{expected_src}, found {found!r})")


def _decode_wav_pcm(raw: bytes, sampwidth: int, nchannels: int):
    """Decode raw PCM bytes via pure stdlib to normalized sample list + frame count."""
    if not raw or nchannels <= 0:
        return None
    if len(raw) % (sampwidth * nchannels) != 0:
        return None
    if sampwidth == 1:
        samples = [(b - 128) / 128.0 for b in raw]
    elif sampwidth == 2:
        arr = array.array("h")
        arr.frombytes(raw)
        if sys.byteorder != "little":
            arr.byteswap()
        inv = 1.0 / 32768.0
        samples = [v * inv for v in arr]
    elif sampwidth == 3:
        inv = 1.0 / 8388608.0
        samples = []
        mv = memoryview(raw)
        for i in range(0, len(raw), 3):
            v = mv[i] | (mv[i + 1] << 8) | (mv[i + 2] << 16)
            if v >= 0x800000:
                v -= 0x1000000
            samples.append(v * inv)
    elif sampwidth == 4:
        arr = array.array("i")
        arr.frombytes(raw)
        if sys.byteorder != "little":
            arr.byteswap()
        inv = 1.0 / 2147483648.0
        samples = [v * inv for v in arr]
    else:
        return None
    if not samples or len(samples) % nchannels != 0:
        return None
    return samples


def _inspect_wav_file(fp: str, rel: str, is_loop: bool, errors: list) -> dict:
    """Run 100% pure-stdlib Python DSP checks on a single WAV file."""
    info = {"peak_db": -120.0, "rms_db": -120.0, "dc_offset": 0.0, "wrap_step": 0.0, "duration_s": 0.0}
    try:
        with wave.open(fp, "rb") as wf:
            ch, sw, sr, nf = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
            raw = wf.readframes(nf)
    except (wave.Error, EOFError, OSError) as exc:
        errors.append(f"[AUDIO_DSP] Corrupt or unreadable WAV {rel}: {exc}")
        return info

    if ch < 1 or ch > 2:
        errors.append(f"[AUDIO_DSP] {rel}: unsupported channel count {ch} (expected 1..2).")
    if sr < AUDIO_SAMPLE_RATE_MIN or sr > AUDIO_SAMPLE_RATE_MAX:
        errors.append(f"[AUDIO_DSP] {rel}: sample rate {sr} Hz outside [{AUDIO_SAMPLE_RATE_MIN}, {AUDIO_SAMPLE_RATE_MAX}] Hz.")
    if sw not in (1, 2, 3, 4):
        errors.append(f"[AUDIO_DSP] {rel}: unsupported PCM sample width {sw} bytes.")
        return info

    dur = (nf / float(sr)) if sr > 0 else 0.0
    info["duration_s"] = dur
    if nf <= 0 or dur < WAV_MIN_DURATION_SEC:
        errors.append(f"[AUDIO_DSP] {rel}: duration {dur:.4f}s < {WAV_MIN_DURATION_SEC:.2f}s minimum.")
        return info

    samples = _decode_wav_pcm(raw, sw, ch)
    if not samples:
        errors.append(f"[AUDIO_DSP] {rel}: truncated or invalid PCM payload ({len(raw)} bytes).")
        return info

    total_samples = len(samples)
    nframes = total_samples // ch
    peak = max(abs(min(samples)), abs(max(samples)))
    peak_db = (20.0 * math.log10(peak)) if peak > 0.0 else -120.0
    sum_sq = sum(s * s for s in samples)
    rms = math.sqrt(sum_sq / float(total_samples))
    rms_db = (20.0 * math.log10(rms)) if rms > 0.0 else -120.0
    dc_offset = max(abs(sum(samples[c::ch]) / float(nframes)) for c in range(ch))
    wrap_step = (
        max(abs(samples[total_samples - ch + c] - samples[c]) for c in range(ch))
        if nframes > 1
        else 0.0
    )
    info.update({"peak_db": peak_db, "rms_db": rms_db, "dc_offset": dc_offset, "wrap_step": wrap_step})

    if peak_db > WAV_MAX_PEAK_DBFS:
        errors.append(f"[AUDIO_DSP] {rel}: digital clipping peak {peak_db:.2f} dBFS > {WAV_MAX_PEAK_DBFS:.2f} dBFS.")
    if dc_offset > WAV_MAX_DC_OFFSET:
        errors.append(f"[AUDIO_DSP] {rel}: excessive DC offset {dc_offset:.4f} > {WAV_MAX_DC_OFFSET:.2f}.")
    if rms_db < WAV_MIN_RMS_DBFS:
        errors.append(f"[AUDIO_DSP] {rel}: silent/corrupt signal RMS {rms_db:.2f} dBFS < {WAV_MIN_RMS_DBFS:.1f} dBFS.")
    if is_loop and wrap_step > WAV_LOOP_MAX_WRAP_STEP:
        errors.append(
            f"[AUDIO_DSP] {rel}: looping WAV boundary discontinuity {wrap_step:.4f} > {WAV_LOOP_MAX_WRAP_STEP:.2f} (loop click)."
        )
    return info


def _inspect_ogg_file(fp: str, rel: str, errors: list) -> dict:
    """Validate OggS container framing, Vorbis ID header, and granule_position duration."""
    info = {"channels": 0, "sample_rate": 0, "duration_s": 0.0, "pages": 0}
    try:
        data = open(fp, "rb").read()
    except OSError as exc:
        errors.append(f"[AUDIO_DSP] Failed reading OGG {rel}: {exc}")
        return info

    nbytes = len(data)
    if nbytes < 58 or data[:4] != b"OggS":
        errors.append(f"[AUDIO_DSP] {rel}: invalid OggS magic/header ({nbytes} bytes).")
        return info

    pos, pages, last_granule, vorbis_hdr = 0, 0, -1, None
    while pos < nbytes:
        if pos + 27 > nbytes or data[pos : pos + 4] != b"OggS":
            errors.append(f"[AUDIO_DSP] {rel}: malformed OggS page framing at offset {pos}.")
            return info
        if data[pos + 4] != 0:
            errors.append(f"[AUDIO_DSP] {rel}: unsupported Ogg structure version {data[pos + 4]} at offset {pos}.")
            return info
        granule = struct.unpack("<q", data[pos + 6 : pos + 14])[0]
        nseg = data[pos + 26]
        seg_end = pos + 27 + nseg
        if seg_end > nbytes:
            errors.append(f"[AUDIO_DSP] {rel}: truncated OggS segment table at offset {pos}.")
            return info
        next_pos = seg_end + sum(data[pos + 27 : seg_end])
        if next_pos > nbytes:
            errors.append(f"[AUDIO_DSP] {rel}: truncated OggS page payload at offset {pos}.")
            return info
        if vorbis_hdr is None and pages < 3:
            body = data[seg_end:next_pos]
            vi = body.find(b"\x01vorbis")
            if vi >= 0 and vi + 16 <= len(body):
                vorbis_hdr = struct.unpack("<IBI", body[vi + 7 : vi + 16])
        if granule >= 0:
            last_granule = granule
        pos, pages = next_pos, pages + 1

    info["pages"] = pages
    if vorbis_hdr is None:
        errors.append(f"[AUDIO_DSP] {rel}: missing Vorbis identification header (\\x01vorbis).")
        return info
    ver, ch, sr = vorbis_hdr
    info["channels"], info["sample_rate"] = ch, sr
    if ver != 0:
        errors.append(f"[AUDIO_DSP] {rel}: unsupported Vorbis version {ver} (expected 0).")
    if ch < OGG_MIN_CHANNELS or ch > OGG_MAX_CHANNELS:
        errors.append(f"[AUDIO_DSP] {rel}: Vorbis channels {ch} outside [{OGG_MIN_CHANNELS}, {OGG_MAX_CHANNELS}].")
    if sr < AUDIO_SAMPLE_RATE_MIN or sr > AUDIO_SAMPLE_RATE_MAX:
        errors.append(f"[AUDIO_DSP] {rel}: Vorbis sample rate {sr} Hz outside [{AUDIO_SAMPLE_RATE_MIN}, {AUDIO_SAMPLE_RATE_MAX}] Hz.")
        return info
    dur = (last_granule / float(sr)) if (sr > 0 and last_granule >= 0) else 0.0
    info["duration_s"] = dur
    if last_granule <= 0 or dur < OGG_MIN_DURATION_SEC:
        errors.append(f"[AUDIO_DSP] {rel}: invalid Ogg Vorbis duration {dur:.4f}s (granule={last_granule}, min {OGG_MIN_DURATION_SEC:.2f}s).")
    return info


def check_audio_dsp(
    repo_root: str = REPO_ROOT,
    errors: list = None,
    warnings: list = None,
    extra_looping_wavs: set = None,
) -> dict:
    """Validate audio references, WAV PCM DSP metrics, and Ogg Vorbis framing under assets/audio/."""
    t0 = time.perf_counter()
    errors = [] if errors is None else errors
    warnings = [] if warnings is None else warnings
    err_before = len(errors)

    referenced, looping_wavs, parse_errors = parse_audio_references(repo_root)
    errors.extend(parse_errors)
    if extra_looping_wavs:
        looping_wavs.update(extra_looping_wavs)

    audio_dir = os.path.join(repo_root, "assets", "audio")
    for fname in sorted(referenced.keys()):
        if not os.path.isfile(os.path.join(audio_dir, fname)):
            srcs = ", ".join(sorted(referenced[fname]))
            errors.append(f"[AUDIO_DSP] Missing referenced audio asset assets/audio/{fname} (from {srcs}).")
        else:
            _check_audio_import_file(audio_dir, fname, errors)

    wav_count = ogg_count = loop_wav_count = 0
    max_wav_peak_db, min_wav_rms_db, max_dc_offset = -120.0, 0.0, 0.0
    if os.path.isdir(audio_dir):
        for fn in sorted(os.listdir(audio_dir)):
            fp = os.path.join(audio_dir, fn)
            if not os.path.isfile(fp):
                continue
            low, rel = fn.lower(), f"assets/audio/{fn}"
            if low.endswith(".wav"):
                wav_count += 1
                is_loop = fn in looping_wavs
                loop_wav_count += int(is_loop)
                winfo = _inspect_wav_file(fp, rel, is_loop, errors)
                if winfo["duration_s"] >= WAV_MIN_DURATION_SEC:
                    max_wav_peak_db = max(max_wav_peak_db, winfo["peak_db"])
                    min_wav_rms_db = min(min_wav_rms_db, winfo["rms_db"])
                    max_dc_offset = max(max_dc_offset, winfo["dc_offset"])
            elif low.endswith(".ogg"):
                ogg_count += 1
                _inspect_ogg_file(fp, rel, errors)

    return {
        "referenced_count": len(referenced),
        "wav_count": wav_count,
        "ogg_count": ogg_count,
        "loop_wav_count": loop_wav_count,
        "max_wav_peak_db": max_wav_peak_db if wav_count else -120.0,
        "min_wav_rms_db": min_wav_rms_db if wav_count else -120.0,
        "max_dc_offset": max_dc_offset,
        "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
        "audio_errors": len(errors) - err_before,
    }
