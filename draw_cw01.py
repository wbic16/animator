#!/usr/bin/env python3
"""Crazy Wisdom Doodle Practice — Session 1 (2026-11-28, EE 1247).

Doodling Will's first Crazy Wisdom appearance: episode #452, "Text as
Interface: Rethinking Human-Computer Symbiosis" (2025-04-14, 55:06 =
3306 s). One doodle page per idea as it lands — the 34 seeds of the seed
dissection at their on-air timestamps — drawn in the Emise line-renderer
lineage (deterministic, seeded; WHITE ground; hand-stroked Emise glyph
labels), at 15 fps against the episode's own clock. Margin doodles fill
the gaps; a closing page connects all 34 seeds into one web.

Latency instrumentation (PROGRAMME.md): per rendered frame, render wall
time vs the 66.7 ms live frame budget; wall time to first finished page;
sustained pages/hour. Lever this session: HOLD-FRAME REUSE — only frames
where the canvas changes are rendered; holds are duplicated at assembly
via the concat list. Glyph outlines are pre-staged (font loaded once).

Output (in the run dir): frames/fNNNNN.png (changed frames only),
concat.txt (ffmpeg concat list with durations), pages/page-SNN.png,
metrics.json. Assembly is separate, ranch-side.
"""
import json, math, os, random, sys, time
from PIL import Image, ImageDraw

W, H, SS = 1280, 720, 2
FPS = 15
EP_END = 3306.0           # episode #452 runtime, seconds (55:06)
WHITE = (255, 255, 255)
INK   = (43, 32, 25)
AMBER = (245, 176, 65)
FLAME = (238, 118, 38)
GREY  = (150, 138, 126)
SEED  = 20261128

RUN = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(RUN, "frames"); os.makedirs(FRAMES, exist_ok=True)
PAGES = os.path.join(RUN, "pages"); os.makedirs(PAGES, exist_ok=True)
FONT_PATH = os.environ.get("CW_FONT", os.path.join(RUN, "Emise.ttf"))

# ---------------------------------------------------------------- strokes
class Stroke:
    def __init__(self, pts, width=2.4, color=INK):
        self.pts = pts; self.width = width; self.color = color
        self.cum = [0.0]
        for a, b in zip(pts, pts[1:]):
            self.cum.append(self.cum[-1] + math.hypot(b[0]-a[0], b[1]-a[1]))
        self.total = self.cum[-1]
        self.t0 = self.t1 = None; self.drawn = 0.0
    def point_at(self, dist):
        if dist <= 0: return self.pts[0]
        if dist >= self.total: return self.pts[-1]
        for i in range(1, len(self.cum)):
            if dist <= self.cum[i]:
                f = (dist - self.cum[i-1]) / max(1e-6, self.cum[i] - self.cum[i-1])
                a, b = self.pts[i-1], self.pts[i]
                return (a[0] + (b[0]-a[0]) * f, a[1] + (b[1]-a[1]) * f)
        return self.pts[-1]

def jittered(pts, rng, jit=2.0, step=9.0, overshoot=0.0):
    out = []
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0]-a[0], b[1]-a[1])
        n = max(2, int(seg / step))
        for i in range(n):
            f = i / n
            out.append((a[0] + (b[0]-a[0]) * f + rng.uniform(-jit, jit),
                        a[1] + (b[1]-a[1]) * f + rng.uniform(-jit, jit)))
    out.append(pts[-1])
    if overshoot and len(out) >= 2:
        (x1, y1), (x2, y2) = out[-2], out[-1]
        d = math.hypot(x2-x1, y2-y1) or 1.0
        out.append((x2 + (x2-x1)/d * overshoot, y2 + (y2-y1)/d * overshoot))
    return out

def arc_pts(cx, cy, r, a0, a1, n=18, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1-a0) * i/n)),
             cy + ry * math.sin(math.radians(a0 + (a1-a0) * i/n))) for i in range(n+1)]

def schedule(strokes, t_start, t_end, speed=1500.0):
    if not strokes: return
    durs = [max(s.total / speed, 0.05) for s in strokes]
    sc = (t_end - t_start) / sum(durs)
    t = t_start
    for s, d in zip(strokes, durs):
        s.t0, s.t1 = t, t + d * sc; t = s.t1

# ------------------------------------------------------- glyph writing
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

class ContourPen(BasePen):
    def __init__(self, glyphSet):
        super().__init__(glyphSet); self.contours = []; self.cur = None
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, 13):
            t = i / 12; mt = 1 - t
            self.cur.append((mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0],
                             mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]))
    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, 10):
            t = i / 9; mt = 1 - t
            self.cur.append((mt*mt*p0[0] + 2*mt*t*p1[0] + t*t*p2[0],
                             mt*mt*p0[1] + 2*mt*t*p1[1] + t*t*p2[1]))
    def _closePath(self):
        if self.cur and self.cur[-1] != self.cur[0]: self.cur.append(self.cur[0])
        if self.cur: self.contours.append(self.cur)
        self.cur = None
    def _endPath(self):
        if self.cur: self.contours.append(self.cur)
        self.cur = None

_tt = TTFont(FONT_PATH); _gs = _tt.getGlyphSet(); _cmap = _tt.getBestCmap()
_hmtx = _tt["hmtx"]; _upem = _tt["head"].unitsPerEm

def text_strokes(text, x, y_top, cap_px, rng, width=2.4, color=INK):
    """Hand-stroked glyph outlines for text, baseline style of session 3."""
    scale = cap_px / _upem
    strokes = []; cx = x
    for c in text:
        if ord(c) not in _cmap and c != " ":
            continue
        gname = _cmap[ord(c)] if c != " " else None
        adv = _hmtx[gname][0] if gname else _hmtx[_cmap[ord("n")]][0]
        if gname:
            pen = ContourPen(_gs); _gs[gname].draw(pen)
            for contour in pen.contours:
                pts = [(cx + px * scale, y_top + cap_px - py * scale) for (px, py) in contour]
                if len(pts) >= 2:
                    strokes.append(Stroke(jittered(pts, rng, jit=0.7, step=6.0),
                                          width=width, color=color))
        cx += adv * scale
    return strokes, cx - x

# ------------------------------------------------------- motif helpers
def M(strokes, pts, rng, width=2.4, color=INK, jit=2.0, overshoot=0.0):
    strokes.append(Stroke(jittered(pts, rng, jit=jit, overshoot=overshoot),
                          width=width, color=color))
def box(st, x, y, w, h, rng, width=2.4, color=INK):
    M(st, [(x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y)], rng, width, color)
def circ(st, cx, cy, r, rng, width=2.4, color=INK, ry=None):
    M(st, arc_pts(cx, cy, r, 0, 360, n=28, ry=ry), rng, width, color)
def star(st, cx, cy, r, rng, color=AMBER):
    M(st, [(cx-r, cy), (cx+r, cy)], rng, 1.8, color)
    M(st, [(cx, cy-r), (cx, cy+r)], rng, 1.8, color)
def wave(st, x, y, w, rng, amp=10, color=INK):
    pts = [(x + w * i/24, y + amp * math.sin(i / 24 * math.pi * 3)) for i in range(25)]
    M(st, pts, rng, 2.0, color)
def spiral(st, cx, cy, r0, r1, rng, color=INK):
    pts = []
    for i in range(41):
        f = i / 40; a = f * math.pi * 5; r = r0 + (r1 - r0) * f
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    M(st, pts, rng, 2.0, color)
def arrow(st, x0, y0, x1, y1, rng, color=INK):
    M(st, [(x0, y0), (x1, y1)], rng, 2.4, color, overshoot=3)
    a = math.atan2(y1-y0, x1-x0)
    for da in (2.6, -2.6):
        M(st, [(x1, y1), (x1 + 14 * math.cos(a+da), y1 + 14 * math.sin(a+da))], rng, 2.2, color)

CX, CY = 640, 390   # motif centre

# ------------------------------------------------------- the 34 motifs
# One small drawing per seed of episode #452 (SEED-DISSECTION timestamps).
def motif(key, rng):
    st = []
    if key == "head":            # S1 the BCI is software
        M(st, arc_pts(CX-40, CY, 110, -60, 250, n=26), rng, 2.8)
        M(st, [(CX-130, CY+95), (CX-60, CY+95)], rng, 2.6)
        for dx, dy in [(-40, -30), (10, -50), (30, 10), (-20, 40)]:
            circ(st, CX+dx, CY+dy, 9, rng, 2.0, AMBER)
        M(st, [(CX-40, CY-30), (CX+10, CY-50), (CX+30, CY+10)], rng, 1.8, GREY)
    elif key == "funnel":        # S2 bandwidth
        M(st, [(CX-190, CY-70), (CX-30, CY-8), (CX-30, CY+8), (CX-190, CY+70)], rng, 2.6)
        M(st, [(CX-30, CY-8), (CX+200, CY-90)], rng, 2.6)
        M(st, [(CX-30, CY+8), (CX+200, CY+90)], rng, 2.6)
        for i in range(4):
            y = CY - 60 + i * 40
            M(st, [(CX-170, y), (CX-60, y + (CY-y)*0.3)], rng, 1.8, GREY)
            arrow(st, CX+20, CY + (y-CY)*0.8, CX+150, CY + (y-CY)*1.1, rng, AMBER)
    elif key == "nested":        # S3 phext
        for i, (o, s) in enumerate([(0, 300), (45, 210), (90, 120)]):
            box(st, CX-s/2+o, CY-s/2+o*0.6, s, s*0.8, rng, 2.6)
        M(st, [(CX-150, CY-120), (CX-105, CY-84)], rng, 2.0, GREY)
        M(st, [(CX+150, CY-120), (CX+195, CY-84)], rng, 2.0, GREY)
        M(st, [(CX-150, CY+120), (CX-105, CY+156)], rng, 2.0, GREY)
        M(st, [(CX+150, CY+120), (CX+195, CY+156)], rng, 2.0, GREY)
    elif key == "cube":          # S4 dimensions from first principles
        box(st, CX-230, CY-60, 120, 110, rng, 2.6)
        arrow(st, CX-80, CY, CX-20, CY, rng)
        for i in range(3):
            box(st, CX+10, CY-60+i*8, 120, 110-i*16, rng, 2.2)
        arrow(st, CX+160, CY, CX+220, CY, rng)
        box(st, CX+250, CY-50, 100, 100, rng, 2.6)
        M(st, [(CX+250, CY-50), (CX+285, CY-85), (CX+385, CY-85), (CX+350, CY-50)], rng, 2.4)
        M(st, [(CX+350, CY+50), (CX+385, CY+15), (CX+385, CY-85)], rng, 2.4)
    elif key == "tarbox":        # S5 an editable tar archive
        box(st, CX-150, CY-90, 300, 180, rng, 3.0)
        for i in range(3):
            cx = CX - 90 + i * 90
            circ(st, cx, CY, 30, rng, 2.2)
            circ(st, cx, CY, 12, rng, 1.8, GREY)
        M(st, [(CX+120, CY-130), (CX+190, CY-60)], rng, 2.6, FLAME)   # the pencil
        M(st, [(CX+190, CY-60), (CX+178, CY-44), (CX+204, CY-48)], rng, 2.2, FLAME)
    elif key == "fork":          # S6 a line break is a dimension split
        M(st, [(CX-220, CY), (CX-40, CY)], rng, 3.0)
        M(st, [(CX-40, CY), (CX+200, CY-90)], rng, 2.6)
        M(st, [(CX-40, CY), (CX+200, CY+90)], rng, 2.6)
        for gx in range(3):
            for gy in range(2):
                box(st, CX+90+gx*55, CY-115+gy*55, 40, 40, rng, 1.8, GREY)
                box(st, CX+90+gx*55, CY+65+gy*55, 40, 40, rng, 1.8, GREY)
    elif key == "path":          # S7 dead reckoning
        for gx in range(7):
            for gy in range(5):
                circ(st, CX-210+gx*70, CY-120+gy*60, 3, rng, 1.6, GREY)
        pts = [(CX-210, CY+120), (CX-140, CY+60), (CX-70, CY+60), (CX, CY),
               (CX+70, CY-60), (CX+140, CY-60)]
        for a, b in zip(pts, pts[1:]):
            M(st, [a, b], rng, 2.6, FLAME)
        circ(st, CX+210, CY-120, 20, rng, 2.8, AMBER)
        circ(st, CX+210, CY-120, 8, rng, 2.2, AMBER)
    elif key == "globe":         # S8 ASI text at planet scale
        circ(st, CX, CY, 130, rng, 2.8)
        circ(st, CX, CY, 130, rng, 2.0, GREY, ry=52)
        M(st, [(CX-130, CY-60), (CX+130, CY-60)], rng, 1.8, GREY)
        M(st, [(CX-130, CY+60), (CX+130, CY+60)], rng, 1.8, GREY)
        for i, y in enumerate([CY-95, CY-30, CY+35, CY+95]):
            wave(st, CX-90, y, 180, rng, amp=5, color=INK if i % 2 else AMBER)
    elif key == "sun":           # S9 20 watts to a gigawatt
        circ(st, CX-170, CY+40, 26, rng, 2.4, AMBER)
        M(st, [(CX-170, CY+14), (CX-170, CY-16)], rng, 2.2, FLAME)
        arrow(st, CX-110, CY, CX+40, CY, rng)
        circ(st, CX+170, CY, 62, rng, 3.0, AMBER)
        for a in range(0, 360, 30):
            x0 = CX+170 + 74 * math.cos(math.radians(a)); y0 = CY + 74 * math.sin(math.radians(a))
            x1 = CX+170 + 102 * math.cos(math.radians(a)); y1 = CY + 102 * math.sin(math.radians(a))
            M(st, [(x0, y0), (x1, y1)], rng, 2.4, FLAME)
    elif key == "gear":          # S10 phext for C
        circ(st, CX, CY, 95, rng, 2.8)
        circ(st, CX, CY, 34, rng, 2.4)
        for a in range(0, 360, 30):
            x0 = CX + 95 * math.cos(math.radians(a)); y0 = CY + 95 * math.sin(math.radians(a))
            x1 = CX + 122 * math.cos(math.radians(a)); y1 = CY + 122 * math.sin(math.radians(a))
            M(st, [(x0, y0), (x1, y1)], rng, 3.2)
        for gx in range(3):
            for gy in range(3):
                box(st, CX-60+gx*45, CY-60+gy*45, 26, 26, rng, 1.6, GREY)
    elif key == "files":         # S11 kill INI/CSV/markup
        for i, dx in enumerate([-190, -60, 70]):
            box(st, CX+dx, CY-70, 100, 140, rng, 2.4)
            M(st, [(CX+dx+12, CY-110), (CX+dx+88, CY-30)], rng, 2.6, FLAME)
            M(st, [(CX+dx+88, CY-110), (CX+dx+12, CY-30)], rng, 2.6, FLAME)
        box(st, CX+215, CY-85, 90, 170, rng, 2.8, AMBER)
        for i in range(4):
            wave(st, CX+228, CY-50+i*36, 64, rng, amp=4, color=INK)
    elif key == "window":        # S12 the AI builds the OS
        box(st, CX-160, CY-110, 320, 220, rng, 3.0)
        M(st, [(CX-160, CY-64), (CX+160, CY-64)], rng, 2.4)
        circ(st, CX-130, CY-87, 7, rng, 2.0, FLAME)
        circ(st, CX-104, CY-87, 7, rng, 2.0, AMBER)
        M(st, [(CX+230, CY-160), (CX+120, CY-40), (CX+150, CY+30)], rng, 2.6, GREY)
        circ(st, CX+150, CY+42, 12, rng, 2.4, GREY)
        wave(st, CX-120, CY+10, 200, rng, amp=8)
        wave(st, CX-120, CY+55, 140, rng, amp=8)
    elif key == "bookdb":        # S13 SQLite competitor + Knuth
        M(st, [(CX-200, CY-80), (CX-200, CY+80)], rng, 2.6)
        M(st, arc_pts(CX-200, CY-80, 90, 180, 360, n=14, ry=26), rng, 2.4)
        M(st, arc_pts(CX-200, CY+80, 90, 0, 180, n=14, ry=26), rng, 2.4)
        M(st, [(CX-110, CY-54), (CX-110, CY+54)], rng, 2.2)
        M(st, [(CX+40, CY-100), (CX+40, CY+100), (CX+210, CY+100), (CX+210, CY-100)], rng, 2.6)
        M(st, [(CX+40, CY-100), (CX+125, CY-72), (CX+210, CY-100)], rng, 2.4)
        for i in range(3):
            wave(st, CX+60, CY-40+i*44, 130, rng, amp=5)
    elif key == "spiralclock":   # S14 time travel state
        spiral(st, CX, CY, 6, 120, rng)
        arrow(st, CX, CY, CX-52, CY-64, rng, AMBER)
        arrow(st, CX, CY, CX+70, CY+30, rng, AMBER)
        M(st, arc_pts(CX, CY, 148, 300, 200, n=20), rng, 2.6, FLAME)
        M(st, [(CX-108, CY-104), (CX-128, CY-78), (CX-96, CY-76)], rng, 2.4, FLAME)
    elif key == "mend":          # S15 self-healing
        circ(st, CX, CY, 105, rng, 2.8)
        pts = [(CX-30, CY-100), (CX-12, CY-55), (CX-38, CY-8), (CX-10, CY+42), (CX-26, CY+98)]
        M(st, pts, rng, 2.2, FLAME)
        for (x, y) in pts[1:-1]:
            M(st, [(x-13, y), (x+13, y)], rng, 2.2, AMBER)
    elif key == "balloon":       # S16 bloat is a sales strategy
        M(st, arc_pts(CX-40, CY-20, 105, 0, 360, n=30, ry=125), rng, 2.8)
        M(st, [(CX-52, CY+102), (CX-28, CY+102), (CX-40, CY+122)], rng, 2.4)
        wave(st, CX-40, CY+170, 60, rng, amp=7, color=GREY)
        box(st, CX+130, CY-30, 92, 58, rng, 2.4, AMBER)
        M(st, [(CX+130, CY-30), (CX+62, CY-52)], rng, 1.8, GREY)
        st2, _ = text_strokes("$", CX+158, CY-22, 34, rng, 2.4, AMBER); st += st2
    elif key == "web":           # S17 an MMO for brain tech
        nodes = [(CX + 190 * math.cos(math.radians(a)), CY + 120 * math.sin(math.radians(a)))
                 for a in range(0, 360, 45)] + [(CX, CY)]
        for i, a in enumerate(nodes):
            for b in nodes[i+1:]:
                if math.hypot(a[0]-b[0], a[1]-b[1]) < 260:
                    M(st, [a, b], rng, 1.5, GREY)
        for (x, y) in nodes:
            circ(st, x, y, 11, rng, 2.2, AMBER)
    elif key == "upload":        # S18 upload a piece of your brain
        M(st, arc_pts(CX-120, CY+40, 62, 90, 450, n=22, ry=48), rng, 2.6)
        M(st, arc_pts(CX-60, CY+52, 44, 90, 450, n=18, ry=36), rng, 2.2, GREY)
        arrow(st, CX-90, CY+10, CX-90, CY-110, rng, FLAME)
        box(st, CX+40, CY-130, 200, 46, rng, 2.6)
        arrow(st, CX+190, CY-84, CX+120, CY-16, rng, AMBER)
        M(st, [(CX+96, CY+6), (CX+116, CY+28), (CX+152, CY-22)], rng, 2.8, AMBER)
    elif key == "dotsline":      # S19 donate a millimeter
        for i in range(12):
            x = CX - 220 + i * 40
            circ(st, x, CY-60, 5, rng, 1.8, GREY)
            M(st, [(x, CY-52), (x, CY-6)], rng, 1.8, GREY)
        M(st, [(CX-230, CY), (CX+230, CY)], rng, 3.2, AMBER)
        for i in range(12):
            x = CX - 220 + i * 40
            M(st, [(x-9, CY), (x+9, CY)], rng, 3.0, FLAME)
    elif key == "scatter":       # S20 map the mind by coordinates
        M(st, [(CX-230, CY+130), (CX+230, CY+130)], rng, 2.4)
        M(st, [(CX-230, CY+130), (CX-230, CY-140)], rng, 2.4)
        rng2 = random.Random(45220)
        for i in range(16):
            x = CX-200 + rng2.random() * 400; y = CY-110 + rng2.random() * 210
            circ(st, x, y, 5, rng, 1.8, GREY)
        circ(st, CX+60, CY-30, 15, rng, 2.8, FLAME)
        M(st, [(CX+60, CY+130), (CX+60, CY-45)], rng, 1.6, AMBER)
        M(st, [(CX-230, CY-30), (CX+45, CY-30)], rng, 1.6, AMBER)
    elif key == "eye":           # S21 aphantasia — imagination prosthetic
        M(st, arc_pts(CX, CY, 170, 0, 180, n=22, ry=80), rng, 2.8)
        M(st, arc_pts(CX, CY, 170, 180, 360, n=22, ry=80), rng, 2.8)
        circ(st, CX, CY, 52, rng, 2.6)
        M(st, [(CX, CY-26), (CX, CY+18)], rng, 2.4, FLAME)
        M(st, arc_pts(CX, CY+4, 12, 180, 360, n=10, ry=16), rng, 2.2, FLAME)
        for dx, dy in [(-18, -34), (18, -34), (-24, 8), (24, 8)]:
            M(st, [(CX+dx*0.5, CY+dy*0.5), (CX+dx, CY+dy)], rng, 1.8, AMBER)
    elif key == "dedup":         # S22 the brain deduplicates
        circ(st, CX-150, CY, 55, rng, 2.6)
        circ(st, CX-30, CY, 55, rng, 2.6, GREY)
        arrow(st, CX+50, CY, CX+140, CY, rng)
        circ(st, CX+200, CY, 55, rng, 3.0, AMBER)
        M(st, [(CX+168, CY), (CX+232, CY)], rng, 2.2, AMBER)
    elif key == "spark":         # S23 the COBOL spark
        for i, dx in enumerate([-170, -60, 50]):
            box(st, CX+dx, CY-40, 90, 120, rng, 2.2, GREY)
            for r in range(3):
                for c in range(4):
                    circ(st, CX+dx+16+c*20, CY-16+r*30, 3, rng, 1.4, GREY)
        star(st, CX+10, CY-110, 30, rng, FLAME)
        star(st, CX-60, CY-140, 16, rng, AMBER)
        star(st, CX+90, CY-130, 13, rng, AMBER)
    elif key == "tag":           # S24 an IP address for text
        box(st, CX-170, CY-70, 300, 140, rng, 2.8)
        circ(st, CX-120, CY, 17, rng, 2.6)
        for i in range(3):
            for j in range(3):
                circ(st, CX-40+i*62, CY-38+j*38, 6, rng, 1.8, AMBER)
        M(st, [(CX+130, CY-70), (CX+190, CY), (CX+130, CY+70)], rng, 2.6)
    elif key == "wikibook":      # S25 Wikipedia, hashed into phext
        M(st, [(CX, CY-110), (CX, CY+110)], rng, 2.8)
        M(st, [(CX-190, CY-90), (CX, CY-110), (CX, CY+110), (CX-190, CY+90)], rng, 2.6)
        M(st, [(CX+190, CY-90), (CX, CY-110), (CX, CY+110), (CX+190, CY+90)], rng, 2.6)
        for i in range(3):
            wave(st, CX-168, CY-52+i*48, 130, rng, amp=5)
            for j in range(3):
                box(st, CX+34+j*48, CY-66+i*48, 34, 30, rng, 2.0, AMBER)
    elif key == "helix":         # S26 quines, software DNA
        pts1 = [(CX-200 + 400 * i/40, CY + 78 * math.sin(i/40 * math.pi * 4)) for i in range(41)]
        pts2 = [(CX-200 + 400 * i/40, CY - 78 * math.sin(i/40 * math.pi * 4)) for i in range(41)]
        M(st, pts1, rng, 2.6); M(st, pts2, rng, 2.6, GREY)
        for i in range(1, 8):
            x = CX-200 + 400 * i/8
            y = 78 * math.sin(i/8 * math.pi * 4)
            M(st, [(x, CY+y), (x, CY-y)], rng, 1.8, AMBER)
    elif key == "sprout":        # S27 archive and living document are one
        for i in range(4):
            box(st, CX-140+i*14, CY-90+i*10, 240-i*28, 170-i*16, rng, 2.0, GREY)
        M(st, [(CX, CY+90), (CX, CY-30)], rng, 3.0)
        M(st, arc_pts(CX-26, CY-52, 30, 200, 340, n=12, ry=16), rng, 2.6, AMBER)
        M(st, arc_pts(CX+26, CY-66, 30, 200, 340, n=12, ry=16), rng, 2.6, AMBER)
        M(st, [(CX, CY-30), (CX-26, CY-52)], rng, 2.4)
        M(st, [(CX, CY-44), (CX+26, CY-66)], rng, 2.4)
    elif key == "crops":         # S28 farming software
        M(st, [(CX-230, CY+110), (CX+230, CY+110)], rng, 2.8)
        for r in range(3):
            y = CY + 60 - r * 62
            M(st, [(CX-230, y+38), (CX+230, y+38)], rng, 1.8, GREY)
            for i in range(6):
                x = CX - 190 + i * 76 + r * 20
                M(st, [(x, y+38), (x, y)], rng, 2.2)
                circ(st, x, y-12, 11, rng, 2.2, AMBER if r == 2 else INK)
    elif key == "bubble":        # S29 teach the LLM to think in phext
        M(st, arc_pts(CX-30, CY-20, 150, 0, 360, n=30, ry=105), rng, 2.8)
        M(st, [(CX-110, CY+62), (CX-140, CY+118), (CX-52, CY+76)], rng, 2.6)
        for gx in range(3):
            for gy in range(3):
                box(st, CX-95+gx*58, CY-72+gy*52, 40, 36, rng, 1.9, AMBER)
    elif key == "field":         # S30 a billion micro-experts
        rng2 = random.Random(45230)
        pts = [(CX-220 + rng2.random()*440, CY-120 + rng2.random()*240) for _ in range(42)]
        for (x, y) in pts:
            circ(st, x, y, 3.5, rng, 1.6, GREY)
        path = [pts[3], pts[11], pts[19], pts[27], pts[36]]
        for a, b in zip(path, path[1:]):
            M(st, [a, b], rng, 2.4, FLAME)
        for (x, y) in path:
            circ(st, x, y, 9, rng, 2.4, AMBER)
    elif key == "gridkey":       # S31 SQ, named on air
        for gx in range(5):
            for gy in range(4):
                box(st, CX-190+gx*76, CY-100+gy*56, 58, 40, rng, 2.0, GREY)
        box(st, CX-38, CY-44, 58, 40, rng, 3.4, FLAME)
        circ(st, CX+150, CY+120, 26, rng, 2.6, AMBER)
        M(st, [(CX+132, CY+102), (CX+20, CY-24)], rng, 2.0, AMBER)
    elif key == "curve":         # S32 two to five years to the singularity
        pts = [(CX-220 + 440 * i/40, CY+120 - 235 * (math.exp(2.6 * i/40) - 1) / (math.exp(2.6) - 1)) for i in range(41)]
        M(st, pts, rng, 3.0, FLAME)
        M(st, [(CX-220, CY+120), (CX+230, CY+120)], rng, 2.2)
        M(st, [(CX-220, CY+120), (CX-220, CY-130)], rng, 2.2)
        star(st, CX+215, CY-118, 22, rng, AMBER)
    elif key == "clones":        # S33 a company of virtual humans
        def figure(x, y, s, color, wdt):
            circ(st, x, y-34*s, 13*s, rng, wdt, color)
            M(st, [(x, y-21*s), (x, y+16*s)], rng, wdt, color)
            M(st, [(x-16*s, y-6*s), (x+16*s, y-6*s)], rng, wdt, color)
            M(st, [(x, y+16*s), (x-13*s, y+44*s)], rng, wdt, color)
            M(st, [(x, y+16*s), (x+13*s, y+44*s)], rng, wdt, color)
        figure(CX-190, CY, 1.15, INK, 2.8)
        for i in range(4):
            figure(CX-40 + i*80, CY+6, 0.92, GREY, 2.2)
    elif key == "mirror":        # S34 the episode's own GPT
        box(st, CX-190, CY-110, 150, 220, rng, 2.8)
        M(st, arc_pts(CX-115, CY-10, 52, 0, 360, n=24, ry=40), rng, 2.2, GREY)
        box(st, CX+60, CY-110, 150, 220, rng, 2.8, AMBER)
        M(st, arc_pts(CX+135, CY-10, 52, 0, 360, n=24, ry=40), rng, 2.2, AMBER)
        arrow(st, CX-30, CY-60, CX+50, CY-60, rng, FLAME)
        arrow(st, CX+50, CY+50, CX-30, CY+50, rng, FLAME)
    return st

# seed table: (start_s, label, motif) — timestamps from SEED-DISSECTION.md
SEEDS = [
    (87,   "S1 BCI is software", "head"),
    (119,  "S2 bandwidth", "funnel"),
    (195,  "S3 phext", "nested"),
    (322,  "S4 dimensions", "cube"),
    (417,  "S5 editable tar", "tarbox"),
    (497,  "S6 a break splits", "fork"),
    (592,  "S7 dead reckoning", "path"),
    (628,  "S8 planet scale text", "globe"),
    (755,  "S9 20W to a gigawatt", "sun"),
    (853,  "S10 phext for C", "gear"),
    (957,  "S11 kill workarounds", "files"),
    (1050, "S12 the AI builds the OS", "window"),
    (1150, "S13 SQ and Knuth", "bookdb"),
    (1186, "S14 time travel state", "spiralclock"),
    (1235, "S15 self healing", "mend"),
    (1314, "S16 bloat is sales", "balloon"),
    (1459, "S17 an MMO for brains", "web"),
    (1557, "S18 upload choose merge", "upload"),
    (1645, "S19 donate a millimeter", "dotsline"),
    (1709, "S20 mind by coordinates", "scatter"),
    (1752, "S21 imagination prosthetic", "eye"),
    (1898, "S22 brain deduplicates", "dedup"),
    (1992, "S23 the COBOL spark", "spark"),
    (2079, "S24 an IP for text", "tag"),
    (2262, "S25 Wikipedia in phext", "wikibook"),
    (2342, "S26 quines and DNA", "helix"),
    (2555, "S27 archive is living", "sprout"),
    (2780, "S28 software agriculture", "crops"),
    (2871, "S29 teach the LLM phext", "bubble"),
    (2930, "S30 billion micro experts", "field"),
    (3027, "S31 SQ", "gridkey"),
    (3090, "S32 two to five years", "curve"),
    (3155, "S33 company of clones", "clones"),
    (3220, "S34 the episodes own GPT", "mirror"),
]
WEB_T = 3252.0   # closing web page start

# ------------------------------------------------------- margin doodles
def margin_doodle(kind, x, y, rng):
    st = []
    if kind == 0: star(st, x, y, 13, rng)
    elif kind == 1: wave(st, x-34, y, 68, rng, amp=7)
    elif kind == 2: spiral(st, x, y, 3, 17, rng)
    elif kind == 3:  # fish
        M(st, arc_pts(x, y, 20, 0, 360, n=16, ry=11), rng, 2.0)
        M(st, [(x+18, y), (x+34, y-10), (x+34, y+10), (x+18, y)], rng, 2.0)
        circ(st, x-8, y-3, 2.4, rng, 2.0, FLAME)
    elif kind == 4:  # crescent — session 3's restored stroke, kept
        M(st, arc_pts(x, y, 17, 200, 520, n=14), rng, 2.2)
        M(st, arc_pts(x+7, y, 13.5, 71.8, 288.2, n=16), rng, 2.2)
    elif kind == 5:  # lantern, the repertoire
        M(st, [(x-9, y+16), (x+9, y+16)], rng, 2.2)
        M(st, [(x, y+16), (x, y-8)], rng, 2.2)
        box(st, x-10, y-8, 20, 16, rng, 2.0)
        circ(st, x, y, 4, rng, 2.0, FLAME)
    return st

MARGIN_SPOTS = [(92, 632), (1186, 632), (1186, 352), (640, 652), (92, 352)]

# ------------------------------------------------------- build the pages
pages = []   # {start, end, strokes, motif_end, name}
# title page: the warm open, episode 0 -> S1
rng0 = random.Random(SEED)
tp = []
lab, _ = text_strokes("Crazy Wisdom 452", 350, 150, 64, rng0); tp += lab
lab, _ = text_strokes("text as interface", 372, 250, 44, rng0, color=GREY); tp += lab
schedule(tp, 1.0, 14.0, speed=2400.0)
lan = []
lan += margin_doodle(5, 640, 470, rng0)
schedule(lan, 16.0, 22.0)
tp += lan
pages.append({"start": 0.0, "end": float(SEEDS[0][0]), "strokes": tp,
              "motif_end": 22.0, "name": "TITLE"})

for k, (t0, label, key) in enumerate(SEEDS):
    rng = random.Random(SEED + 100 + k)
    t_next = float(SEEDS[k+1][0]) if k+1 < len(SEEDS) else WEB_T
    draw_end = min(t0 + 32.0, t_next - 2.0)
    st = []
    lab, _ = text_strokes(label, 64, 46, 38, rng); st += lab
    schedule(lab, t0 + 0.4, t0 + 5.4, speed=2400.0)
    mo = motif(key, rng); st += mo
    schedule(mo, t0 + 6.0, draw_end)
    mt = draw_end + 2.0; mi = 0
    while mt + 6.0 < t_next - 1.0:
        md = margin_doodle(mi % 6, *MARGIN_SPOTS[mi % len(MARGIN_SPOTS)], rng)
        st += md; schedule(md, mt, mt + 6.0)
        mt += 11.0; mi += 1
    pages.append({"start": float(t0), "end": t_next, "strokes": st,
                  "motif_end": draw_end, "name": f"S{k+1:02d}"})

# closing web page: every idea, connected
rngw = random.Random(SEED + 999)
web = []
lab, _ = text_strokes("every idea, connected", 64, 46, 38, rngw); web += lab
schedule(lab, WEB_T + 0.4, WEB_T + 6.4, speed=2400.0)
nodes = []
for k in range(34):
    a = math.radians(k / 34 * 360 - 90)
    nodes.append((640 + 440 * math.cos(a), 400 + 215 * math.sin(a)))
fib = []
for k in range(34):
    fib.append((k, (k+1) % 34))
for a, b in [(2, 24), (2, 30), (16, 29), (4, 26), (0, 16), (20, 2), (24, 30), (6, 30)]:
    fib.append((a, b))
webstrokes = []
for (a, b) in fib:
    M(webstrokes, [nodes[a], nodes[b]], rngw, 1.5, GREY)
for k, (x, y) in enumerate(nodes):
    circ(webstrokes, x, y, 10, rngw, 2.2, AMBER)
    num, _ = text_strokes(str(k+1), x + 15, y - 9, 17, rngw, width=1.8, color=INK)
    webstrokes += num
web += webstrokes
schedule(webstrokes, WEB_T + 7.0, 3300.0)
pages.append({"start": WEB_T, "end": EP_END, "strokes": web,
              "motif_end": 3300.0, "name": "WEB"})
pages.sort(key=lambda p: p["start"])

# ------------------------------------------------------- render
S = lambda v: v * SS
canvas = Image.new("RGB", (W * SS, H * SS), WHITE)
cd = ImageDraw.Draw(canvas)

def draw_segment(s, d_from, d_to):
    if d_to <= d_from: return
    p_from, p_to = s.point_at(d_from), s.point_at(d_to)
    cd.line([S(p_from[0]), S(p_from[1]), S(p_to[0]), S(p_to[1])],
            fill=s.color, width=max(1, int(s.width * SS)))
    for p in (p_from, p_to):
        r = s.width * SS / 2
        cd.ellipse([S(p[0]) - r, S(p[1]) - r, S(p[0]) + r, S(p[1]) + r], fill=s.color)

n_frames = int(FPS * EP_END)
render_ms = []
concat = []            # (filename, frames_covered)
cur_file = None; cur_count = 0
page_idx = -1
exported = {}
first_page_wall = None
wall0 = time.time()

for f in range(n_frames):
    t = f / FPS
    # active page
    pi = page_idx
    while pi + 1 < len(pages) and pages[pi + 1]["start"] <= t:
        pi += 1
    page_changed = pi != page_idx
    if page_changed:
        page_idx = pi
        canvas = Image.new("RGB", (W * SS, H * SS), WHITE)
        cd = ImageDraw.Draw(canvas)
        for s in pages[pi]["strokes"]:
            s.drawn = 0.0
    page = pages[page_idx]
    progress = page_changed
    pen = None
    for s in page["strokes"]:
        if s.t0 is None or t < s.t0: continue
        frac = 1.0 if t >= s.t1 else (t - s.t0) / (s.t1 - s.t0)
        target = frac * s.total
        if target > s.drawn + 1e-9:
            progress = True
            d = s.drawn
            while d < target:
                nd = min(d + 6.0, target)
                draw_segment(s, d, nd); d = nd
            s.drawn = target
        if s.t0 <= t < s.t1:
            pen = s.point_at(target)
    # page export at motif completion (clean canvas, no pen overlay)
    if page["name"] not in exported and t >= page["motif_end"]:
        out = canvas.resize((W, H), Image.LANCZOS)
        out.save(os.path.join(PAGES, f"page-{page['name']}.png"))
        exported[page["name"]] = time.time() - wall0
        if page["name"] == "S01" and first_page_wall is None:
            first_page_wall = exported[page["name"]]
    if progress:
        rt0 = time.time()
        frame = canvas.copy()
        if pen is not None:
            fd = ImageDraw.Draw(frame, "RGBA")
            fd.polygon([(S(pen[0]), S(pen[1] - 11)), (S(pen[0] + 8), S(pen[1])),
                        (S(pen[0]), S(pen[1] + 11)), (S(pen[0] - 8), S(pen[1]))], fill=INK)
        frame = frame.resize((W, H), Image.LANCZOS)
        fname = f"f{len(concat):05d}.png"
        frame.save(os.path.join(FRAMES, fname))
        render_ms.append((time.time() - rt0) * 1000.0)
        if cur_file is not None:
            concat.append((cur_file, cur_count))
        cur_file, cur_count = fname, 1
    else:
        cur_count += 1
    if f % 5000 == 0:
        print(f"frame {f}/{n_frames} t={t:.0f}s rendered={len(render_ms)} "
              f"wall={time.time()-wall0:.0f}s", flush=True)

if cur_file is not None:
    concat.append((cur_file, cur_count))
with open(os.path.join(RUN, "concat.txt"), "w") as fh:
    for fname, cnt in concat:
        fh.write(f"file 'frames/{fname}'\n")
        fh.write(f"duration {cnt / FPS:.6f}\n")
    fh.write(f"file 'frames/{concat[-1][0]}'\n")   # concat flush entry

wall = time.time() - wall0
render_ms.sort()
def pct(p): return render_ms[min(len(render_ms)-1, int(p * len(render_ms)))] if render_ms else 0.0
metrics = {
    "episode": 452, "fps": FPS, "episode_runtime_s": EP_END,
    "frames_total": n_frames, "frames_rendered": len(render_ms),
    "hold_frames_reused": n_frames - len(render_ms),
    "render_ms_mean": sum(render_ms) / len(render_ms) if render_ms else 0.0,
    "render_ms_p95": pct(0.95),
    "render_ms_max": render_ms[-1] if render_ms else 0.0,
    "frame_budget_ms": 1000.0 / FPS,
    "frames_within_budget_pct": (100.0 * sum(1 for r in render_ms if r <= 1000.0 / FPS)
                                 / len(render_ms)) if render_ms else 0.0,
    "worst_overrun_ms": max(0.0, (render_ms[-1] if render_ms else 0.0) - 1000.0 / FPS),
    "first_page_wall_s": first_page_wall,
    "title_page_wall_s": exported.get("TITLE"),
    "wall_total_s": wall,
    "pages_exported": len(exported),
    "pages_per_hour": len(exported) / (wall / 3600.0) if wall else 0.0,
    "exported": exported,
}
with open(os.path.join(RUN, "metrics.json"), "w") as fh:
    json.dump(metrics, fh, indent=1)
print(json.dumps(metrics, indent=1))
print("RENDER DONE")
