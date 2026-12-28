extends RefCounted

# Shared Procedural 16x16x16 Filmic TOE3/ETS2 Color Grading 3D LUT Builder (v0.2.10, ADR-0008 Rev 6.2).
# Natural neutral Vietnamese tropical daylight: soft highlight shoulder (> 0.78), warm sunlit
# highlights, cool sky-tinted shadows with strictly ZERO green lift (G = 0.000 -> neutral 1P cockpit),
# and micro green-yellow midtone excess taming. Per-owner ImageTexture3D (~12 KB RGB8, +0 DC, 0 static leaks).

const LUT_SIZE: int = 16
const HIGHLIGHT_KNEE: float = 0.78
const HIGHLIGHT_ROLLOFF: float = 0.14


static func create_filmic_toe3_lut_3d() -> ImageTexture3D:
	var slices: Array[Image] = []
	slices.resize(LUT_SIZE)
	var inv_max: float = 1.0 / float(LUT_SIZE - 1)
	var slice_bytes: int = LUT_SIZE * LUT_SIZE * 3

	for z: int in range(LUT_SIZE):
		var b_in: float = float(z) * inv_max
		var buf: PackedByteArray = PackedByteArray()
		buf.resize(slice_bytes)
		var off: int = 0
		for y: int in range(LUT_SIZE):
			var g_in: float = float(y) * inv_max
			for x: int in range(LUT_SIZE):
				var r_in: float = float(x) * inv_max
				var c: Color = evaluate_filmic_toe3_color(Color(r_in, g_in, b_in, 1.0))
				buf[off] = clampi(int(round(c.r * 255.0)), 0, 255)
				buf[off + 1] = clampi(int(round(c.g * 255.0)), 0, 255)
				buf[off + 2] = clampi(int(round(c.b * 255.0)), 0, 255)
				off += 3
		slices[z] = Image.create_from_data(LUT_SIZE, LUT_SIZE, false, Image.FORMAT_RGB8, buf)

	var tex := ImageTexture3D.new()
	var err: Error = tex.create(Image.FORMAT_RGB8, LUT_SIZE, LUT_SIZE, LUT_SIZE, false, slices)
	slices.clear()
	if err != OK:
		return null
	return tex


static func evaluate_filmic_toe3_color(rgb: Color) -> Color:
	var r: float = clampf(rgb.r, 0.0, 1.0)
	var g: float = clampf(rgb.g, 0.0, 1.0)
	var b: float = clampf(rgb.b, 0.0, 1.0)

	# 1. Gentle C1-continuous filmic highlight shoulder (> 0.78) to avoid harsh white panel/marking clip
	r = _soft_highlight_shoulder(r)
	g = _soft_highlight_shoulder(g)
	b = _soft_highlight_shoulder(b)

	var luma: float = 0.2126 * r + 0.7152 * g + 0.0722 * b

	# 2. Micro midtone green-yellow excess taming (luma 0.30..0.62; zero shift on neutral grey & blue sky)
	var w_mid: float = smoothstep(0.22, 0.34, luma) * (1.0 - smoothstep(0.58, 0.72, luma))
	var g_excess: float = maxf(g - b, 0.0)
	var y_excess: float = maxf(minf(r, g) - b, 0.0)
	g -= w_mid * 0.055 * g_excess
	r -= w_mid * 0.020 * y_excess

	# 3. Cool soft sky-tinted shadows (luma < 0.28; G = 0.000 preserves neutral 1P cockpit charcoal)
	var w_sh: float = smoothstep(0.0, 0.06, luma) * (1.0 - smoothstep(0.18, 0.32, luma))
	r += w_sh * -0.008
	b += w_sh * 0.016

	# 4. Warm sunlit tropical highlights (luma > 0.65)
	var w_hi: float = smoothstep(0.60, 0.92, luma)
	r += w_hi * 0.018
	g += w_hi * 0.006
	b += w_hi * -0.014

	return Color(clampf(r, 0.0, 1.0), clampf(g, 0.0, 1.0), clampf(b, 0.0, 1.0), 1.0)


static func _soft_highlight_shoulder(v: float) -> float:
	if v <= HIGHLIGHT_KNEE:
		return v
	var span: float = 1.0 - HIGHLIGHT_KNEE
	var u: float = (v - HIGHLIGHT_KNEE) / span
	return HIGHLIGHT_KNEE + span * (u - HIGHLIGHT_ROLLOFF * u * u)
