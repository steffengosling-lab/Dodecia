from urllib.parse import quote
from pathlib import Path
OUT = str(Path(__file__).resolve().parent.parent / "static" / "css" / "themes")

def svg(body, w, h, preserve="xMidYMax slice"):
    s = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' preserveAspectRatio='{preserve}'>{body}</svg>"
    return 'url("data:image/svg+xml,' + quote(s, safe="/:=' ,.()-") + '")'

def grain(alpha=0.05, rgb="255 255 255"):
    r, g, b = [int(x) / 255 for x in rgb.split()]
    body = (f"<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/>"
            f"<feColorMatrix values='0 0 0 0 {r:.2f}  0 0 0 0 {g:.2f}  0 0 0 0 {b:.2f}  0 0 0 {alpha} 0'/></filter>"
            f"<rect width='100%' height='100%' filter='url(#n)'/>")
    return svg(body, 220, 220, "none").replace("viewBox='0 0 220 220'", "width='220' height='220'")

# ---- silhouettes ---------------------------------------------------------
def pines(fill_a, fill_b):
    far = "".join(f"<polygon points='{x},200 {x+22},70 {x+44},200'/>" for x in range(0, 300, 40))
    near = "".join(f"<polygon points='{x},200 {x+30},30 {x+60},200'/><polygon points='{x+8},120 {x+30},60 {x+52},120' />" for x in range(15, 300, 70))
    return svg(f"<g fill='{fill_a}'>{far}</g><g fill='{fill_b}'>{near}</g>", 300, 200, "xMinYMax meet")

def reeds(fill):
    stalks = "".join(
        f"<path d='M{x} 120 Q{x+3} 60 {x+(i%3)*4-4} {20+(i*7)%30}' stroke='{fill}' stroke-width='2.2' fill='none'/>"
        f"<ellipse cx='{x+(i%3)*4-4}' cy='{18+(i*7)%30}' rx='2.2' ry='7' fill='{fill}'/>"
        for i, x in enumerate(range(6, 200, 13)))
    return svg(stalks + f"<rect y='108' width='200' height='12' fill='{fill}'/>", 200, 120, "xMinYMax meet")

def ridges(far, mid, near):
    return svg(
        f"<path fill='{far}' d='M0 300 L0 150 L110 60 L190 130 L300 40 L420 140 L540 70 L660 150 L780 50 L900 130 L1020 60 L1110 120 L1200 80 L1200 300Z'/>"
        f"<path fill='{mid}' d='M0 300 L0 200 L90 150 L200 210 L330 120 L470 215 L590 160 L720 220 L850 140 L980 210 L1100 160 L1200 200 L1200 300Z'/>"
        f"<path fill='{near}' d='M0 300 L0 250 L140 215 L260 255 L420 205 L560 258 L700 220 L860 262 L1000 218 L1120 250 L1200 235 L1200 300Z'/>",
        1200, 300, "none")

def dunes(far, mid, near):
    return svg(
        f"<path fill='{far}' d='M0 300 L0 170 Q200 90 420 160 T800 150 T1200 130 L1200 300Z'/>"
        f"<path fill='{mid}' d='M0 300 L0 225 Q250 150 500 215 T950 205 T1200 190 L1200 300Z'/>"
        f"<path fill='{near}' d='M0 300 L0 268 Q300 225 600 262 T1200 250 L1200 300Z'/>",
        1200, 300, "none")

def skyline(fill, win):
    houses, wins = [], []
    x = 0
    heights = [90, 140, 70, 170, 110, 60, 150, 100, 130, 80, 160, 95]
    for i, h in enumerate(heights):
        w = 42 + (i * 11) % 30
        houses.append(f"<rect x='{x}' y='{240-h}' width='{w}' height='{h}'/>")
        if i % 3 == 0:
            houses.append(f"<polygon points='{x},{240-h} {x+w/2},{240-h-24} {x+w},{240-h}'/>")
        for wy in range(240 - h + 14, 230, 26):
            if (wy + i * 3) % 3:
                wins.append(f"<rect x='{x+8}' y='{wy}' width='6' height='9'/>")
                if w > 52:
                    wins.append(f"<rect x='{x+w-16}' y='{wy+5}' width='6' height='9'/>")
        x += w + 4
    return svg(f"<g fill='{fill}'>{''.join(houses)}</g><g fill='{win}'>{''.join(wins)}</g>", x, 240, "xMinYMax meet")

def cottages(fill, win):
    out, wins = [], []
    for i, x in enumerate(range(10, 560, 130)):
        h = 44 + (i * 13) % 20
        out.append(f"<rect x='{x}' y='{150-h}' width='84' height='{h}'/><polygon points='{x-8},{150-h} {x+42},{150-h-34} {x+92},{150-h}'/>")
        out.append(f"<rect x='{x+62}' y='{150-h-30}' width='8' height='22'/>")
        wins.append(f"<rect x='{x+14}' y='{150-h+12}' width='13' height='13'/><rect x='{x+54}' y='{150-h+12}' width='13' height='13'/>")
    return svg(f"<path fill='{fill}' d='M0 160 Q150 120 300 150 T600 140 L600 200 L0 200Z'/><g fill='{fill}'>{''.join(out)}</g><g fill='{win}'>{''.join(wins)}</g>", 580, 160, "xMinYMax meet")

def road(edge, ground):
    return svg(
        f"<path fill='{ground}' d='M0 400 L0 140 Q300 110 600 140 T1200 130 L1200 400Z'/>"
        f"<path fill='{edge}' d='M470 130 L730 130 L1010 400 L190 400Z'/>"
        f"<path stroke='{ground}' stroke-width='4' stroke-dasharray='14 18' fill='none' d='M565 135 L520 400 M640 135 L690 400'/>",
        1200, 400, "xMidYMax slice")

def arches(fill):
    out = "".join(
        f"<path d='M{x} 200 L{x} 90 Q{x+45} 20 {x+90} 90 L{x+90} 200 L{x+72} 200 L{x+72} 96 Q{x+45} 52 {x+18} 96 L{x+18} 200Z'/>"
        f"<rect x='{x+90}' y='{130+(x%3)*14}' width='40' height='{70-(x%3)*14}'/>"
        for x in range(0, 600, 170))
    return svg(f"<g fill='{fill}'>{out}</g>", 600, 200, "xMinYMax meet")

def bricks(line, w=128, h=64):
    body = (f"<g fill='none' stroke='{line}' stroke-width='2'>"
            f"<path d='M0 0 H{w} M0 {h/2} H{w} M0 {h} H{w}'/>"
            f"<path d='M{w/2} 0 V{h/2} M0 {h/2} V{h} M{w} {h/2} V{h}'/></g>")
    return svg(body, w, h, "none").replace("viewBox='0 0 128 64'", "width='128' height='64'")

def cracks(stroke):
    return svg(
        f"<g stroke='{stroke}' fill='none' stroke-width='2' stroke-linecap='round'>"
        f"<path d='M600 400 L560 320 L610 270 L570 200 L620 140 L590 60 L610 0'/>"
        f"<path d='M610 270 L690 240 L740 180'/><path d='M570 200 L480 170 L430 110'/>"
        f"<path d='M560 320 L470 350 L420 400'/><path d='M620 140 L700 120 L760 60'/></g>",
        1200, 400, "xMidYMax slice")

def bubbles_lines(c):
    return f"repeating-linear-gradient(90deg, {c} 0 1px, transparent 1px 53px)"

themes = {}

# ---------------------------------------------------------------- forest
themes["forest"] = dict(
    note="Deep woodland: a green canopy, shafts of light and pines at the horizon.",
    pal=dict(ground="#0f1d16", panel="#172a20", edge="#2a4735", text="#e6efe3", muted="#a3baa8", silver="#a8d5a0",
             gold="#d9c26a", blood="#e5798a", ok="#88c999", ink="#070f0b"),
    scrim="50%", peak="#34553c",
    atmosphere=[
        f"{pines('rgba(7,18,12,.6)', 'rgba(3,9,6,.95)')} left bottom / auto 44vh repeat-x",
        "radial-gradient(90% 34% at 50% 100%, rgba(150,205,120,.30), transparent 72%)",
        "conic-gradient(from 160deg at 80% -12%, rgba(214,240,170,.17), transparent 10deg, rgba(214,240,170,.11) 19deg, transparent 32deg, rgba(214,240,170,.08) 44deg, transparent 60deg)",
        "radial-gradient(120% 80% at 50% 0%, #1f3d2a 0%, #0f1d16 72%)",
        f"{grain(.05, '200 255 200')}",
    ])

# ---------------------------------------------------------------- swamp
themes["swamp"] = dict(
    note="Brackish murk: drifting mist bands, a sick green glow and reeds.",
    pal=dict(ground="#171a10", panel="#232714", edge="#3d4220", text="#e8e8d4", muted="#b0af90", silver="#bccd7e",
             gold="#d8b45c", blood="#e47a6e", ok="#9cc477", ink="#0a0c06"),
    scrim="50%", peak="#3b4224",
    atmosphere=[
        f"{reeds('rgba(6,8,4,.95)')} left bottom / auto 32vh repeat-x",
        "radial-gradient(80% 26% at 50% 100%, rgba(170,200,80,.34), transparent 72%)",
        "linear-gradient(to bottom, transparent 28%, rgba(196,206,140,.15) 40%, transparent 52%)",
        "linear-gradient(to bottom, transparent 55%, rgba(196,206,140,.12) 66%, transparent 76%)",
        "radial-gradient(60% 40% at 25% 72%, rgba(150,175,70,.20), transparent 70%)",
        "radial-gradient(130% 90% at 50% 0%, #2d3418 0%, #171a10 70%)",
        f"{grain(.06, '220 230 160')}",
    ])

# ---------------------------------------------------------------- mountain
themes["mountain"] = dict(
    note="Cold high country: a pale sky and three layers of ridgeline.",
    pal=dict(ground="#141a22", panel="#1e2733", edge="#35465c", text="#e8edf3", muted="#b8c5d4", silver="#aac7e9",
             gold="#e0c377", blood="#e67a89", ok="#86c4a0", ink="#0a0e14"),
    scrim="55%", peak="#34465f",
    atmosphere=[
        f"{ridges('rgba(52,70,96,.85)', 'rgba(30,42,60,.95)', 'rgba(14,20,30,.98)')} bottom / 100% 46vh no-repeat",
        "radial-gradient(50% 30% at 18% 14%, rgba(220,235,255,.16), transparent 70%)",
        "linear-gradient(to bottom, #2c3d56 0%, #1a2330 55%, #141a22 100%)",
        f"{grain(.045, '210 225 255')}",
    ])

# ---------------------------------------------------------------- desert (light)
themes["desert"] = dict(
    note="Sun-bleached sand: a hot sun, haze and layered dunes. A light theme.",
    scheme="light",
    pal=dict(ground="#efe0bf", panel="#f8eed6", edge="#cbb585", text="#2b2112", muted="#483817", silver="#6a3308",
             gold="#74540a", blood="#a3261f", ok="#386229", ink="#3a2c14"),
    scrim="64%", peak="#f6d89b",
    atmosphere=[
        f"{dunes('rgba(242,212,150,.8)', 'rgba(236,198,128,.85)', 'rgba(224,184,116,.9)')} bottom / 100% 42vh no-repeat",
        "radial-gradient(38% 30% at 82% 9%, rgba(255,222,140,.85), rgba(255,210,120,0) 70%)",
        "linear-gradient(to bottom, #f6d89b 0%, #efe0bf 60%, #e6cf9f 100%)",
        f"{grain(.07, '120 80 30')}",
    ])

# ---------------------------------------------------------------- jungle
themes["jungle"] = dict(
    note="Wet green heat: dense diagonal foliage and a humid glow.",
    pal=dict(ground="#0b2018", panel="#12311f", edge="#215738", text="#e3f3e6", muted="#b4d9bf", silver="#7fe0a4",
             gold="#e8d26a", blood="#f08282", ok="#6fdc96", ink="#04110b"),
    scrim="50%", peak="#1d5237",
    atmosphere=[
        "radial-gradient(40% 36% at 14% 6%, rgba(170,255,200,.16), transparent 70%)",
        "repeating-linear-gradient(125deg, rgba(80,210,125,.11) 0 26px, transparent 26px 64px)",
        "repeating-linear-gradient(55deg, rgba(20,100,60,.22) 0 18px, transparent 18px 70px)",
        "linear-gradient(to top, rgba(2,12,7,.85), transparent 40%)",
        "radial-gradient(120% 90% at 50% 0%, #15472c 0%, #0b2018 72%)",
        f"{grain(.05, '170 255 200')}",
    ])

# ---------------------------------------------------------------- city
themes["city"] = dict(
    note="Dusk over rooftops: lamplight on a dark violet-slate sky.",
    pal=dict(ground="#1a1b26", panel="#252738", edge="#3f4263", text="#ebe9f2", muted="#bdbbd6", silver="#b3b9ec",
             gold="#f0c070", blood="#ea7a8e", ok="#8cc9a6", ink="#0c0c14"),
    scrim="56%", peak="#35375a",
    atmosphere=[
        f"{skyline('rgba(9,9,16,.95)', 'rgba(255,200,115,.38)')} left bottom / auto 34vh repeat-x",
        "radial-gradient(18% 14% at 22% 70%, rgba(255,190,100,.16), transparent 70%)",
        "radial-gradient(20% 16% at 70% 62%, rgba(255,190,100,.12), transparent 70%)",
        "linear-gradient(to bottom, #34365a 0%, #232538 55%, #1a1b26 100%)",
        f"{grain(.045, '210 200 255')}",
    ])

# ---------------------------------------------------------------- village
themes["village"] = dict(
    note="Hearth-lit evening: small cottages, warm windows and a rust-gold sky.",
    pal=dict(ground="#241a14", panel="#33261c", edge="#58432f", text="#f3e9dc", muted="#d3bea6", silver="#eab882",
             gold="#f0d078", blood="#ec806f", ok="#9ec98a", ink="#120c08"),
    scrim="56%", peak="#4a3322",
    atmosphere=[
        f"{cottages('rgba(14,9,6,.95)', 'rgba(255,190,100,.38)')} left bottom / auto 32vh repeat-x",
        "radial-gradient(60% 30% at 50% 78%, rgba(255,170,90,.14), transparent 75%)",
        "linear-gradient(to bottom, #4d3321 0%, #2e2017 58%, #241a14 100%)",
        f"{grain(.05, '255 210 160')}",
    ])

# ---------------------------------------------------------------- road
themes["road"] = dict(
    note="An open road to the horizon: dust, distance and converging ruts.",
    pal=dict(ground="#1f1c18", panel="#2c2823", edge="#4a433a", text="#ede7de", muted="#b0a698", silver="#d6bc8d",
             gold="#e3c06a", blood="#e68070", ok="#9fc48a", ink="#100e0c"),
    scrim="50%", peak="#3b3731",
    atmosphere=[
        f"{road('rgba(64,56,46,.95)', 'rgba(30,27,22,.97)')} bottom / 100% 58vh no-repeat",
        "radial-gradient(60% 18% at 50% 41%, rgba(235,205,150,.17), transparent 75%)",
        "linear-gradient(to bottom, #3c3a3e 0%, #2a2724 48%, #1f1c18 100%)",
        f"{grain(.055, '230 210 170')}",
    ])

# ---------------------------------------------------------------- ruins
themes["ruins"] = dict(
    note="Broken stonework: arches against a grey-green sky and creeping moss.",
    pal=dict(ground="#1b201c", panel="#262d28", edge="#415045", text="#e6eae4", muted="#a5b0a3", silver="#b8d0b2",
             gold="#d9c27a", blood="#e47c82", ok="#92c49a", ink="#0b0e0c"),
    scrim="50%", peak="#36423a",
    atmosphere=[
        f"{arches('rgba(8,11,9,.93)')} left bottom / auto 40vh repeat-x",
        "radial-gradient(60% 40% at 50% 100%, rgba(150,190,140,.20), transparent 72%)",
        "radial-gradient(40% 30% at 0% 100%, rgba(100,140,72,.22), transparent 70%)",
        "radial-gradient(40% 30% at 100% 100%, rgba(100,140,72,.14), transparent 70%)",
        "linear-gradient(to bottom, transparent 40%, rgba(190,205,190,.07) 62%, transparent 80%)",
        "linear-gradient(to bottom, #333f37 0%, #222925 55%, #1b201c 100%)",
        f"{grain(.06, '210 225 210')}",
    ])

# ---------------------------------------------------------------- dungeon
themes["dungeon"] = dict(
    note="Torchlit stone: masonry, flickering warm glow at the edges and heavy shadow.",
    pal=dict(ground="#14110f", panel="#211c18", edge="#3d332b", text="#efe6dc", muted="#b4a595", silver="#e2a762",
             gold="#f0c870", blood="#ef7664", ok="#9ac48a", ink="#080605"),
    scrim="50%", peak="#2e2620",
    atmosphere=[
        "radial-gradient(130% 110% at 50% 45%, transparent 35%, rgba(0,0,0,.7) 100%)",
        "radial-gradient(22% 28% at 8% 30%, rgba(255,150,60,.22), transparent 70%)",
        "radial-gradient(22% 28% at 92% 30%, rgba(255,150,60,.20), transparent 70%)",
        f"{bricks('rgba(0,0,0,.45)')} 0 0 / 128px 64px repeat",
        "linear-gradient(#241e19, #14110f)",
        f"{grain(.07, '255 220 180')}",
    ])

# ---------------------------------------------------------------- sewer
themes["sewer"] = dict(
    note="Damp tunnels: slimed brick, drip streaks and a sour green glow from below.",
    pal=dict(ground="#0f1d1b", panel="#172b28", edge="#2a4d46", text="#e0efe9", muted="#97bdb2", silver="#8fd9bd",
             gold="#cfd36a", blood="#ea8077", ok="#7ed6a8", ink="#060f0d"),
    scrim="50%", peak="#243f3a",
    atmosphere=[
        "linear-gradient(to top, rgba(120,230,150,.22), transparent 26%)",
        f"{bubbles_lines('rgba(140,230,200,.045)')}",
        f"{bricks('rgba(0,0,0,.38)')} 0 0 / 128px 64px repeat",
        "radial-gradient(120% 100% at 50% 0%, #1c3a36 0%, #0f1d1b 75%)",
        f"{grain(.06, '150 230 200')}",
    ])

# ---------------------------------------------------------------- corrupted-land
themes["corrupted-land"] = dict(
    note="Wrongness in the ground: bruise-purple sky, a cracked earth and drifting embers.",
    pal=dict(ground="#1e1022", panel="#2b1730", edge="#512c5b", text="#f0e6f3", muted="#bda3c7", silver="#dd9cf0",
             gold="#f0c36a", blood="#ff82a0", ok="#8ad0a8", ink="#0e0612"),
    scrim="50%", peak="#42234b",
    atmosphere=[
        "radial-gradient(circle at 18% 28%, rgba(255,160,255,.55) 0 2px, transparent 3px)",
        "radial-gradient(circle at 72% 18%, rgba(255,160,255,.45) 0 2px, transparent 3px)",
        "radial-gradient(circle at 86% 52%, rgba(255,160,255,.40) 0 1.5px, transparent 3px)",
        "radial-gradient(circle at 40% 64%, rgba(255,160,255,.40) 0 1.5px, transparent 3px)",
        f"{cracks('rgba(255,140,255,.38)')} bottom / 100% 60vh no-repeat",
        "radial-gradient(55% 40% at 50% 100%, rgba(200,80,255,.26), transparent 72%)",
        "radial-gradient(120% 90% at 50% 0%, #38194a 0%, #1e1022 72%)",
        f"{grain(.05, '240 170 255')}",
    ])

# ---------------------------------------------------------------- river
themes["river"] = dict(
    note="Moving water: slate-blue flow lines, cool light on the bank and reeds at the edge.",
    pal=dict(ground="#0f1b21", panel="#173039", edge="#2b4b58", text="#e4eff2", muted="#a8c2ca", silver="#9fd6e6",
             gold="#d9c26a", blood="#e5798a", ok="#88c999", ink="#060f12"),
    scrim="50%", peak="#28485a",
    atmosphere=[
        f"{reeds('rgba(5,14,16,.9)')} left bottom / auto 30vh repeat-x",
        "radial-gradient(90% 28% at 50% 100%, rgba(120,200,225,.28), transparent 72%)",
        "repeating-linear-gradient(172deg, transparent 0 46px, rgba(160,215,235,.07) 47px 49px)",
        "linear-gradient(to bottom, transparent 30%, rgba(170,215,230,.12) 44%, transparent 58%)",
        "radial-gradient(120% 80% at 50% 0%, #1c4150 0%, #0f1b21 72%)",
        f"{grain(.05, '190 230 245')}",
    ])

# ---------------------------------------------------------------- coastal
themes["coastal"] = dict(
    note="Salt shore: a deep teal sea, pale light on the horizon and a band of sand.",
    pal=dict(ground="#10202a", panel="#193542", edge="#2f5565", text="#e8f0f2", muted="#aac4cc", silver="#b6e0e8",
             gold="#e0c878", blood="#e5798a", ok="#88c999", ink="#07131a"),
    scrim="50%", peak="#26495a",
    atmosphere=[
        f"{dunes('rgba(214,196,150,.55)', 'rgba(200,180,132,.65)', 'rgba(176,156,112,.8)')} bottom / 100% 26vh no-repeat",
        "linear-gradient(to bottom, transparent 40%, rgba(220,240,245,.16) 49%, transparent 58%)",
        "repeating-linear-gradient(180deg, transparent 0 38px, rgba(180,225,235,.06) 39px 41px)",
        "radial-gradient(120% 80% at 50% 0%, #1f4b5c 0%, #10202a 72%)",
        f"{grain(.05, '200 235 245')}",
    ])

HEADER = """/* Biome theme: {name}
   {note}

   Only variables live here. custom.css provides the layout and components, and loads
   first. To tune a theme, change the palette or edit --atmosphere (a stack of CSS
   background layers, top layer first). Keep text contrast at WCAG AA: the test suite
   checks it against the palette and the "peak" colour below.
   worst-case background: {peak}   (measured behind the reading column; run tools/measure_theme_contrast.py to refresh)
*/
"""

for name, t in themes.items():
    pal = t["pal"]
    lines = "\n".join(f"  --{k}: {v};" for k, v in pal.items())
    scheme = t.get("scheme", "dark")
    atmo = ",\n    ".join(t["atmosphere"])
    css = HEADER.format(name=name, note=t["note"], peak=t["peak"]) + f"""
:root[data-biome="{name}"] {{
{lines}
  --scrim: {t['scrim']};
  color-scheme: {scheme};
  --atmosphere:
    {atmo};
}}
"""
    open(f"{OUT}/{name}.css", "w").write(css)
    print(name, len(css))
