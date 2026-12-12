"""Generate AGRI INTELLIGENCE brand + illustration SVGs.

All artwork is original, hand-authored vector art (no third-party or copyrighted
characters). The farmer is defined ONCE in `farmer_group()` and reused by every
file that shows him, so the character stays identical across the app.

Run from the repo root:
    python3 design/generate_assets.py
Outputs to frontend/public/brand/ and frontend/public/illustrations/.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "frontend" / "public" / "brand"
ILLU = ROOT / "frontend" / "public" / "illustrations"

# ---------------------------------------------------------------- palette
FOREST = "#0f3d24"
EMERALD = "#1f8a4c"
LEAF = "#43a83f"
LEAF_LIGHT = "#6cc04a"
LOGO_DARK = "#1c6b2e"
SUN = "#f6c445"
INK = "#2a1d14"  # anime line-art colour


def svg(view_box: str, body: str, title: str, extra_attrs: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" role="img" '
        f'aria-label="{title}" {extra_attrs}>\n<title>{title}</title>\n{body}\n</svg>\n'
    )


# ================================================================== LOGO
# Original mark: a leaf whose midrib is an upward growth arrow, with veins that
# end in connected data nodes (agriculture + data network + growth).
MARK_FOREST = "#064e3b"
MARK_EMERALD = "#10b981"
MARK_MID = "#059669"
TAGLINE = "SMART AGRICULTURE. SMARTER DECISIONS."


def logo_mark_body(prefix: str = "lm", node_fill: str = "#ffffff") -> str:
    """100x100 mark. Unique ids per `prefix` so several copies can share a page."""
    return f"""
<defs>
  <linearGradient id="{prefix}-leaf" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0" stop-color="{MARK_FOREST}"/>
    <stop offset=".55" stop-color="{MARK_MID}"/>
    <stop offset="1" stop-color="{MARK_EMERALD}"/>
  </linearGradient>
</defs>
<!-- leaf -->
<path d="M14 88 C6 52 26 14 88 10 C92 62 62 94 14 88 Z" fill="url(#{prefix}-leaf)"/>
<!-- network veins -->
<g stroke="{node_fill}" stroke-width="2.6" stroke-linecap="round" opacity=".9" fill="none">
  <path d="M36 66 L27 47"/><path d="M48 54 L45 33"/><path d="M47 55 L66 63"/>
  <path d="M27 47 L45 33"/><path d="M45 33 L60 24" opacity=".7"/>
</g>
<!-- growth arrow (midrib) -->
<path d="M22 80 L70 32" stroke="{node_fill}" stroke-width="5.5" stroke-linecap="round"/>
<path d="M79 23 L58 28 L74 44 Z" fill="{node_fill}" stroke="{node_fill}" stroke-width="2" stroke-linejoin="round"/>
<!-- data nodes -->
<g fill="{MARK_FOREST}" stroke="{node_fill}" stroke-width="2.6">
  <circle cx="27" cy="47" r="4.6"/><circle cx="45" cy="33" r="4.6"/>
  <circle cx="66" cy="63" r="4.6"/><circle cx="60" cy="24" r="3.4"/>
</g>
"""


def write_logo() -> None:
    BRAND.mkdir(parents=True, exist_ok=True)
    (BRAND / "logo-mark.svg").write_text(svg("0 0 100 100", logo_mark_body(), "AGRI INTELLIGENCE"))

    # Favicon / app icon: mark on a deep forest tile so it reads at 16 px on any tab colour.
    tile = f"""<defs><linearGradient id="fv-bg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#0b3b2c"/><stop offset="1" stop-color="#022c22"/></linearGradient></defs>
<rect width="128" height="128" rx="30" fill="url(#fv-bg)"/>
<g transform="translate(6 6) scale(1.16)">{logo_mark_body("fv")}</g>"""
    (BRAND / "favicon.svg").write_text(svg("0 0 128 128", tile, "AGRI INTELLIGENCE"))

    font = "font-family=\"'Inter Variable', Inter, 'Segoe UI', Arial, sans-serif\""
    for name, agri, intel, tag in (
        ("logo-full.svg", MARK_FOREST, MARK_MID, "#3f5f52"),  # light backgrounds
        ("logo-full-on-dark.svg", "#ecfdf5", "#34d399", "#a7f3d0"),  # dark backgrounds
    ):
        body = f"""<g>{logo_mark_body(name[:6])}</g>
<text x="114" y="52" {font} font-size="44" font-weight="800" letter-spacing="1" fill="{agri}">AGRI</text>
<text x="116" y="80" {font} font-size="20" font-weight="700" letter-spacing="4.6" fill="{intel}">INTELLIGENCE</text>
<text x="116" y="98" {font} font-size="9.6" font-weight="700" letter-spacing="1.6" fill="{tag}">{TAGLINE}</text>"""
        (BRAND / name).write_text(svg("0 0 400 104", body, "AGRI INTELLIGENCE"))


# ============================================================ LANDSCAPE
def cloud(cx: float, cy: float, s: float) -> str:
    blobs = [(-60, 10, 34), (-28, -12, 42), (14, -22, 50), (56, -4, 40), (84, 14, 28), (0, 16, 40)]
    shade = "".join(
        f'<circle cx="{cx + dx * s:.1f}" cy="{cy + dy * s + 8 * s:.1f}" r="{r * s:.1f}" fill="#cfe4ee"/>'
        for dx, dy, r in blobs
    )
    top = "".join(
        f'<circle cx="{cx + dx * s:.1f}" cy="{cy + dy * s:.1f}" r="{r * s:.1f}" fill="#ffffff"/>'
        for dx, dy, r in blobs
    )
    return f'<g opacity=".95">{shade}{top}</g>'


def palm(x: float, y: float, h: float, lean: float = 1) -> str:
    tx, ty = x + 18 * lean, y - h
    trunk = (
        f'<path d="M{x} {y} Q{x + 4 * lean} {y - h * 0.55} {tx} {ty}" stroke="#7a5a3a" '
        f'stroke-width="{h * 0.06:.1f}" fill="none" stroke-linecap="round"/>'
    )
    fronds = ""
    for ang, ln in ((-160, 1), (-125, 0.9), (-60, 0.95), (-20, 1), (-95, 0.7), (20, 0.8), (165, 0.85)):
        import math

        a = math.radians(ang)
        ex, ey = tx + math.cos(a) * h * 0.42 * ln, ty + math.sin(a) * h * 0.42 * ln + h * 0.12
        mx, my = (tx + ex) / 2, min(ty, ey) - h * 0.08
        fronds += (
            f'<path d="M{tx:.1f} {ty:.1f} Q{mx:.1f} {my:.1f} {ex:.1f} {ey:.1f}" stroke="#2f7d3a" '
            f'stroke-width="{h * 0.05:.1f}" fill="none" stroke-linecap="round"/>'
        )
    return f"<g>{trunk}{fronds}<circle cx='{tx}' cy='{ty + 3}' r='{h * 0.04:.1f}' fill='#5b4a2a'/></g>"


def hut(x: float, y: float, s: float) -> str:
    w, h = 60 * s, 34 * s
    return f"""<g>
<rect x="{x}" y="{y - h}" width="{w}" height="{h}" fill="#f1dfb8"/>
<rect x="{x}" y="{y - h}" width="{w}" height="{h}" fill="url(#hutShade)"/>
<path d="M{x - 8 * s} {y - h + 2} L{x + w * 0.5} {y - h - 26 * s} L{x + w + 8 * s} {y - h + 2} Z" fill="#b4532f"/>
<path d="M{x - 8 * s} {y - h + 2} L{x + w * 0.5} {y - h - 26 * s} L{x + w * 0.5} {y - h + 2} Z" fill="#c9673d"/>
<rect x="{x + w * 0.4}" y="{y - h * 0.62}" width="{w * 0.2}" height="{h * 0.62}" fill="#6b4226"/>
</g>"""


def landscape_body(prefix: str = "ls") -> str:
    # field rows converge to a vanishing point for depth
    rows = ""
    vx, vy = 760, 540
    for i in range(-14, 26):
        bx = 800 + i * 70
        rows += f'<path d="M{vx} {vy} L{bx} 900 L{bx + 34} 900 Z" fill="#4e9f36" opacity=".55"/>'
    rays = "".join(
        f'<path d="M1180 300 L{x1} 900 L{x2} 900 Z" fill="#fff7d6" opacity=".09"/>'
        for x1, x2 in ((380, 520), (700, 800), (1000, 1060), (1300, 1420))
    )
    birds = "".join(
        f'<path d="M{x} {y} q8 -7 16 0 q8 -7 16 0" stroke="#3d4a55" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        for x, y in ((420, 170), (465, 150), (500, 185), (1350, 120))
    )
    return f"""
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#5fb8e3"/><stop offset=".45" stop-color="#a9dcef"/>
    <stop offset=".7" stop-color="#f7e9bd"/><stop offset="1" stop-color="#f9d995"/>
  </linearGradient>
  <radialGradient id="sunGlow" cx="1180" cy="300" r="520" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#fff8d8" stop-opacity=".95"/><stop offset=".25" stop-color="#ffe9a3" stop-opacity=".55"/>
    <stop offset="1" stop-color="#ffe9a3" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="farHill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#7fb7b0"/><stop offset="1" stop-color="#a8cfb9"/>
  </linearGradient>
  <linearGradient id="midHill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#5fae5d"/><stop offset="1" stop-color="#3f8d47"/>
  </linearGradient>
  <linearGradient id="field" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#8ccf55"/><stop offset="1" stop-color="#5daa3a"/>
  </linearGradient>
  <linearGradient id="paddy" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#d9dc6a"/><stop offset="1" stop-color="#b6c44c"/>
  </linearGradient>
  <linearGradient id="path" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#e8cf9e"/><stop offset="1" stop-color="#d3ad74"/>
  </linearGradient>
  <linearGradient id="hutShade" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#7a4a20" stop-opacity=".25"/>
  </linearGradient>
  <clipPath id="fieldClip"><path d="M0 620 C300 590 600 560 900 575 C1150 588 1400 610 1600 600 L1600 900 L0 900 Z"/></clipPath>
</defs>
<rect width="1600" height="900" fill="url(#sky)"/>
<rect width="1600" height="900" fill="url(#sunGlow)"/>
<circle cx="1180" cy="300" r="62" fill="#fff3c4"/>
<circle cx="1180" cy="300" r="50" fill="#ffe27a"/>
{cloud(300, 210, 1.15)}{cloud(820, 130, 0.8)}{cloud(1460, 230, 0.95)}
{birds}
<!-- far mountains (Western Ghats) -->
<path d="M0 520 L120 440 L210 480 L330 400 L470 470 L560 430 L700 490 L820 420 L960 480 L1080 430 L1230 470 L1340 410 L1480 460 L1600 430 L1600 600 L0 600 Z" fill="url(#farHill)"/>
<path d="M0 520 L120 440 L150 470 L60 520 Z M330 400 L380 440 L300 470 Z M820 420 L880 460 L790 470 Z M1340 410 L1400 450 L1320 460 Z" fill="#ffffff" opacity=".18"/>
<!-- mid hills -->
<path d="M0 590 C160 520 320 530 460 560 C620 590 760 520 940 530 C1120 540 1260 590 1420 560 C1500 545 1560 548 1600 556 L1600 660 L0 660 Z" fill="url(#midHill)"/>
<!-- village -->
{hut(560, 566, 0.8)}{hut(628, 572, 0.65)}{hut(1010, 548, 0.7)}
<ellipse cx="700" cy="572" rx="18" ry="12" fill="#d8b25a"/><path d="M686 568 Q700 548 714 568 Z" fill="#c9a24a"/>
{palm(480, 580, 150, -1)}{palm(1120, 560, 170)}{palm(1170, 566, 130, -1)}{palm(260, 600, 120)}
<!-- banyan tree -->
<g>
  <rect x="1352" y="520" width="24" height="90" rx="6" fill="#6b4a2c"/>
  <circle cx="1330" cy="500" r="58" fill="#2f7d3a"/><circle cx="1400" cy="492" r="64" fill="#2f7d3a"/>
  <circle cx="1366" cy="450" r="62" fill="#3a8d45"/><circle cx="1318" cy="470" r="40" fill="#4aa252"/>
  <circle cx="1410" cy="455" r="36" fill="#4aa252"/>
</g>
<!-- fields -->
<path d="M0 620 C300 590 600 560 900 575 C1150 588 1400 610 1600 600 L1600 900 L0 900 Z" fill="url(#field)"/>
<g clip-path="url(#fieldClip)">{rows}</g>
<path d="M1050 598 C1250 600 1450 615 1600 605 L1600 760 C1400 720 1200 650 1050 598 Z" fill="url(#paddy)"/>
<path d="M0 640 C140 625 260 615 380 612 C300 660 180 700 0 740 Z" fill="url(#paddy)" opacity=".9"/>
<!-- dirt path -->
<path d="M640 900 C700 800 760 700 740 640 C730 610 700 592 690 580 L706 580 C726 600 760 625 770 650 C800 720 790 810 760 900 Z" fill="url(#path)"/>
{rays}
"""


def write_landscape() -> None:
    ILLU.mkdir(parents=True, exist_ok=True)
    (ILLU / "landscape.svg").write_text(
        svg("0 0 1600 900", landscape_body(), "Karnataka farm landscape", 'preserveAspectRatio="xMidYMid slice"')
    )


# =============================================================== FARMER
SKIN, SKIN_SH = "#c88c5f", "#a86c44"
HAIR, HAIR_HI = "#1d1a1a", "#44403e"
SHIRT, SHIRT_SH, SHIRT_HI = "#2e9d58", "#21784a", "#4dbb72"


def farmer_group() -> str:
    """The single source of truth for the farmer character (viewBox 0 0 400 560)."""
    o = f'stroke="{INK}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"'
    return f"""
<defs>
  <pattern id="gamcha" width="16" height="16" patternUnits="userSpaceOnUse" patternTransform="rotate(-20)">
    <rect width="16" height="16" fill="#f4f0e6"/>
    <rect width="16" height="4" y="2" fill="#d9534f"/><rect width="4" height="16" x="9" fill="#e8a33a" opacity=".85"/>
  </pattern>
  <radialGradient id="iris" cx=".5" cy=".65" r=".6">
    <stop offset="0" stop-color="#8a5a32"/><stop offset="1" stop-color="#2b1a10"/>
  </radialGradient>
  <linearGradient id="screen" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#d9f7e2"/><stop offset="1" stop-color="#a9e8bf"/>
  </linearGradient>
</defs>
<!-- torso / shirt -->
<path d="M200 222 C168 224 128 232 110 254 C98 270 94 302 96 344 L102 560 L298 560 L304 344 C306 302 302 270 290 254 C272 232 232 224 200 222 Z" fill="{SHIRT}" {o}/>
<path d="M200 262 L200 560" stroke="{SHIRT_SH}" stroke-width="3"/>
<path d="M240 240 C270 246 286 256 292 280 C296 320 300 420 298 560 L262 560 C270 430 268 320 240 240 Z" fill="{SHIRT_SH}" opacity=".55"/>
<path d="M130 262 C120 300 118 360 122 420" stroke="{SHIRT_HI}" stroke-width="6" fill="none" opacity=".6" stroke-linecap="round"/>
<circle cx="200" cy="292" r="3.4" fill="#e9f5ec"/><circle cx="200" cy="330" r="3.4" fill="#e9f5ec"/><circle cx="200" cy="368" r="3.4" fill="#e9f5ec"/>
<!-- pocket -->
<path d="M216 286 L252 286 L250 318 L218 318 Z" fill="{SHIRT_SH}" {o}/>
<!-- neck + collar -->
<path d="M180 186 L220 186 L224 232 L200 262 L176 232 Z" fill="{SKIN}" {o}/>
<path d="M180 200 C192 212 210 212 220 200 L222 214 C208 224 192 224 178 214 Z" fill="{SKIN_SH}" opacity=".7"/>
<path d="M176 226 L200 262 L186 268 L160 238 Z" fill="{SHIRT_HI}" {o}/>
<path d="M224 226 L200 262 L214 268 L240 238 Z" fill="{SHIRT_HI}" {o}/>
<!-- gamcha (towel) over right shoulder -->
<path d="M176 228 C150 232 126 244 114 262 L132 280 C144 260 162 248 186 242 Z" fill="url(#gamcha)" {o}/>
<path d="M118 266 L112 400 L140 404 L138 276 Z" fill="url(#gamcha)" {o}/>
<path d="M112 400 L114 412 M120 401 L121 414 M128 402 L128 415 M136 403 L136 416" stroke="#d9534f" stroke-width="2"/>
<!-- left arm (relaxed) -->
<path d="M110 256 C92 276 84 320 84 360 L118 366 C118 330 122 300 128 284 Z" fill="{SHIRT}" {o}/>
<path d="M84 352 L120 358 L118 374 L82 368 Z" fill="{SHIRT_HI}" {o}/>
<path d="M86 370 C84 410 88 450 94 486 L118 484 C116 450 118 410 116 374 Z" fill="{SKIN}" {o}/>
<path d="M92 482 C88 496 94 512 106 514 C118 514 124 500 120 482 Z" fill="{SKIN}" {o}/>
<!-- right arm holding phone -->
<path d="M290 256 C310 280 318 320 318 356 L286 366 C284 330 280 300 272 284 Z" fill="{SHIRT}" {o}/>
<path d="M284 350 L320 344 L322 362 L286 368 Z" fill="{SHIRT_HI}" {o}/>
<path d="M288 366 C300 368 316 366 320 360 C318 380 296 392 268 384 L248 372 C258 362 272 362 288 366 Z" fill="{SKIN}" {o}/>
<!-- phone -->
<g transform="rotate(-14 252 330)">
  <rect x="226" y="290" width="52" height="88" rx="9" fill="#1f2a30" {o}/>
  <rect x="231" y="298" width="42" height="72" rx="5" fill="url(#screen)"/>
  <path d="M236 356 L246 346 L254 350 L266 332" stroke="#1f8a4c" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="266" cy="332" r="3" fill="#1f8a4c"/>
  <rect x="236" y="306" width="22" height="4" rx="2" fill="#1f8a4c" opacity=".5"/>
  <rect x="236" y="314" width="30" height="3" rx="1.5" fill="#1f8a4c" opacity=".3"/>
</g>
<!-- hand over phone -->
<path d="M244 372 C236 368 232 356 236 348 C240 344 246 348 248 356 C252 352 260 354 262 362 C264 372 256 380 248 378 Z" fill="{SKIN}" {o}/>
<!-- ears -->
<ellipse cx="148" cy="136" rx="11" ry="17" fill="{SKIN}" {o}/>
<ellipse cx="252" cy="136" rx="11" ry="17" fill="{SKIN}" {o}/>
<!-- face -->
<path d="M150 118 C150 80 174 62 200 62 C228 62 250 80 250 118 C250 150 241 175 226 191 C216 201 208 206 200 206 C192 206 184 201 174 191 C159 175 150 150 150 118 Z" fill="{SKIN}" {o}/>
<path d="M150 118 C152 150 160 176 176 192 C168 168 164 140 166 112 Z" fill="{SKIN_SH}" opacity=".35"/>
<!-- hair -->
<path d="M144 126 C132 72 158 30 204 30 C252 30 274 70 256 128 L248 106 C246 98 242 92 236 88 L232 106 L222 86 L208 104 L198 84 L186 104 L174 88 L164 108 L156 98 L152 120 Z" fill="{HAIR}" {o}/>
<path d="M150 74 C160 46 186 36 210 40 C190 44 176 56 168 72 Z" fill="{HAIR_HI}" opacity=".9"/>
<path d="M198 34 C222 26 248 36 258 58 C246 46 228 40 206 42 Z" fill="{HAIR_HI}" opacity=".7"/>
<!-- brows -->
<path d="M164 112 Q177 103 190 109" stroke="{HAIR}" stroke-width="5.5" fill="none" stroke-linecap="round"/>
<path d="M210 109 Q223 103 236 112" stroke="{HAIR}" stroke-width="5.5" fill="none" stroke-linecap="round"/>
<!-- eyes -->
<g>
  <path d="M163 131 Q177 118 192 129 Q188 145 177 145 Q167 144 163 131 Z" fill="#fff"/>
  <circle cx="178" cy="133" r="9" fill="url(#iris)"/><circle cx="178" cy="134" r="4" fill="#120a05"/>
  <circle cx="182" cy="129" r="2.8" fill="#fff"/><circle cx="174.5" cy="138" r="1.3" fill="#fff"/>
  <path d="M161 131 Q177 116 194 128" stroke="{INK}" stroke-width="3.8" fill="none" stroke-linecap="round"/>
  <path d="M208 129 Q223 118 237 131 Q233 144 223 145 Q212 145 208 129 Z" fill="#fff"/>
  <circle cx="222" cy="133" r="9" fill="url(#iris)"/><circle cx="222" cy="134" r="4" fill="#120a05"/>
  <circle cx="226" cy="129" r="2.8" fill="#fff"/><circle cx="218.5" cy="138" r="1.3" fill="#fff"/>
  <path d="M206 128 Q223 116 239 131" stroke="{INK}" stroke-width="3.8" fill="none" stroke-linecap="round"/>
</g>
<!-- nose, cheeks, smile -->
<path d="M200 142 Q196 154 202 157" stroke="{SKIN_SH}" stroke-width="2.4" fill="none" stroke-linecap="round"/>
<ellipse cx="166" cy="158" rx="9" ry="5" fill="#e0866a" opacity=".35"/>
<ellipse cx="234" cy="158" rx="9" ry="5" fill="#e0866a" opacity=".35"/>
<path d="M184 168 Q200 186 216 168 Q200 175 184 168 Z" fill="#8a3b32" {o}/>
<path d="M188 170 Q200 175 212 170 L211 173 Q200 177 189 173 Z" fill="#fff"/>
"""


def foreground_crops_body() -> str:
    """Bushy tomato plants + grass for the bottom of the hero (covers the farmer's legs)."""
    import math
    import random

    rnd = random.Random(7)  # deterministic: identical output on every run
    greens = ("#2f7d33", "#3d9a3c", "#4fae45", "#5cbb4c")
    parts = ['<path d="M0 110 C200 86 400 96 600 88 C800 80 1000 96 1200 86 L1200 200 L0 200 Z" fill="#2f7d33"/>']
    x = -30.0
    while x < 1240:
        cy = 120 + rnd.uniform(-14, 12)
        for _ in range(14):
            ang = rnd.uniform(0, 360)
            dx, dy = rnd.uniform(-34, 34), rnd.uniform(-26, 30)
            parts.append(
                f'<ellipse cx="{x + dx:.0f}" cy="{cy + dy:.0f}" rx="{rnd.uniform(16, 26):.0f}" ry="{rnd.uniform(7, 11):.0f}" '
                f'transform="rotate({ang:.0f} {x + dx:.0f} {cy + dy:.0f})" fill="{rnd.choice(greens)}"/>'
            )
        for _ in range(rnd.choice((1, 2, 3))):
            tx, ty = x + rnd.uniform(-26, 26), cy + rnd.uniform(-10, 22)
            r = rnd.uniform(7, 10)
            parts.append(
                f'<circle cx="{tx:.0f}" cy="{ty:.0f}" r="{r:.1f}" fill="#e2412f"/>'
                f'<circle cx="{tx - r * 0.35:.0f}" cy="{ty - r * 0.35:.0f}" r="{r * 0.28:.1f}" fill="#ff9a86"/>'
                f'<path d="M{tx - 4:.0f} {ty - r + 1:.0f} L{tx:.0f} {ty - r - 3:.0f} L{tx + 4:.0f} {ty - r + 1:.0f}" stroke="#2c6e2c" stroke-width="2" fill="none"/>'
            )
        x += rnd.uniform(46, 62)
    for gx in range(0, 1200, 9):
        h = rnd.uniform(14, 34)
        parts.append(f'<path d="M{gx} 200 Q{gx + 3} {200 - h * 0.6:.0f} {gx + rnd.uniform(-4, 8):.0f} {200 - h:.0f} L{gx + 7} 200 Z" fill="{rnd.choice(greens[:2])}"/>')
    _ = math  # (kept for symmetry with other generators)
    return "".join(parts)


def write_farmer() -> None:
    ILLU.mkdir(parents=True, exist_ok=True)
    fg = farmer_group()
    (ILLU / "farmer.svg").write_text(svg("0 0 400 560", fg, "Friendly farmer holding a smartphone"))
    # Avatar: same character, cropped to head + shoulders on a sunlit circle.
    avatar = f"""<defs><clipPath id="av"><circle cx="200" cy="170" r="150"/></clipPath>
<radialGradient id="avBg" cx=".5" cy=".35" r=".7"><stop offset="0" stop-color="#fff3c4"/><stop offset="1" stop-color="#9ad27a"/></radialGradient></defs>
<circle cx="200" cy="170" r="150" fill="url(#avBg)"/>
<g clip-path="url(#av)">{fg}</g>
<circle cx="200" cy="170" r="148" fill="none" stroke="#ffffff" stroke-width="4"/>"""
    (ILLU / "farmer-avatar.svg").write_text(svg("50 20 300 300", avatar, "Farmer assistant"))
    (ILLU / "crops-foreground.svg").write_text(
        svg("0 0 1200 200", foreground_crops_body(), "Tomato plants", 'preserveAspectRatio="xMidYMax slice"')
    )


if __name__ == "__main__":
    write_logo()
    write_landscape()
    write_farmer()
    for p in sorted([*BRAND.glob("*.svg"), *ILLU.glob("*.svg")]):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size / 1024:.1f} KB")
