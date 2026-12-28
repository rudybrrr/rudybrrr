"""Builds README.md and the figures in assets/ for the profile.

The words are a model card in plain markdown. The figures are rudhresh.com's design language: Neue Montreal
large and tight, the night sky, the ink stage, the curved sheet edge, Rudy's bike. Colours and curves are the
site's own (app/_design/tokens.js in portfolio-site); the pictures in src/img come from its public/media.

Panels carry their own ground, so one file serves both GitHub themes; figures that sit on the page come in
light and dark. Everything comes wide and phone; <picture> picks one.

Run: python3 src/build.py   (needs fonttools, brotli, uharfbuzz, pillow)
The font is licensed, so it stays out of this public repo: it is read from a portfolio-site checkout next to
this one, or from $PORTFOLIO. Only the outlines of the glyphs used end up in the SVGs.
"""

import base64
import io
import math
import os
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image

from content import *  # noqa: F403 (it's all copy)

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'
IMG = ROOT / 'src/img'
FONT = Path(os.environ.get('PORTFOLIO', ROOT.parent / 'portfolio-site')) / 'app/_fonts/neue-montreal/regular/index.ttf'

INK, WHITE, GREY, ACCENT = '#141517', '#FFFFFF', '#999D9E', '#455CE9'
SITE, SOFT = 'cubic-bezier(.76,0,.24,1)', 'cubic-bezier(.22,1,.36,1)'
RADIUS = 20
# For figures drawn straight on GitHub's page. The accent is lifted on dark, where the site's blue sinks.
THEMES = {
    'light': {'ink': INK, 'muted': '#71717A', 'rule': '#D2D2D2', 'accent': ACCENT},
    'dark': {'ink': WHITE, 'muted': GREY, 'rule': '#34373b', 'accent': '#7c8df5'},
}
WIDE, PHONE_W = 880, 440

# --- type ----------------------------------------------------------------------------------

_tt = TTFont(FONT)
_tt.flavor = None
_buf = io.BytesIO()
_tt.save(_buf)
_upem, _order, _set = _tt['head'].unitsPerEm, _tt.getGlyphOrder(), _tt.getGlyphSet()
_hb = hb.Font(hb.Face(hb.Blob(_buf.getvalue())))
_paths = {}


def glyph_path(gid):
    if gid not in _paths:
        pen = SVGPathPen(_set, ntos=lambda v: f'{v:.0f}')
        _set[_order[gid]].draw(pen)
        _paths[gid] = pen.getCommands()
    return _paths[gid]


def tracking(size):
    """The site's two voices: display is tight, quiet is a touch open."""
    return -0.05 if size >= 60 else -0.035 if size >= 24 else -0.01 if size >= 18 else 0.005


def shape(text, size, track=None):
    track = tracking(size) if track is None else track
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(_hb, buf, {'liga': False})  # one glyph per letter, so letters can move alone
    k, x, out = size / _upem, 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        out.append((info.codepoint, x + pos.x_offset * k))
        x += pos.x_advance * k + track * size
    return out, x - track * size


def measure(text, size, track=None):
    return shape(text, size, track)[1] if text else 0


def wrap(text, size, width):
    lines, line = [], ''
    for word in text.split(' '):
        test = f'{line} {word}'.strip()
        if line and measure(test.replace('**', ''), size) > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def picture(name):
    return 'data:image/webp;base64,' + base64.b64encode((IMG / f'{name}.webp').read_bytes()).decode()


class Doc:
    """One SVG. Glyphs are defined once and placed with <use>."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.used, self.css, self.defs, self.body, self.clip = set(), [], [], [], None

    def add(self, svg):
        self.body.append(svg)

    def text(self, s, x, y, size, fill, anchor='start', opacity=1, track=None, letter=None):
        """letter(i, n) gives each glyph its own attributes, for type that moves letter by letter."""
        run, width = shape(s, size, track)
        x -= {'start': 0, 'middle': width / 2, 'end': width}[anchor]
        k, uses = size / _upem, []
        for i, (gid, gx) in enumerate(run):
            if glyph_path(gid):
                self.used.add(gid)
                use = f'<use href="#g{gid}" x="{(x + gx) / k:.0f}"/>'
                uses.append(f'<g {letter(i, len(run))}>{use}</g>' if letter else use)
        o = f' opacity="{opacity}"' if opacity < 1 else ''
        self.add(f'<g fill="{fill}"{o} transform="translate(0 {y:.2f}) scale({k:.5f} {-k:.5f})">{"".join(uses)}</g>')
        return width

    def image(self, name, x, y, w, h, attrs=''):
        self.add(f'<image href="{picture(name)}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" preserveAspectRatio="none" {attrs}/>')

    def stage(self, top=0, bottom=0):
        """Clips the figure to a sheet whose top edge sags in, or whose bottom edge arches in, by so many px.
        The low or high point drifts slowly across the middle, as the site's follows the cursor."""
        spots = [0.5, 0.34, 0.5, 0.66, 0.5]
        ds = [edge(self.w, self.h, top, bottom, self.w * a) for a in spots]
        self.defs.append(f'<clipPath id="still"><path d="{ds[0]}"/></clipPath><clipPath id="live"><path d="{ds[0]}">'
                         f'<animate attributeName="d" dur="16s" repeatCount="indefinite" calcMode="spline" values="{";".join(ds)}" '
                         f'keySplines="{";".join([".45 0 .55 1"] * 4)}"/></path></clipPath>')
        self.css.append('.stage{clip-path:url(#live)}@media(prefers-reduced-motion:reduce){.stage{clip-path:url(#still)}}')
        self.clip = 'stage'

    def save(self, name):
        glyphs = ''.join(f'<path id="g{g}" d="{glyph_path(g)}"/>' for g in sorted(self.used))
        css = ''.join(self.css) + '@media(prefers-reduced-motion:reduce){*{animation:none!important}}'
        body = ''.join(self.body)
        if self.clip:
            body = f'<g class="{self.clip}">{body}</g>'
        (ASSETS / f'{name}.svg').write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h:.0f}" viewBox="0 0 {self.w} {self.h:.0f}" role="img">'
            f'<title>{esc(self.title)}</title><style>{css}</style><defs>{glyphs}{"".join(self.defs)}</defs>{body}</svg>')


def edge(w, h, top, bottom, a):
    """A soft-cornered sheet with the site's bow in its top and bottom edges (archPath in sheet-curve.js)."""
    r = RADIUS
    left, right = a - r, w - r - a
    return (f'M{r} 0C{r + left * .5:.1f} 0 {a - left * .5:.1f} {top} {a:.1f} {top}C{a + right * .5:.1f} {top} {w - r - right * .5:.1f} 0 {w - r} 0'
            f'A{r} {r} 0 0 1 {w} {r}V{h - r}A{r} {r} 0 0 1 {w - r} {h}'
            f'C{w - r - right * .5:.1f} {h} {a + right * .5:.1f} {h - bottom} {a:.1f} {h - bottom}C{a - left * .5:.1f} {h - bottom} {r + left * .5:.1f} {h} {r} {h}'
            f'A{r} {r} 0 0 1 0 {h - r}V{r}A{r} {r} 0 0 1 {r} 0Z')


def variant(name, W):
    return name + ('-m' if W < 600 else '')


# --- figures -------------------------------------------------------------------------------

def hero(W):
    """The site's first screen: the name standing in the night sky, clouds behind it and in front."""
    narrow = W < 600
    pad, H = (20, 500) if narrow else (28, 520)
    d = Doc(W, H, f'{NAME}, {ROLE}, Singapore')
    d.css += [f'@keyframes rise{{from{{transform:translateY(-1100px)}}}}.r{{animation:rise 1.15s {SOFT} both}}',  # glyph units, y up
              f'@keyframes up{{from{{transform:translateY(70px)}}}}.up{{animation:up 1.8s {SOFT} both}}',
              '@keyframes drift{from{transform:translateX(-14px)}to{transform:translateX(14px)}}'
              '.a{animation:drift 19s ease-in-out infinite alternate}.b{animation:drift 13s ease-in-out -6s infinite alternate-reverse}']
    d.image('sky', 0, 0, W, H * 1.75)
    d.text(ROLE, pad, 36, 15, WHITE)
    d.text('Singapore', W - pad, 36, 15, WHITE, 'end')

    size = 100 * (W - 2 * pad) / measure(NAME, 100, -0.055)
    base = (86 if narrow else 62) + size * 0.76
    far, near = (900, 780) if narrow else (1200, 1010)
    d.add('<g class="up"><g class="a">')
    d.image('far', (W - far) * .6, base - (far * .03 if narrow else far * .035), far, far * 438 / 1800)
    d.add('</g></g>')
    d.defs.append(f'<clipPath id="name"><rect width="{W}" height="{base + size * .04:.1f}"/></clipPath>')
    d.add('<g clip-path="url(#name)">')
    mid = (len(NAME) - 1) / 2
    d.text(NAME, pad - size * .03, base, size, WHITE, track=-0.055,
           letter=lambda i, n: f'class="r" style="animation-delay:{.15 + abs(i - mid) * .05:.2f}s"')
    d.add('</g><g class="up" style="animation-duration:2.2s"><g class="b">')
    y = base + (34 if narrow else 6)
    d.image('near', (W - near) * .35, y, near, near * 598 / 2000)
    d.add(f'</g></g>')
    # The bank's own foot fades out, so a second one stands under it.
    d.add('<g class="a">')
    d.image('near', (W - near * 1.25) * .8, y + near * .15, near * 1.25, near * 1.25 * 598 / 2000)
    d.add('</g>')
    d.defs.append(f'<linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{INK}" stop-opacity="0"/><stop offset="1" stop-color="{INK}" stop-opacity=".62"/></linearGradient>')
    d.add(f'<rect y="{H * .55:.0f}" width="{W}" height="{H * .45:.0f}" fill="url(#shade)"/>')
    # The Ask pill, saying where a click goes.
    pw, by = measure('rudhresh.com', 16) + 74, H - (62 if narrow else 66)
    d.add(f'<rect x="{pad}" y="{by - 25}" width="{pw:.1f}" height="46" rx="23" fill="{WHITE}"/>')
    d.text('rudhresh.com', pad + 20, by + 3.5, 16, INK)
    d.text('→', pad + pw - 20, by + 3.5, 16, INK, 'end')
    d.stage(bottom=24 if narrow else 34)
    d.save(variant('hero', W))


def lit_lines(d, text, x, y, size, width, lh, ink, muted):
    """Wrapped text whose **phrases** are lit and the words around them quiet. Returns the end of the last line."""
    on, end = False, x
    for n, line in enumerate(wrap(text, size, width)):
        end = x
        for part in re.split(r'(\*\*)', line):
            if part == '**':
                on = not on
            elif part:
                d.text(part, end, y + n * lh, size, ink if on else muted)
                end += measure(part + '|', size) - measure('|', size)
    return end, y + n * lh


def ask(th, W):
    """Home's Ask: a quiet question over a hairline, the answer as the headline, its close rolling over."""
    t, narrow = THEMES[th], W < 600
    size = 33 if narrow else 45
    lh = size * 1.1
    q = 17 if narrow else 18
    d = Doc(W, 0, f'{PROMPT} {ANSWER.replace("**", "")} {CLOSES[0]}')
    d.css.append('@keyframes blink{50%{opacity:0}}.c{animation:blink 1.1s step-end infinite}')
    d.add(f'<rect class="c" x="0" y="{40 - q}" width="1.5" height="{q * 1.3:.0f}" fill="{t["accent"]}"/>')
    d.text(PROMPT, 7, 40, q, t['muted'])
    d.text('→', W, 40, q, t['accent'], 'end')
    d.add(f'<rect y="58" width="{W}" height="1" fill="{t["ink"]}"/>')
    x, y = lit_lines(d, ANSWER, 0, 58 + size * 1.35, size, W - 4 if narrow else 790, lh, t['ink'], t['muted'])
    room = max(measure(c, size) for c in CLOSES)
    if x + measure(' ', size) + room > W:
        x, y = 0, y + lh
    else:
        x += measure('| |', size) - 2 * measure('|', size)
    # Each letter leaves upwards as the next close's comes up from below: 0.65s, 14ms apart, as on the site.
    out = round(1.15 * _upem)
    d.css.append(f'@keyframes roll{{0%,39%{{transform:none;animation-timing-function:{SITE}}}50%{{transform:translateY({out}px)}}'
                 f'50.01%,89%{{transform:translateY({-out}px);animation-timing-function:{SITE}}}100%{{transform:none}}}}'
                 f'.o{{animation:roll 6s infinite}}.n{{transform:translateY({-out}px)}}')
    d.defs.append(f'<clipPath id="close"><rect x="{x - 4:.0f}" y="{y - size * .86:.1f}" width="{room + 12:.0f}" height="{size * 1.12:.1f}"/></clipPath>')
    d.add('<g clip-path="url(#close)">')
    d.text(CLOSES[0], x, y, size, t['ink'], letter=lambda i, n: f'class="o" style="animation-delay:{i * .014:.3f}s"')
    d.text(CLOSES[1], x, y, size, t['ink'], letter=lambda i, n: f'class="o n" style="animation-delay:{i * .014 - 3:.3f}s"')
    d.add('</g>')
    d.h = y + size * .7
    d.save(variant(f'ask-{th}', W))


MONTHS = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def months(y, m):
    return (y - 2025) * 12 + (m - 5)  # 0 = May 2025


def loss(m, val=False):
    """Illustrative: a decaying curve that rolls a little, and the game-jam spike in June 2026."""
    base = 0.2 + 0.72 * math.exp(-max(m, -1) / 6.5)
    spike = 0.13 * math.exp(-((m - 13.4) / 0.75) ** 2)
    if val:
        return base + 0.12 + 0.03 * math.sin(m * .9 + 1) + 0.018 * math.sin(m * 2.3) + spike * .5
    return base + 0.012 * math.sin(m * 1.7) + spike


def training(W):
    """The loss curve as the site's road: train is the near ridge, val the far one, and the bike rides down it."""
    narrow = W < 600
    pad = 20 if narrow else 28
    scene = 330 if narrow else 528
    T, B = (110, 290) if narrow else (112, 340)  # where loss 1 and 0 sit
    span = months(*NOW) + 1
    M = lambda x: x / W * span  # noqa: E731
    Y = lambda x, val=False: B - (B - T) * loss(M(x), val)  # noqa: E731
    d = Doc(W, scene, 'Training loss, May 2025 to now, illustrative. Checkpoints: '
            + '; '.join(f'{MONTHS[c[1]]} {c[0]}: {c[2]}' for c in CHECKPOINTS))
    d.defs.append(f'<linearGradient id="far" gradientUnits="userSpaceOnUse" x1="0" y1="{T}" x2="0" y2="{B + 30}"><stop stop-color="#56618a"/><stop offset="1" stop-color="#6f7aa3"/></linearGradient>'
                  f'<linearGradient id="near" gradientUnits="userSpaceOnUse" x1="0" y1="{T}" x2="0" y2="{scene}"><stop stop-color="#2b3143"/><stop offset=".55" stop-color="#1c1f28"/><stop offset="1" stop-color="{INK}"/></linearGradient>')
    d.image('sky', 0, -B * .95, W, B * 2.05)
    pw = 300 if narrow else 430
    d.css.append('@keyframes drift{from{transform:translateX(-24px)}to{transform:translateX(24px)}}.a{animation:drift 26s ease-in-out infinite alternate}')
    d.add('<g class="a" opacity=".85">')
    d.image('puff1', W - pw * 1.02, B - pw * .56, pw, pw * 464 / 1100)
    d.add('</g>')

    def ridge(val):
        return 'M0 {0}L{1}V{0}Z'.format(scene, 'L'.join(f'{x} {Y(x, val):.1f}' for x in range(0, W + 1, 4)))
    d.add(f'<path d="{ridge(True)}" fill="url(#far)"/>')

    # The bike stands on the ridge by its two contact points, so it pitches with the slope.
    bw, bh = Image.open(IMG / 'bike-side.webp').size
    k = (84 if narrow else 124) / bw
    rear, front = bw * .2, bw * .795  # the hubs

    def ride(x):
        x2 = x + (front - rear) * k
        y1, y2 = Y(x), Y(x2)
        return f'translate({x:.1f}px,{y1 + 1:.1f}px) rotate({math.degrees(math.atan2(y2 - y1, x2 - x)):.2f}deg)'
    rest = W - pad - bw * k * .98
    start, frames = -bw * k * 1.1, []
    for i in range(31):  # rolls in, down and up to now, waits, rides off, comes round again
        p = i / 30
        frames.append((p * 42, start + (rest - start) * (1 - (1 - p) ** 1.7)))
    frames += [(88 + 12 * i / 6, rest + (W + 40 - rest) * (i / 6) ** 2) for i in range(7)]
    d.css.append('@keyframes ride{' + ''.join(f'{p:.1f}%{{transform:{ride(x)}}}' for p, x in frames) + '}'
                 f'.k{{transform:{ride(rest)};animation:ride 20s linear infinite}}')
    d.add(f'<path d="{ridge(False)}" fill="url(#near)"/><g class="k">')
    d.image('bike-side', -rear * k, -bh * k, bw * k, bh * k)
    d.add('</g>')

    small = 15 if narrow else 14
    d.text('Training loss', pad, 44 if not narrow else 42, 25 if narrow else 27, WHITE)
    note = 'Illustrative. Nobody measured it.'
    if narrow:
        d.text(note, pad, 66, small, WHITE, opacity=.75)
    else:
        d.text(note, W - pad, 42, small, WHITE, 'end', opacity=.8)
    vx = W * .3
    d.text('val', vx, Y(vx, True) + (22 if narrow else 24), small, WHITE, opacity=.9)
    d.text('train', pad if narrow else W * .045, Y(W * .09) + (34 if narrow else 40), small, WHITE, opacity=.7) if narrow else \
        d.text('train', vx, Y(vx) + 26, small, WHITE, opacity=.7)

    if narrow:
        for yy, mo, _, _ in CHECKPOINTS:
            x = (months(yy, mo) + .5) / span * W
            d.add(f'<rect x="{x:.1f}" y="{Y(x) + 3:.1f}" width="1" height="14" fill="{WHITE}" opacity=".6"/>')
        y = scene
        for yy, mo, label, _ in CHECKPOINTS:
            d.add(f'<rect x="{pad}" y="{y}" width="{W - 2 * pad}" height="1" fill="{WHITE}" opacity=".14"/>')
            d.text(f'{MONTHS[mo]} {yy}', pad, y + 28, 15, GREY)
            for line in wrap(label, 17, W - 2 * pad - 96):
                d.text(line, pad + 96, y + 28, 17, WHITE)
                y += 23
            y += 21
        d.h = y + 8
        d.body.insert(0, f'<rect width="{W}" height="{d.h}" fill="{INK}"/>')
    else:
        for yy, mo, label, lane in CHECKPOINTS:
            x = (months(yy, mo) + .5) / span * W
            end = x > W - 160
            lines = wrap(label, 15, (136, 180, 240)[lane])
            ty = (356, 410, 480)[lane]
            d.add(f'<rect x="{x:.1f}" y="{Y(x) + 4:.1f}" width="1" height="{ty + len(lines) * 19 + 4 - Y(x) - 4:.1f}" fill="{WHITE}" opacity=".3"/>')
            tx, an = (x - 10, 'end') if end else (x + 11, 'start')
            d.text(f'{MONTHS[mo]} {yy}', tx, ty, 13, WHITE, an, opacity=.6)
            for j, line in enumerate(lines):
                d.text(line, tx, ty + 19 * (j + 1), 15, WHITE, an)
    d.stage()
    d.save(variant('training', W))


def work(W):
    """Home's Selected work, in slices so each name is its own link: they stack into one ink stage."""
    narrow = W < 600
    pad = 20 if narrow else 28
    size = 66 if narrow else 98

    def piece(h, title, top=0, bottom=0, first=False, last=False):
        d = Doc(W, h, title)
        d.add(f'<rect width="{W}" height="{h}" fill="{INK}"/>')
        # Only the outer edges are shaped; the shape runs on past the seams.
        shape_ = edge(W, h + (0 if last else 60) + (0 if first else 60), top, bottom, W / 2)
        if first or last:
            d.defs.append(f'<clipPath id="still"><path transform="translate(0 {0 if first else -60})" d="{shape_}"/></clipPath>')
            d.css.append('.stage{clip-path:url(#still)}')
            d.clip = 'stage'
        return d
    total = sum(1 for g in TASKS if g[0] != 'Still training' for _ in g[3]) + len(DEPLOYMENTS)
    h = 96 if narrow else 112
    d = piece(h, f'Selected work. View all {total} on rudhresh.com', top=18 if narrow else 26, first=True)
    d.text('Selected work', pad, h - 26, 25 if narrow else 27, WHITE)
    d.text(f'View all {total} →', W - pad, h - 26, 15, GREY, 'end')
    d.save(variant('work-head', W))
    for name, slug, label, line in SHOWCASE:
        iw = W - 2 * pad if narrow else 184
        ih = iw * .75 if not narrow else iw * .56
        h = round(ih + 176) if narrow else 194
        lines = wrap(line, 16, W - 2 * pad) if narrow else [line]
        if narrow:
            h += 22 * (len(lines) - 1)
        d = piece(h, f'{name}. {line} {label}.')
        d.add(f'<rect x="{pad}" width="{W - 2 * pad}" height="1" fill="{WHITE}" opacity=".16"/>')
        iy = 28 if narrow else 28
        ix = W - pad - iw
        d.defs.append(f'<clipPath id="i"><rect x="{ix}" y="{iy}" width="{iw}" height="{ih:.1f}" rx="12"/></clipPath>')
        d.add(f'<image href="{picture(slug)}" x="{ix}" y="{iy}" width="{iw}" height="{iw * .75:.1f}" clip-path="url(#i)"/>'
              f'<rect x="{ix + .5}" y="{iy + .5}" width="{iw - 1}" height="{ih - 1:.1f}" rx="11.5" fill="none" stroke="{WHITE}" stroke-opacity=".16"/>')
        if narrow:
            y = iy + ih + 70
            d.text(name, pad - 3, y, size, WHITE)
            for j, l in enumerate(lines):
                d.text(l, pad, y + 34 + 22 * j, 16, GREY)
        else:
            d.text(name, pad - 5, 112, size, WHITE)
            d.text(line, pad, 154, 15, GREY)
        d.save(variant(f'work-{slug}', W))
    d = piece(56, '', bottom=18 if narrow else 26, last=True)
    d.add(f'<rect x="{pad}" width="{W - 2 * pad}" height="1" fill="{WHITE}" opacity=".16"/>')
    d.save(variant('work-foot', W))


def toolbox(th, W):
    """About's How I build: the lead, then a column per layer under a hairline, its tools quiet."""
    t, narrow = THEMES[th], W < 600
    d = Doc(W, 0, ' '.join(TOOLBOX_LEAD) + ' ' + '. '.join(f'{k}: {", ".join(v)}' for k, v in TOOLBOX.items()))
    size = 35 if narrow else 50
    for i, line in enumerate(TOOLBOX_LEAD):
        d.text(line, -1, 52 + i * size * 1.04, size, t['ink'])
    top = 52 + size * 1.04 + (52 if narrow else 60)
    cols, gap = (2, 24) if narrow else (4, 28)
    cw = (W - gap * (cols - 1)) / cols
    row = 24 if narrow else 23
    items = list(TOOLBOX.items())
    for r in range(0, len(items), cols):
        for c, (word, tools) in enumerate(items[r:r + cols]):
            x = c * (cw + gap)
            d.add(f'<rect x="{x:.1f}" y="{top}" width="{cw:.1f}" height="1" fill="{t["rule"]}"/>')
            d.text(word, x, top + 46, 31, t['ink'])
            for j, tool in enumerate(tools):
                d.text(tool, x, top + 80 + j * row, 16.5 if narrow else 15.5, t['muted'])
        top += 80 + max(len(v) for _, v in items[r:r + cols]) * row + 18
    d.h = top - 18
    d.save(variant(f'toolbox-{th}', W))


def footer(W):
    """The night ride: the bike from behind on the ink, its tail light breathing."""
    narrow = W < 600
    pad, H = (20, 610) if narrow else (28, 440)
    d = Doc(W, H, 'Start a conversation')
    d.add(f'<rect width="{W}" height="{H}" fill="{INK}"/>')
    iw = 372 if narrow else 372
    ih = iw * 1000 / 780
    ix, iy = (W - iw + 24, 176) if narrow else (W - iw, 24)
    d.defs.append('<radialGradient id="red"><stop stop-color="#ff2a1f" stop-opacity=".55"/><stop offset=".35" stop-color="#ff2a1f" stop-opacity=".16"/><stop offset="1" stop-color="#ff2a1f" stop-opacity="0"/></radialGradient>'
                  f'<linearGradient id="sink" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{INK}" stop-opacity="0"/><stop offset="1" stop-color="{INK}"/></linearGradient>')
    d.css.append('@keyframes breathe{50%{opacity:.35}}.l{animation:breathe 4.5s ease-in-out infinite}')
    d.image('bike-night', ix, iy, iw, ih)
    s = iw / 780
    lx, ly = ix + (1494 - 1140) * s, iy + (478 - 200) * s
    d.add(f'<circle class="l" cx="{lx:.1f}" cy="{ly:.1f}" r="62" fill="url(#red)"/>')
    d.add(f'<rect y="{H - 190}" width="{W}" height="190" fill="url(#sink)"/>')
    size = 62 if narrow else 78
    y = 100 if narrow else 158
    d.text('Start a', pad - 3, y, size, WHITE)
    d.text('conversation →', pad - 3, y + size * 1.0, size, WHITE, track=-0.05 if not narrow else -0.055)
    d.text(EMAIL, pad, H - 32, 16, WHITE)
    d.stage(top=18 if narrow else 30)
    d.save(variant('footer', W))


# --- README --------------------------------------------------------------------------------

PHONE = '(max-width: 600px)'


def pic(name, alt, themed=False, slice_=False):
    dark = '(prefers-color-scheme: dark)'
    if themed:
        sources = [(f'{PHONE} and {dark}', f'{name}-dark-m'), (PHONE, f'{name}-light-m'), (dark, f'{name}-dark')]
    else:
        sources = [(PHONE, f'{name}-m')]
    return ('<picture>' + ''.join(f'<source media="{m}" srcset="assets/{f}.svg">' for m, f in sources)
            + f'<img src="assets/{name}{"-light" if themed else ""}.svg" width="100%"{" align=top" if slice_ else ""} alt="{esc(alt)}"></picture>').replace('align=top', 'align="top"')


def link(href, inner):
    return f'<a href="{href}">{inner}</a>'


def table(head, rows):
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(r) + ' |' for r in rows])


def readme():
    out = [
        link(URL, pic('hero', f'{NAME} {ROLE}, Singapore. Opens rudhresh.com')),
        link(f'{URL}/contact#ask', pic('ask', f'{PROMPT} {ANSWER.replace("**", "")} {CLOSES[0]}', themed=True)),
        '## Model details',
        '\n'.join(f'- **{k}:** {v}' for k, v in DETAILS),
        '## Training',
        pic('training', 'An illustrative training-loss curve from May 2025 to now, ridden downhill by a road bike. Checkpoints: '
            + '; '.join(f'{MONTHS[c[1]]} {c[0]}, {c[2]}' for c in CHECKPOINTS)),
        '**Training data**\n\n' + '\n'.join(f'- {x}' for x in TRAINING_DATA),
        '## Evaluation',
        table(['Benchmark', 'Result'], [(f'{b}<br><sub>{n}</sub>', r) for b, r, n in EVALUATION]),
        '## Deployments',
        table(['Where', 'What it had to do'], [(f'[**{n}**]({h})<br><sub>{r}</sub>', c) for n, h, r, c in DEPLOYMENTS]),
        '## Downstream tasks',
        # One paragraph, so the slices stack with no gap between them.
        '\n'.join([link(f'{URL}/work', pic('work-head', 'Selected work, view all', slice_=True))]
                  + [link(CASE + slug, pic(f'work-{slug}', f'{name}. {line}', slice_=True)) for name, slug, _, line in SHOWCASE]
                  + [pic('work-foot', '', slice_=True)]),
        'Every project, grouped. Names open the case study; *code* opens the repo.',
    ]
    for name, line, is_open, tasks in TASKS:
        rows = [(f'[**{x["name"]}**]({x["href"]})' + (f'<br><sub>[code]({x["repo"]})</sub>' if x['repo'] else ''),
                 f'{x["claim"]}<br><sub>{x["setting"]}</sub>') for x in tasks]
        out.append(f'<details{" open" if is_open else ""}>\n<summary><b>{name}</b> &nbsp;{len(tasks)} &nbsp;<i>{line}</i></summary>\n\n'
                   + table(['Task', 'What it does'], rows) + '\n\n</details>')
    out += [
        '> [!TIP]\n> ' + MORE,
        '## Toolbox',
        pic('toolbox', ' '.join(TOOLBOX_LEAD) + ' ' + '. '.join(f'{k}: {", ".join(v)}' for k, v in TOOLBOX.items()), themed=True),
        '## Intended use',
        '\n'.join(f'- {x}' for x in INTENDED),
        '**Out of scope**\n\n' + '\n'.join(f'- {x}' for x in OUT_OF_SCOPE),
        '## Limitations and biases',
        '\n'.join(f'- {x}' for x in LIMITATIONS),
        '## How to use',
        f'```python\nfrom rudy import Rudy\n\nrudy = Rudy.from_pretrained("rudybrrr/rudy")\n'
        f'rudy.contact(email="{EMAIL}")  # also LinkedIn, Telegram\n```',
        f'[Email](mailto:{EMAIL}) &nbsp;·&nbsp; [LinkedIn]({LINKEDIN}) &nbsp;·&nbsp; [Telegram]({TELEGRAM}) &nbsp;·&nbsp; [rudhresh.com]({URL})',
        '## Citation',
        '```bibtex\n@misc{ravichandran2026rudy,\n  author = {Ravichandran, Agne Rudhresh},\n'
        '  title  = {Rudy: a full-stack AI engineer},\n  year   = {2026},\n'
        f'  note   = {{Open to internships}},\n  url    = {{{URL}}}\n}}\n```',
        link(f'{URL}/contact', pic('footer', 'Start a conversation')),
    ]
    (ROOT / 'README.md').write_text('<!-- Generated by src/build.py from src/content.py. Edit those, not this. -->\n\n'
                                    + '\n\n'.join(out) + '\n')


if __name__ == '__main__':
    ASSETS.mkdir(exist_ok=True)
    for f in ASSETS.glob('*.svg'):
        f.unlink()
    for W in (WIDE, PHONE_W):
        hero(W)
        training(W)
        work(W)
        footer(W)
        for th in THEMES:
            ask(th, W)
            toolbox(th, W)
    readme()
    print(f'built {len(list(ASSETS.glob("*.svg")))} svgs')
