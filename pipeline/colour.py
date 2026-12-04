"""Colour maths: sRGB <-> CIELAB, CIEDE2000 colour difference, WCAG contrast,
and palette solving for the clear / close / very-close colour levels."""
import math


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#" + "".join(f"{int(round(min(255, max(0, c)))):02x}" for c in rgb)


def _srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lin_to_srgb(c):
    c = max(0.0, min(1.0, c))
    v = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
    return 255.0 * v


def rgb_to_lab(rgb):
    """sRGB (0-255) -> CIELAB (D65)."""
    r, g, b = (_srgb_to_lin(c) for c in rgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def lab_to_rgb(lab):
    """CIELAB -> sRGB (0-255, clipped to gamut)."""
    L, a, b = lab
    fy = (L + 16) / 116
    fx = fy + a / 500
    fz = fy - b / 200

    def finv(t):
        return t ** 3 if t ** 3 > 0.008856 else (t - 16 / 116) / 7.787

    x = 0.95047 * finv(fx)
    y = finv(fy)
    z = 1.08883 * finv(fz)
    r = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    bl = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z
    return tuple(_lin_to_srgb(c) for c in (r, g, bl))


def ciede2000(lab1, lab2, kL=1.0, kC=1.0, kH=1.0):
    """CIEDE2000 colour difference (Sharma, Wu, Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cbar = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)

    def hp(a, b):
        if a == 0 and b == 0:
            return 0.0
        return math.degrees(math.atan2(b, a)) % 360

    h1p, h2p = hp(a1p, b1), hp(a2p, b2)
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    else:
        dhp = h2p - h1p
        if dhp > 180:
            dhp -= 360
        elif dhp < -180:
            dhp += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    Lbarp = (L1 + L2) / 2
    Cbarp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) > 180:
        hbarp = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    else:
        hbarp = (h1p + h2p) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbarp - 30))
         + 0.24 * math.cos(math.radians(2 * hbarp))
         + 0.32 * math.cos(math.radians(3 * hbarp + 6))
         - 0.20 * math.cos(math.radians(4 * hbarp - 63)))
    dTheta = 30 * math.exp(-(((hbarp - 275) / 25) ** 2))
    RC = 2 * math.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25 ** 7))
    SL = 1 + 0.015 * (Lbarp - 50) ** 2 / math.sqrt(20 + (Lbarp - 50) ** 2)
    SC = 1 + 0.045 * Cbarp
    SH = 1 + 0.015 * Cbarp * T
    RT = -math.sin(math.radians(2 * dTheta)) * RC
    tL = dLp / (kL * SL)
    tC = dCp / (kC * SC)
    tH = dHp / (kH * SH)
    return math.sqrt(tL ** 2 + tC ** 2 + tH ** 2 + RT * tC * tH)


def delta_e_hex(hex1, hex2):
    return ciede2000(rgb_to_lab(hex_to_rgb(hex1)), rgb_to_lab(hex_to_rgb(hex2)))


def relative_luminance(rgb):
    r, g, b = (_srgb_to_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_vs_white(hex_colour):
    """WCAG contrast ratio of a colour against pure white."""
    L = relative_luminance(hex_to_rgb(hex_colour))
    return 1.05 / (L + 0.05)


def solve_partner(anchor_hex, start_hex, target_de, tolerance=0.75):
    """Move the second series colour from start_hex toward anchor_hex in CIELAB
    until CIEDE2000 to the anchor equals target_de. Returns (hex, measured_dE)."""
    A = rgb_to_lab(hex_to_rgb(anchor_hex))
    S = rgb_to_lab(hex_to_rgb(start_hex))

    def point(t):
        return tuple(S[i] + t * (A[i] - S[i]) for i in range(3))

    lo, hi = 0.0, 1.0  # distance falls as t grows
    for _ in range(80):
        mid = (lo + hi) / 2
        if ciede2000(A, point(mid)) > target_de:
            lo = mid
        else:
            hi = mid
    colour = rgb_to_hex(lab_to_rgb(point((lo + hi) / 2)))
    measured = delta_e_hex(anchor_hex, colour)
    if abs(measured - target_de) > tolerance:
        raise ValueError(f"could not reach dE {target_de}: got {measured:.2f} for {colour}")
    return colour, measured


if __name__ == "__main__":
    # Published CIEDE2000 test pair (Sharma et al. 2005, pair 1): expected 2.0425
    print(round(ciede2000((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)), 4))
