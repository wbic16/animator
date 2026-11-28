#!/usr/bin/env python3
"""Crazy Wisdom Doodle Practice — Session 1R2 (2026-11-28, EE 1306).

Redo of episode #452 under the world-model doodling method
(PROGRAMME.md amendment EE 1306 + addendum): sentences blended into a
world model, one per topic discovered; every sentence doodled at its
holographic position; symbols within semantic distance combine into a
new doodle in a layer above that obscures them (sticky notes / 3D
printer); combinations may cross layers; focus is always just what is
visible (the top of the stack). Standing rule: #452 is redone on every
method change before the catalogue advances. Does not change
SESSIONS-DONE or catalogue position.

Renderer lineage: Emise line renderer (deterministic seeded strokes,
WHITE ground), SS=1. Latency instrumentation per PROGRAMME.md.
Levers: hold-frame reuse + pre-staged glyph outlines + reduced
supersample (SS 2->1) + warm renderer (single persistent canvas).

Output (run dir): frames/fNNNNN.png (changed frames only), concat.txt,
pages/page-BNN.png snapshots + page-FINAL.png, metrics.json.
Assembly is separate, ranch-side.
"""

import hashlib, json, math, os, random, time
from PIL import Image, ImageDraw

W, H, SS = 1280, 720, 1
FPS = 15
EP_END = 3306.0
WHITE = (255, 255, 255)
INK   = (43, 32, 25)
AMBER = (245, 176, 65)
FLAME = (238, 118, 38)
GREY  = (150, 138, 126)
SEED  = 20261128
COLORS = [INK, AMBER, FLAME, GREY]

RUN = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(RUN, "frames"); os.makedirs(FRAMES, exist_ok=True)
PAGES = os.path.join(RUN, "pages"); os.makedirs(PAGES, exist_ok=True)
FONT_PATH = os.environ.get("CW_FONT", os.path.join(RUN, "Emise.ttf"))
TRANSCRIPT = os.environ.get("CW_TRANSCRIPT", os.path.join(RUN, "transcript.json"))

# ---------------------------------------------------------------- strokes
class Stroke:
    def __init__(self, pts, width=2.2, color=INK):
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

def jittered(pts, rng, jit=1.2, step=7.0):
    out = []
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0]-a[0], b[1]-a[1])
        n = max(2, int(seg / step))
        for i in range(n):
            f = i / n
            out.append((a[0] + (b[0]-a[0]) * f + rng.uniform(-jit, jit),
                        a[1] + (b[1]-a[1]) * f + rng.uniform(-jit, jit)))
    out.append(pts[-1])
    return out

def arc_pts(cx, cy, r, a0, a1, n=14, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1-a0) * i/n)),
             cy + ry * math.sin(math.radians(a0 + (a1-a0) * i/n))) for i in range(n+1)]

def schedule(strokes, t_start, t_end, speed=1500.0):
    if not strokes: return
    durs = [max(s.total / speed, 0.03) for s in strokes]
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

def text_strokes(text, x, y_top, cap_px, rng, width=2.2, color=INK):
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
                    strokes.append(Stroke(jittered(pts, rng, jit=0.6, step=6.0),
                                          width=width, color=color))
        cx += adv * scale
    return strokes

# ------------------------------------------------------- world model (EE 1306)
# Method (PROGRAMME.md amendment EE 1306 + addendum EE ~1307):
# - Sentence stream: the 1,114 timestamped transcript segments.
# - Holographic coordinate: each content word maps to a fixed 128-dim
#   vector (SHA-256 bytes -> [-1,1]); a sentence's coordinate is the
#   component-wise MEAN of its words' vectors (the merge), L2-normalised.
#   Cosine between coordinates is the semantic distance.
# - Projection (fixed, stated): two fixed unit projection vectors
#   P_X, P_Y (themselves word-style hash vectors of "projection-x" /
#   "projection-y"); canvas x = centre + dot(coord, P_X) * X_SCALE,
#   y = centre + dot(coord, P_Y) * Y_SCALE, clamped to margins.
#   Similar sentences land near each other by construction.
# - Topics: greedy clustering in arrival order — a sentence joins the
#   existing topic whose centroid is within TOPIC_COS (cosine >= 0.30),
#   else founds a new topic. One world model per topic: the canvas
#   region where its sentences land; colour is per-topic.
# - Combinations: on arrival, a sentence is checked against the
#   VISIBLE symbols only (top of stack; sentence symbols and combined
#   symbols from ANY layer — cross-layer merging per the addendum).
#   If the nearest visible symbol is within COMB_COS (cosine >= 0.55),
#   a NEW combined doodle is drawn on top: a white-filled sticky note
#   (it obscures what is beneath it by design) carrying the combined
#   context glyph, at the midpoint of its sources. Its sources leave
#   the visible set (obscured); the combined symbol joins it, at
#   layer = max(source layers) + 1, and may itself combine later.
import re
DIM = 128
STOP = set("the a an and or of to in is it its it's you your we our they them he she i me my on at as be are was were for with that this from have has not but so do does can could would should there here what when how all any one two get got go going like just".split())

def word_vec(w):
    h = hashlib.sha256(("w:" + w).encode()).digest()
    raw = []
    for i in range(DIM):
        b = h[(i * 7) % 32] ^ h[(i * 13 + 5) % 32]
        raw.append(b / 127.5 - 1.0)
    n = math.sqrt(sum(x * x for x in raw)) or 1.0
    return [x / n for x in raw]

def sent_vec(text):
    words = [w for w in re.findall(r"[a-z']+", text.lower()) if len(w) >= 3 and w not in STOP]
    if not words:
        words = [w for w in re.findall(r"[a-z']+", text.lower()) if w]
    if not words:
        return None, []
    acc = [0.0] * DIM
    for w in words:
        v = word_vec(w)
        for i in range(DIM):
            acc[i] += v[i]
    acc = [a / len(words) for a in acc]
    n = math.sqrt(sum(x * x for x in acc)) or 1.0
    return [x / n for x in acc], words

def cos(a, b):
    return sum(x * y for x, y in zip(a, b))

P_X = word_vec("projection-x"); P_Y = word_vec("projection-y")
CX0, CY0, X_SCALE, Y_SCALE = 640.0, 410.0, 1500.0, 950.0
def project(v):
    x = CX0 + cos(v, P_X) * X_SCALE
    y = CY0 + cos(v, P_Y) * Y_SCALE
    return (min(1232.0, max(48.0, x)), min(672.0, max(148.0, y)))

TOPIC_COS = 0.30
COMB_COS = 0.55
PALETTE = [INK, AMBER, FLAME, GREY, (90, 120, 60), (70, 90, 160), (150, 60, 110), (40, 130, 130)]

def M(strokes, pts, rng, width=2.2, color=INK):
    strokes.append(Stroke(jittered(pts, rng), width=width, color=color))

def glyph(strokes, cx, cy, r, h, color, rng, width=2.0):
    shape = h % 8
    if shape == 0:
        M(strokes, arc_pts(cx, cy, r, 0, 360, n=16, ry=r * 0.78), rng, width, color)
    elif shape == 1:
        M(strokes, [(cx-r, cy-r*0.7), (cx+r, cy-r*0.7), (cx+r, cy+r*0.7), (cx-r, cy+r*0.7), (cx-r, cy-r*0.7)], rng, width, color)
    elif shape == 2:
        M(strokes, [(cx-r, cy), (cx+r, cy)], rng, width, color)
        M(strokes, [(cx, cy-r*0.8), (cx, cy+r*0.8)], rng, width, color)
    elif shape == 3:
        pts = [(cx - r + 2 * r * k/12, cy + r * 0.45 * math.sin(k / 12 * math.pi * 2)) for k in range(13)]
        M(strokes, pts, rng, width, color)
    elif shape == 4:
        M(strokes, [(cx, cy-r*0.9), (cx+r, cy+r*0.7), (cx-r, cy+r*0.7), (cx, cy-r*0.9)], rng, width, color)
    elif shape == 5:
        pts = []
        for k in range(17):
            f = k / 16; a = f * math.pi * 4; rr = r * (0.15 + 0.85 * f)
            pts.append((cx + rr * math.cos(a), cy + rr * 0.75 * math.sin(a)))
        M(strokes, pts, rng, width, color)
    elif shape == 6:
        M(strokes, [(cx-r*0.85, cy-r*0.65), (cx+r*0.85, cy+r*0.65)], rng, width, color)
        M(strokes, [(cx-r*0.85, cy+r*0.65), (cx+r*0.85, cy-r*0.65)], rng, width, color)
    else:
        M(strokes, arc_pts(cx, cy, r, 200, 520, n=12, ry=r*0.8), rng, width, color)
        M(strokes, arc_pts(cx, cy, r*0.3, 0, 360, n=10, ry=r*0.3), rng, width + 0.4, color)

def sticky_note(strokes, cx, cy, w, hgt, color, rng):
    """White-filled note: thick white strokes obscure beneath, then border."""
    rows = int(hgt / 6)
    for k in range(rows + 1):
        yy = cy - hgt/2 + k * 6
        strokes.append(Stroke([(cx - w/2, yy), (cx + w/2, yy)], width=6.5, color=WHITE))
    M(strokes, [(cx-w/2, cy-hgt/2), (cx+w/2, cy-hgt/2), (cx+w/2, cy+hgt/2),
                (cx-w/2, cy+hgt/2), (cx-w/2, cy-hgt/2)], rng, 2.4, color)

SEED_TIMES = [87,119,195,322,417,497,592,628,755,853,957,1050,1150,1186,
              1235,1314,1459,1557,1645,1709,1752,1898,1992,2079,2262,2342,
              2555,2780,2871,2930,3027,3090,3155,3220]

# ------------------------------------------------------- build strokes
with open(TRANSCRIPT) as fh:
    segments = json.load(fh)["segments"]
assert len(segments) == 1114, len(segments)

all_strokes = []
rng0 = random.Random(SEED)
hdr = text_strokes("Crazy Wisdom 452 — world model", 40, 26, 40, rng0)
schedule(hdr, 0.2, 4.0, speed=2400.0); all_strokes += hdr
sub = text_strokes("sentences at holographic positions — Session 1R2", 40, 76, 24, rng0, color=GREY)
schedule(sub, 4.2, 7.0, speed=2400.0); all_strokes += sub

topics = []          # {centroid, count}
visible = []         # {vec, x, y, layer, topic}
combinations = 0
max_layer = 0
topic_of = []

for i, seg in enumerate(segments):
    v, words = sent_vec(seg["text"])
    if v is None:
        topic_of.append(-1); continue
    # topic discovery
    best_t, best_c = -1, -2.0
    for ti, tp in enumerate(topics):
        c = cos(v, tp["centroid"])
        if c > best_c: best_c, best_t = c, ti
    if best_t >= 0 and best_c >= TOPIC_COS:
        tp = topics[best_t]
        n = tp["count"]
        tp["centroid"] = [(tp["centroid"][k] * n + v[k]) / (n + 1) for k in range(DIM)]
        nn = math.sqrt(sum(x * x for x in tp["centroid"])) or 1.0
        tp["centroid"] = [x / nn for x in tp["centroid"]]
        tp["count"] = n + 1
        tid = best_t
    else:
        topics.append({"centroid": v[:], "count": 1}); tid = len(topics) - 1
    topic_of.append(tid)
    color = PALETTE[tid % len(PALETTE)]
    x, y = project(v)
    h = int(hashlib.sha256(seg["text"].encode()).hexdigest()[:8], 16)
    rng = random.Random(SEED + 9000 + i)
    st = []
    glyph(st, x, y, 7.0, h, color, rng)
    t0 = float(seg["start"]); dur = float(seg["end"]) - t0
    t1 = t0 + min(0.8, max(0.2, dur * 0.5))
    if t1 >= EP_END: t1 = EP_END - 0.1
    schedule(st, t0, t1); all_strokes += st
    sym = {"vec": v, "x": x, "y": y, "layer": 0, "topic": tid}
    # combination check against VISIBLE symbols only (any layer)
    best_s, best_sc = None, -2.0
    for s in visible:
        c = cos(v, s["vec"])
        if c > best_sc: best_sc, best_s = c, s
    if best_s is not None and best_sc >= COMB_COS:
        cv = [(v[k] + best_s["vec"][k]) for k in range(DIM)]
        nn = math.sqrt(sum(z * z for z in cv)) or 1.0
        cv = [z / nn for z in cv]
        mx, my = (x + best_s["x"]) / 2, (y + best_s["y"]) / 2
        layer = max(sym["layer"], best_s["layer"]) + 1
        max_layer = max(max_layer, layer)
        ch = int(hashlib.sha256(("comb:" + seg["text"]).encode()).hexdigest()[:8], 16)
        cst = []
        sticky_note(cst, mx, my, 74.0, 52.0, color, rng)
        glyph(cst, mx, my, 13.0, ch, color, rng, width=2.4)
        ct0 = min(t0 + 0.1, EP_END - 0.3); ct1 = min(ct0 + 0.5, EP_END - 0.1)
        schedule(cst, ct0, max(ct1, ct0 + 0.05)); all_strokes += cst
        visible.remove(best_s)
        visible.append({"vec": cv, "x": mx, "y": my, "layer": layer, "topic": tid})
        combinations += 1
    else:
        visible.append(sym)

all_strokes.sort(key=lambda s: s.t0)
snapshots = [(float(t), f"B{k+1:02d}") for k, t in enumerate(SEED_TIMES)]
snapshots.append((EP_END - 0.1, "FINAL"))

# ------------------------------------------------------- render
canvas = Image.new("RGB", (W, H), WHITE)
cd = ImageDraw.Draw(canvas)

def draw_segment(s, d_from, d_to):
    if d_to <= d_from: return
    p_from, p_to = s.point_at(d_from), s.point_at(d_to)
    cd.line([p_from[0], p_from[1], p_to[0], p_to[1]], fill=s.color,
            width=max(1, int(s.width)))
    for p in (p_from, p_to):
        r = s.width / 2
        cd.ellipse([p[0]-r, p[1]-r, p[0]+r, p[1]+r], fill=s.color)

n_frames = int(FPS * EP_END)
render_ms = []
concat = []
cur_file = None; cur_count = 0
exported = {}
first_page_wall = None
wall0 = time.time()
ptr = 0
active = []
snap_i = 0

for f in range(n_frames):
    t = f / FPS
    while ptr < len(all_strokes) and all_strokes[ptr].t0 <= t:
        active.append(all_strokes[ptr]); ptr += 1
    progress = (f == 0)
    pen = None
    still = []
    for s in active:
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
            pen = s.point_at(target); still.append(s)
        elif t < s.t1:
            still.append(s)
    active = still
    while snap_i < len(snapshots) and t >= snapshots[snap_i][0]:
        name = snapshots[snap_i][1]
        canvas.copy().save(os.path.join(PAGES, f"page-{name}.png"))
        exported[name] = time.time() - wall0
        if name == "B01" and first_page_wall is None:
            first_page_wall = exported[name]
        snap_i += 1
    if progress:
        rt0 = time.time()
        frame = canvas.copy()
        if pen is not None:
            fd = ImageDraw.Draw(frame, "RGBA")
            fd.polygon([(pen[0], pen[1]-11), (pen[0]+8, pen[1]),
                        (pen[0], pen[1]+11), (pen[0]-8, pen[1])], fill=INK)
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
              f"snaps={len(exported)} wall={time.time()-wall0:.0f}s", flush=True)

if cur_file is not None:
    concat.append((cur_file, cur_count))
with open(os.path.join(RUN, "concat.txt"), "w") as fh:
    for fname, cnt in concat:
        fh.write(f"file 'frames/{fname}'\n")
        fh.write(f"duration {cnt / FPS:.6f}\n")
    fh.write(f"file 'frames/{concat[-1][0]}'\n")

wall = time.time() - wall0
render_ms.sort()
def pct(p): return render_ms[min(len(render_ms)-1, int(p * len(render_ms)))] if render_ms else 0.0
metrics = {
    "episode": 452, "session": "1R2", "fps": FPS, "episode_runtime_s": EP_END,
    "segments_answered": len(segments),
    "sentences_per_episode_minute": len(segments) / (EP_END / 60.0),
    "topics_discovered": len(topics),
    "topic_sizes": sorted([tp["count"] for tp in topics], reverse=True),
    "topic_threshold_cosine": TOPIC_COS,
    "combination_threshold_cosine": COMB_COS,
    "combinations_formed": combinations,
    "max_layer": max_layer,
    "visible_at_end": len(visible),
    "projection": "x=640+cos(coord,P_X)*1500, y=410+cos(coord,P_Y)*950, clamped to [48,1232]x[148,672]; coord = L2-normalised mean of 128-dim SHA-256 word vectors",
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
    "title_page_wall_s": None,
    "wall_total_s": wall,
    "pages_exported": len(exported),
    "pages_per_hour": len(exported) / (wall / 3600.0) if wall else 0.0,
    "exported": exported,
}
with open(os.path.join(RUN, "metrics.json"), "w") as fh:
    json.dump(metrics, fh, indent=1)
print(json.dumps(metrics, indent=1))
print("RENDER DONE")
