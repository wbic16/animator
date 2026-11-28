#!/usr/bin/env python3
"""Crazy Wisdom Doodle Practice — Session 1R3 (2026-11-28, EE 1311-1312).

Redo of episode #452 under the current method (PROGRAMME.md):
- EE 1306 world model + addendum: sentences at holographic positions,
  topics discovered, combinations within semantic distance print new
  doodles with combined context; merges may cross layers; focus is
  always just what's visible.
- EE 1311 layer growth: early layers transparent and overlapping;
  higher layers form higher-level structures, obscure more, and grow
  larger with complexity. Laws implemented here (stated in metrics):
    alpha(L) = min(1, 0.38 + 0.13*L)         (opacity earned by depth)
    size(L)  = 1 + 0.30*L                    (glyph/note scale by layer)
    structures: L1-2 sticky note; L3-4 framed note (double border +
    corner brackets); L>=5 panel architecture (framed panel, header
    row of context glyphs, faint connectors to source positions).
- EE 1312 prepass regions + multiversal phext mapping + pages per
  region: a prepass analyzer finds the stream's natural semantic
  regions (windowed centroid drift, W=48 sentences, smoothed;
  boundaries at drift peaks with prominence >= 0.08 over +-60
  sentences, min separation 40 sentences, max region 620 s). Each
  region is mapped with multiversal phext — its coordinate is the
  Singular atlas merge (task_coordinate machinery: distinct words,
  component-wise average of atlas positions, round half up) of the
  region's words — and drawn on its OWN page (own canvas), its world
  model accumulating there. The video moves region to region.
- EE 1312 audio layer: metrics export combination timestamps and
  per-0.1s stroke-activity bins (pencil vs marker) for the audio
  builder (build_audio_01r3.py); assembly muxes the original episode
  audio + generated drawing noise + sticky-note effects.
- EE 1315 style rule: when bold text is needed, use a thick marker
  pen — region titles and the montage title are drawn as single heavy
  marker strokes (width 4.6 / 4.2, kind=marker), never doubled or
  outlined pencil. Because the audio layer keys its noise to stroke
  kind, those bold passages sound in marker grain automatically.
- EE 1316 captions: nodes that get large enough get captions. A
  combined symbol at layer >= 3 (drawn width >= ~118 px under the
  size law) receives a caption — a pencil text label naming its
  combined context (the sources' shared words first), set beneath
  the node (above it when the page edge crowds it). Captions are the
  top surface's legibility mechanism: read together, they should
  tell what the discussion is about.

Renderer lineage: Emise line renderer (deterministic seeded strokes,
WHITE ground), SS=1. Levers: hold-frame reuse + pre-staged glyph
outlines + warm renderer (persistent per-region canvases).

Output (run dir): frames/fNNNNN.png (changed frames only), concat.txt,
pages/page-RNN.png per region + page-FINAL.png (whole-episode montage
surface), metrics.json, model.json, and cw452-session-01r3.phext —
the world model as a phext (index scroll at the episode's fabric
coordinate 1.25.1/1.1.452/1.1.1; one scroll per region at the region's
multiversal phext coordinate, carrying its sentences, topics,
combinations, layers and captions). Assembly is separate, ranch-side.
"""

import hashlib, json, math, os, random, re, sys, time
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

RUN = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(RUN, "frames"); os.makedirs(FRAMES, exist_ok=True)
PAGES = os.path.join(RUN, "pages"); os.makedirs(PAGES, exist_ok=True)
FONT_PATH = os.environ.get("CW_FONT", os.path.join(RUN, "Emise.ttf"))
TRANSCRIPT = os.environ.get("CW_TRANSCRIPT", os.path.join(RUN, "transcript.json"))
ATLAS_PATH = os.environ.get("CW_ATLAS", os.path.join(RUN, "atlas.tsv"))

# ---------------------------------------------------------------- strokes
class Stroke:
    def __init__(self, pts, width=2.2, color=INK, alpha=1.0, kind="pencil", region=0):
        self.pts = pts; self.width = width; self.color = color
        self.alpha = alpha; self.kind = kind; self.region = region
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
        for i in range(1, 9):
            t = i / 9; mt = 1 - t
            self.cur.append((mt*mt*p0[0] + 2*mt*t*p1[0] + t*t*p2[0],
                             mt*mt*p1[1] + 2*mt*t*p2[1] + t*t*p2[1]))
    def _closePath(self):
        if self.cur and self.cur[-1] != self.cur[0]: self.cur.append(self.cur[0])
        if self.cur: self.contours.append(self.cur)
        self.cur = None
    def _endPath(self):
        if self.cur: self.contours.append(self.cur)
        self.cur = None

_tt = TTFont(FONT_PATH); _gs = _tt.getGlyphSet(); _cmap = _tt.getBestCmap()
_hmtx = _tt["hmtx"]; _upem = _tt["head"].unitsPerEm

def text_strokes(text, x, y_top, cap_px, rng, width=2.2, color=INK,
                 alpha=1.0, kind="pencil", region=0):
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
                                          width=width, color=color, alpha=alpha,
                                          kind=kind, region=region))
        cx += adv * scale
    return strokes

def text_width(text, cap_px):
    scale = cap_px / _upem; w = 0.0
    for c in text:
        if c == " " or ord(c) not in _cmap:
            w += _hmtx[_cmap[ord("n")]][0] * scale
        else:
            w += _hmtx[_cmap[ord(c)]][0] * scale
    return w

# ------------------------------------------------------- world model vectors (as 1R2)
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

def mean_vec(vs):
    acc = [0.0] * DIM
    for v in vs:
        for i in range(DIM):
            acc[i] += v[i]
    n = math.sqrt(sum(x * x for x in acc)) or 1.0
    return [x / n for x in acc]

P_X = word_vec("projection-x"); P_Y = word_vec("projection-y")
CX0, CY0, X_SCALE, Y_SCALE = 640.0, 410.0, 1500.0, 950.0
def project(v):
    x = CX0 + cos(v, P_X) * X_SCALE
    y = CY0 + cos(v, P_Y) * Y_SCALE
    return (min(1232.0, max(48.0, x)), min(672.0, max(148.0, y)))

TOPIC_COS = 0.30
COMB_COS = 0.55
PALETTE = [INK, AMBER, FLAME, GREY, (90, 120, 60), (70, 90, 160), (150, 60, 110), (40, 130, 130)]

# ------------------------------------------------------- multiversal phext mapping
# The Singular atlas merge (task_coordinate.py machinery): a word's
# position is its atlas.tsv coordinate (CYOA-placed, at-home, or the
# far corner 9.9.9/9.9.9/9.9.9 when absent); a text's coordinate is the
# component-wise average over its DISTINCT words, rounded half up,
# never below 1.
WORD_RE = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*")
FAR = (9,) * 9

def load_atlas(path):
    atlas = {}
    with open(path, encoding="utf-8") as fh:
        header = fh.readline()
        assert header.startswith("word\t"), header
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 6:
                continue
            word, coord, _a, _b, placement, _c = parts
            atlas[word] = (tuple(int(p) for p in coord.replace("/", ".").split(".")), placement)
    return atlas

def round_half_up(total, n):
    return max(1, (2 * total + n) // (2 * n))

def merge_coordinate(texts, atlas):
    distinct = list(dict.fromkeys(w.lower() for t in texts for w in WORD_RE.findall(t)))
    totals = [0] * 9
    n_cyoa = n_home = n_far = 0
    for word in distinct:
        entry = atlas.get(word)
        if entry is None:
            coord, placement = FAR, "far"
        else:
            coord, placement = entry
        if placement == "cyoa": n_cyoa += 1
        elif placement == "home": n_home += 1
        else: n_far += 1
        for k in range(9):
            totals[k] += coord[k]
    n = len(distinct)
    merged = tuple(round_half_up(totals[k], n) for k in range(9))
    return merged, {"distinct_words": n, "cyoa": n_cyoa, "home": n_home, "far": n_far}

def fmt_coord(c):
    return f"{c[0]}.{c[1]}.{c[2]}/{c[3]}.{c[4]}.{c[5]}/{c[6]}.{c[7]}.{c[8]}"

# ------------------------------------------------------- prepass: natural semantic regions
PRE_W = 48            # window, sentences
PRE_PROM = 0.08       # drift-peak prominence over +-60 sentences
PRE_MIN_SEP = 40      # min sentences between boundaries
PRE_MAX_LEN = 620.0   # max region length, seconds

def prepass_regions(segments, vecs):
    N = len(vecs)
    drift = [0.0] * N
    for i in range(PRE_W, N - PRE_W):
        drift[i] = 1.0 - cos(mean_vec(vecs[i-PRE_W:i]), mean_vec(vecs[i:i+PRE_W]))
    sm = [sum(drift[max(0, i-2):i+3]) / len(drift[max(0, i-2):i+3]) for i in range(N)]
    cand = []
    for i in range(PRE_W, N - PRE_W):
        if sm[i] >= sm[i-1] and sm[i] >= sm[i+1]:
            lo = min(sm[max(PRE_W, i-60):i+1])
            hi = min(sm[i:min(N - PRE_W, i+61)])
            if sm[i] - max(lo, hi) >= PRE_PROM:
                cand.append((sm[i], i))
    cand.sort(reverse=True)
    bounds = []
    for val, i in cand:
        if all(abs(i - b) >= PRE_MIN_SEP for b in bounds):
            bounds.append(i)
    edges = sorted(set([0] + bounds + [N]))
    changed = True
    while changed:
        changed = False
        edges = sorted(set(edges))
        for k in range(len(edges) - 1):
            a, b = edges[k], edges[k+1]
            if segments[b-1]["end"] - segments[a]["start"] > PRE_MAX_LEN and b - a > 2 * PRE_MIN_SEP:
                j = max(range(a + PRE_MIN_SEP, b - PRE_MIN_SEP), key=lambda t: sm[t])
                edges.append(j); changed = True; break
    edges = sorted(set(edges))
    regions = []
    for k in range(len(edges) - 1):
        a, b = edges[k], edges[k+1]
        regions.append({
            "index": k, "seg_a": a, "seg_b": b,
            "t_start": float(segments[a]["start"]), "t_end": float(segments[b-1]["end"]),
            "peak_drift_close": (max(sm[a:b]) if b > a else 0.0) if k < len(edges) - 2 else None,
            "drift_at_open": sm[a] if a > 0 else None,
        })
    return regions, sm

# ------------------------------------------------------- layer growth laws (EE 1311)
def alpha_of(layer):
    return min(1.0, 0.38 + 0.13 * layer)

def size_of(layer):
    return 1.0 + 0.30 * layer

def M(strokes, pts, rng, width=2.2, color=INK, alpha=1.0, kind="pencil", region=0):
    strokes.append(Stroke(jittered(pts, rng), width=width, color=color,
                          alpha=alpha, kind=kind, region=region))

def glyph(strokes, cx, cy, r, h, color, rng, width=2.0, alpha=1.0, kind="pencil", region=0):
    shape = h % 8
    if shape == 0:
        M(strokes, arc_pts(cx, cy, r, 0, 360, n=16, ry=r * 0.78), rng, width, color, alpha, kind, region)
    elif shape == 1:
        M(strokes, [(cx-r, cy-r*0.7), (cx+r, cy-r*0.7), (cx+r, cy+r*0.7), (cx-r, cy+r*0.7), (cx-r, cy-r*0.7)], rng, width, color, alpha, kind, region)
    elif shape == 2:
        M(strokes, [(cx-r, cy), (cx+r, cy)], rng, width, color, alpha, kind, region)
        M(strokes, [(cx, cy-r*0.8), (cx, cy+r*0.8)], rng, width, color, alpha, kind, region)
    elif shape == 3:
        pts = [(cx - r + 2 * r * k/12, cy + r * 0.45 * math.sin(k / 12 * math.pi * 2)) for k in range(13)]
        M(strokes, pts, rng, width, color, alpha, kind, region)
    elif shape == 4:
        M(strokes, [(cx, cy-r*0.9), (cx+r, cy+r*0.7), (cx-r, cy+r*0.7), (cx, cy-r*0.9)], rng, width, color, alpha, kind, region)
    elif shape == 5:
        pts = []
        for k in range(17):
            f = k / 16; a = f * math.pi * 4; rr = r * (0.15 + 0.85 * f)
            pts.append((cx + rr * math.cos(a), cy + rr * 0.75 * math.sin(a)))
        M(strokes, pts, rng, width, color, alpha, kind, region)
    elif shape == 6:
        M(strokes, [(cx-r*0.85, cy-r*0.65), (cx+r*0.85, cy+r*0.65)], rng, width, color, alpha, kind, region)
        M(strokes, [(cx-r*0.85, cy+r*0.65), (cx+r*0.85, cy-r*0.65)], rng, width, color, alpha, kind, region)
    else:
        M(strokes, arc_pts(cx, cy, r, 200, 520, n=12, ry=r*0.8), rng, width, color, alpha, kind, region)
        M(strokes, arc_pts(cx, cy, r*0.3, 0, 360, n=10, ry=r*0.3), rng, width + 0.4, color, alpha, kind, region)

# ------------------------------------------------------- combination doodles (EE 1311 structures)
def combined_doodle(cx, cy, layer, color, ch, words, sources_xy, rng, region):
    """Layer-graded combination: sticky note (L1-2), framed note (L3-4),
    panel architecture (L>=5). Returns (strokes, fills). The white fill
    is an instant action at the note's alpha — graded obscuring."""
    a = alpha_of(layer)
    w = 74.0 * (1 + 0.30 * (layer - 1))
    hgt = 52.0 * (1 + 0.30 * (layer - 1))
    st = []
    x0, y0, x1, y1 = cx - w/2, cy - hgt/2, cx + w/2, cy + hgt/2
    fills = [{"rect": (x0 + 2, y0 + 2, x1 - 2, y1 - 2), "alpha": a,
              "color": (255, 255, 255), "region": region}]
    M(st, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], rng, 2.4, color, a, "marker", region)
    if layer >= 3:
        o = 9.0
        M(st, [(x0-o, y0-o), (x1+o, y0-o), (x1+o, y1+o), (x0-o, y1+o), (x0-o, y0-o)],
          rng, 1.8, color, a, "marker", region)
        bl = 14.0
        for (bx, by, dx, dy) in [(x0-o, y0-o, 1, 1), (x1+o, y0-o, -1, 1),
                                 (x1+o, y1+o, -1, -1), (x0-o, y1+o, 1, -1)]:
            M(st, [(bx + dx*bl, by), (bx, by), (bx, by + dy*bl)], rng, 2.6, color, a, "marker", region)
    if layer >= 5:
        # header rule + context glyph row (the combined context, drawn)
        M(st, [(x0, y0 + 20), (x1, y0 + 20)], rng, 1.6, color, a, "marker", region)
        gw = words[:3]
        for j, wd in enumerate(gw):
            wh = int(hashlib.sha256(("ctx:" + wd).encode()).hexdigest()[:8], 16)
            glyph(st, cx + (j - (len(gw) - 1) / 2.0) * 30.0, y0 + 10.0, 5.5,
                  wh, color, rng, width=1.6, alpha=a, kind="marker", region=region)
        # faint connectors back to the sources this structure subsumes
        for (sx, sy) in sources_xy:
            M(st, [(cx, cy), (sx, sy)], rng, 1.0, GREY, 0.25, "marker", region)
        glyph(st, cx, cy + 9.0, 13.0 * (1 + 0.30 * (layer - 1)), ch, color, rng,
              width=2.4, alpha=a, kind="marker", region=region)
    else:
        glyph(st, cx, cy, 13.0 * (1 + 0.30 * (layer - 1)), ch, color, rng,
              width=2.4, alpha=a, kind="marker", region=region)
    return st, fills

def tier_of(layer):
    return "note" if layer <= 2 else ("framed" if layer <= 4 else "panel")

# ------------------------------------------------------- build
with open(TRANSCRIPT) as fh:
    segments = json.load(fh)["segments"]
assert len(segments) == 1114, len(segments)

vecs_words = [sent_vec(s["text"]) for s in segments]
vecs = []
for i, (v, wds) in enumerate(vecs_words):
    if v is None:
        v = vecs[i-1] if i else vecs_words[i+1][0]
    vecs.append(v)

regions, drift_sm = prepass_regions(segments, vecs)
atlas = load_atlas(ATLAS_PATH)
seg_region = [0] * len(segments)
from collections import Counter
for r in regions:
    for i in range(r["seg_a"], r["seg_b"]):
        seg_region[i] = r["index"]
    r["centroid"] = mean_vec(vecs[r["seg_a"]:r["seg_b"]])
    coord, cov = merge_coordinate([segments[i]["text"] for i in range(r["seg_a"], r["seg_b"])], atlas)
    r["coord"] = coord; r["coord_str"] = fmt_coord(coord); r["coverage"] = cov
    cnt = Counter()
    for i in range(r["seg_a"], r["seg_b"]):
        for w in vecs_words[i][1]:
            cnt[w] += 1
    r["top_words"] = [w for w, _ in cnt.most_common(3)]
    r["topics"] = []; r["visible"] = []; r["combinations"] = 0; r["max_layer"] = 0
    # adaptive per-region projection scale: map 2 sigma of the region's
    # projected offsets to ~500 px (x) / ~235 px (y), factor clamped.
    cgx, cgy = project(r["centroid"])
    dxs = []; dys = []
    for i in range(r["seg_a"], r["seg_b"]):
        gx, gy = project(vecs[i])
        dxs.append(gx - cgx); dys.append(gy - cgy)
    def _factor(ds, target):
        if len(ds) < 2: return 1.9
        mu = sum(ds) / len(ds)
        sd = math.sqrt(sum((d - mu) ** 2 for d in ds) / len(ds))
        if sd < 1e-6: return 1.9
        return min(3.5, max(0.8, target / (2.0 * sd)))
    r["fx"] = _factor(dxs, 500.0); r["fy"] = _factor(dys, 235.0)

def project_region(v, r):
    gx, gy = project(v); cxr, cyr = project(r["centroid"])
    x = 640.0 + (gx - cxr) * r["fx"]
    y = 385.0 + (gy - cyr) * r["fy"]
    return (min(1240.0, max(40.0, x)), min(680.0, max(150.0, y)))

all_strokes = []
instants = []
combination_events = []
captions = []
model_sentences = []
model_combinations = []
CAPTION_LAYER = 3   # EE 1316: nodes at layer >= 3 (drawn width >= ~118 px) get captions
structures_by_layer = {}
total_combinations = 0
global_max_layer = 0

for i, seg in enumerate(segments):
    ri = seg_region[i]
    r = regions[ri]
    v = vecs[i]; words = vecs_words[i][1]
    topics = r["topics"]
    best_t, best_c = -1, -2.0
    for ti, tp in enumerate(topics):
        c = cos(v, tp["centroid"])
        if c > best_c: best_c, best_t = c, ti
    if best_t >= 0 and best_c >= TOPIC_COS:
        tp = topics[best_t]; n = tp["count"]
        tp["sum"] = [tp["sum"][k] + v[k] for k in range(DIM)]
        tp["count"] = n + 1
        nn = math.sqrt(sum(x * x for x in tp["sum"])) or 1.0
        tp["centroid"] = [x / nn for x in tp["sum"]]
        tp["words"].update(words)
        tid = best_t
    else:
        topics.append({"centroid": v[:], "sum": v[:], "count": 1, "words": Counter(words)}); tid = len(topics) - 1
    color = PALETTE[tid % len(PALETTE)]
    x, y = project_region(v, r)
    h = int(hashlib.sha256(seg["text"].encode()).hexdigest()[:8], 16)
    rng = random.Random(SEED + 9000 + i)
    st = []
    glyph(st, x, y, 7.0, h, color, rng, width=2.0, alpha=alpha_of(0), kind="pencil", region=ri)
    t0 = float(seg["start"]); dur = float(seg["end"]) - t0
    t1 = t0 + min(0.8, max(0.2, dur * 0.5))
    t1 = min(t1, r["t_end"] - 0.05)
    if t1 <= t0: t1 = t0 + 0.05
    if t1 >= EP_END: t1 = EP_END - 0.1
    schedule(st, t0, t1); all_strokes += st
    sym = {"vec": v, "x": x, "y": y, "layer": 0, "topic": tid, "words": words[:12]}
    model_sentences.append({"i": i, "t": t0, "text": seg["text"], "region": ri + 1,
                            "topic": tid + 1, "combined_layer": 0})
    visible = r["visible"]
    best_s, best_sc = None, -2.0
    for s in visible:
        c = cos(v, s["vec"])
        if c > best_sc: best_sc, best_s = c, s
    if best_s is not None and best_sc >= COMB_COS:
        cv = [v[k] + best_s["vec"][k] for k in range(DIM)]
        nn = math.sqrt(sum(z * z for z in cv)) or 1.0
        cv = [z / nn for z in cv]
        mx, my = (x + best_s["x"]) / 2, (y + best_s["y"]) / 2
        layer = best_s["layer"] + 1
        r["max_layer"] = max(r["max_layer"], layer)
        global_max_layer = max(global_max_layer, layer)
        ch = int(hashlib.sha256(("comb:" + seg["text"]).encode()).hexdigest()[:8], 16)
        cwords = list(dict.fromkeys(words + best_s["words"]))[:24]
        cst, cfills = combined_doodle(mx, my, layer, color, ch, cwords,
                                      [(x, y), (best_s["x"], best_s["y"])], rng, ri)
        cap_text = None
        if layer >= CAPTION_LAYER:
            shared = [w for w in words if w in best_s["words"]]
            cap_words = shared[:3] if shared else (words[:2] + best_s["words"][:1])[:3]
            cap_text = " ".join(cap_words)
            if cap_text:
                nw = 74.0 * (1 + 0.30 * (layer - 1))
                nh = 52.0 * (1 + 0.30 * (layer - 1))
                cap_w = text_width(cap_text, 11)
                cap_x = min(max(mx - cap_w / 2, 30.0), max(30.0, 1250.0 - cap_w))
                cap_y = my + nh / 2 + 16.0
                if cap_y > 676.0:
                    cap_y = my - nh / 2 - 30.0
                cst += text_strokes(cap_text, cap_x, cap_y, 11, rng, width=1.6,
                                    color=INK, alpha=0.9, kind="pencil", region=ri)
                captions.append([round(min(t0 + 0.1, r["t_end"] - 0.25), 3), layer, ri, cap_text])
        ct0 = min(t0 + 0.1, r["t_end"] - 0.25)
        ct1 = min(ct0 + 0.5, r["t_end"] - 0.05)
        if ct1 <= ct0: ct1 = ct0 + 0.05
        schedule(cst, ct0, ct1); all_strokes += cst
        for f in cfills:
            f["t"] = ct0; instants.append(f)
        visible.remove(best_s)
        visible.append({"vec": cv, "x": mx, "y": my, "layer": layer, "topic": tid, "words": cwords})
        r["combinations"] += 1; total_combinations += 1
        combination_events.append([round(ct0, 3), layer, ri])
        model_sentences[-1]["combined_layer"] = layer
        model_combinations.append({"t": round(ct0, 3), "region": ri + 1, "layer": layer,
                                   "tier": tier_of(layer), "caption": cap_text,
                                   "words": cwords[:8],
                                   "source_layers": [0, best_s["layer"]]})
        structures_by_layer[layer] = structures_by_layer.get(layer, 0) + 1
    else:
        visible.append(sym)

total_topics = sum(len(r["topics"]) for r in regions)

# region headers + page borders (built after the semantic pass: counts known)
for r in regions:
    ri = r["index"]
    rng = random.Random(SEED + 500 + ri)
    ts = r["t_start"]; te = min(ts + 3.0, r["t_end"] - 0.1)
    hs = []
    title = f"REGION {ri+1}" + (" — Crazy Wisdom 452" if ri == 0 else "")
    hs += text_strokes(title, 40, 22, 30, rng, color=INK, alpha=0.9, region=ri,
                       width=4.6, kind="marker")
    line2 = f"{r['coord_str']}  " + " ".join(r["top_words"])
    hs += text_strokes(line2, 40, 62, 17, rng, color=GREY, alpha=0.9, region=ri)
    def mss(t): return f"{int(t//60)}m{int(t%60):02d}s"
    line3 = (f"{mss(r['t_start'])}-{mss(r['t_end'])} · {r['seg_b']-r['seg_a']} sentences · "
             f"{len(r['topics'])} topics · {r['combinations']} combinations")
    hs += text_strokes(line3, 40, 88, 14, rng, color=GREY, alpha=0.85, region=ri)
    M(hs, [(24, 118), (1256, 118), (1256, 696), (24, 696), (24, 118)], rng,
      2.0, INK, 0.8, "pencil", ri)
    schedule(hs, ts + 0.05, max(te, ts + 0.1), speed=2400.0)
    all_strokes += hs

all_strokes.sort(key=lambda s: s.t0)
instants.sort(key=lambda f: f["t"])

# stroke activity bins (0.1 s) for the audio layer
NB = int(EP_END * 10) + 1
act_pencil = [0.0] * NB; act_marker = [0.0] * NB
for s in all_strokes:
    if s.t0 is None: continue
    arr = act_pencil if s.kind == "pencil" else act_marker
    a = int(s.t0 * 10); b = int(min(s.t1, EP_END) * 10)
    for bi in range(a, b + 1):
        lo = max(s.t0, bi / 10); hi = min(s.t1, (bi + 1) / 10)
        if hi > lo: arr[bi] += hi - lo

# ------------------------------------------------------- render
inks = [Image.new("RGBA", (W, H), (0, 0, 0, 0)) for _ in regions]
def flatten(ink):
    fr = Image.new("RGB", (W, H), WHITE)
    fr.paste(ink, (0, 0), ink)
    return fr

def region_at(t):
    for r in regions:
        if r["t_start"] <= t < r["t_end"]:
            return r["index"]
    return regions[-1]["index"] if t >= regions[-1]["t_end"] else 0

region_ends = sorted((r["t_end"], r["index"]) for r in regions)
n_frames = int(FPS * EP_END)
render_ms = []
concat = []
cur_file = None; cur_count = 0
exported = {}
first_page_wall = None
wall0 = time.time()
ptr = 0; iptr = 0; snap_i = 0
active = []

for f in range(n_frames):
    t = f / FPS
    frame_t0 = time.time()
    cur_region = region_at(t)
    while ptr < len(all_strokes) and all_strokes[ptr].t0 <= t:
        active.append(all_strokes[ptr]); ptr += 1
    temps = {}
    def temp_for(alpha):
        ai = max(1, min(255, int(round(alpha * 255))))
        if ai not in temps:
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            temps[ai] = (img, ImageDraw.Draw(img))
        return temps[ai]
    progress = (f == 0)
    pen = None
    still = []
    for s in active:
        frac = 1.0 if t >= s.t1 else (t - s.t0) / (s.t1 - s.t0)
        target = frac * s.total
        if target > s.drawn + 1e-9:
            progress = True
            img, dr = temp_for(s.alpha)
            ai = max(1, min(255, int(round(s.alpha * 255))))
            col = (s.color[0], s.color[1], s.color[2], ai)
            wd = max(1, int(s.width))
            d = s.drawn
            while d < target:
                nd = min(d + 6.0, target)
                p_from, p_to = s.point_at(d), s.point_at(nd)
                dr.line([p_from[0], p_from[1], p_to[0], p_to[1]], fill=col, width=wd)
                for p in (p_from, p_to):
                    rr = s.width / 2
                    dr.ellipse([p[0]-rr, p[1]-rr, p[0]+rr, p[1]+rr], fill=col)
                d = nd
            s.drawn = target
        if s.t0 <= t < s.t1:
            pen = s.point_at(target); still.append(s)
        elif t < s.t1:
            still.append(s)
    active = still
    while iptr < len(instants) and instants[iptr]["t"] <= t:
        ins = instants[iptr]; iptr += 1
        img, dr = temp_for(ins["alpha"])
        ai = max(1, min(255, int(round(ins["alpha"] * 255))))
        dr.rectangle(ins["rect"], fill=(ins["color"][0], ins["color"][1], ins["color"][2], ai))
        progress = True
    for ai in sorted(temps):
        inks[cur_region].alpha_composite(temps[ai][0])
    while snap_i < len(region_ends) and t >= region_ends[snap_i][0]:
        ri = region_ends[snap_i][1]
        name = f"R{ri+1:02d}"
        flatten(inks[ri]).save(os.path.join(PAGES, f"page-{name}.png"))
        exported[name] = time.time() - wall0
        if first_page_wall is None:
            first_page_wall = exported[name]
        snap_i += 1
    if progress:
        frame = flatten(inks[cur_region])
        if pen is not None:
            fd = ImageDraw.Draw(frame, "RGBA")
            fd.polygon([(pen[0], pen[1]-11), (pen[0]+8, pen[1]),
                        (pen[0], pen[1]+11), (pen[0]-8, pen[1])], fill=INK)
        fname = f"f{len(concat):05d}.png"
        frame.save(os.path.join(FRAMES, fname), compress_level=1)
        render_ms.append((time.time() - frame_t0) * 1000.0)
        if cur_file is not None:
            concat.append((cur_file, cur_count))
        cur_file, cur_count = fname, 1
    else:
        cur_count += 1
    if f % 5000 == 0:
        print(f"frame {f}/{n_frames} t={t:.0f}s rendered={len(render_ms)} "
              f"pages={len(exported)} wall={time.time()-wall0:.0f}s", flush=True)

if cur_file is not None:
    concat.append((cur_file, cur_count))
with open(os.path.join(RUN, "concat.txt"), "w") as fh:
    for fname, cnt in concat:
        fh.write(f"file 'frames/{fname}'\n")
        fh.write(f"duration {cnt / FPS:.6f}\n")
    fh.write(f"file 'frames/{concat[-1][0]}'\n")

# whole-episode surface: montage of the region pages, captioned with coordinates
mont = Image.new("RGB", (W, H), WHITE)
md = ImageDraw.Draw(mont)
rngm = random.Random(SEED + 777)
cap_ts = text_strokes("Crazy Wisdom 452 — the whole episode, region by region", 24, 14, 24, rngm, color=INK,
                      width=4.2, kind="marker")
for s in cap_ts:
    if len(s.pts) >= 2:
        md.line([(p[0], p[1]) for p in s.pts], fill=s.color, width=max(1, int(s.width)))
cols = 5
rows = math.ceil(len(regions) / cols)
cell_w, cell_h = 248, 139
pitch_y = cell_h + 46
y_base = 58
for idx, r in enumerate(regions):
    thumb = flatten(inks[idx]).resize((cell_w, cell_h))
    x0 = 8 + (idx % cols) * (cell_w + 6)
    y0 = y_base + (idx // cols) * pitch_y
    mont.paste(thumb, (x0, y0))
    md.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], outline=INK, width=1)
    cap = text_strokes(f"R{idx+1} {r['coord_str']}", x0 + 2, y0 + cell_h + 6, 11, rngm, color=GREY)
    for s in cap:
        if len(s.pts) >= 2:
            md.line([(p[0], p[1]) for p in s.pts], fill=s.color, width=1)
mont.save(os.path.join(PAGES, "page-FINAL.png"))
exported["FINAL"] = time.time() - wall0

wall = time.time() - wall0

# ------------------------------------------------------- the phext deliverable
# The world model as a .phext: an index scroll at the episode's fabric
# coordinate (1.25.1/1.1.452/1.1.1, per CATALOGUE.md) and one scroll per
# region AT the region's multiversal phext coordinate, carrying its
# sentences, topics, combinations, layers and captions. Delimiter
# hierarchy per libphext / parse_phext.py (highest -> lowest):
# 0x01 library, 0x1F shelf, 0x1E series, 0x1D collection, 0x1C volume,
# 0x1A book, 0x19 chapter, 0x18 section, 0x17 scroll.
DELIMS = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]
DELIM_SET = set(DELIMS)

def sanitize(text):
    return "".join(ch for ch in text if ord(ch) not in DELIM_SET and not (ord(ch) < 0x09))

def build_phext(path):
    def mss(t): return f"{int(t//60)}m{int(t%60):02d}s"
    scrolls = {}
    region_lines = []
    for r in regions:
        region_lines.append(
            f"R{r['index']+1} -> {r['coord_str']} — {mss(r['t_start'])}-{mss(r['t_end'])} · "
            f"{r['seg_b']-r['seg_a']} sentences · top words: {', '.join(r['top_words'])}")
    index_text = "\n".join([
        "Crazy Wisdom #452 — world model (Session 1R3)",
        "",
        "Episode #452 \"Text as Interface: Rethinking Human-Computer Symbiosis\" (Will's first",
        "appearance, 2025-04-14), blended into a world model by the doodle practice programme",
        "(task 22.6.12/9.7.14/7.6.9) and stored here as a phext: this index scroll sits at the",
        "episode's fabric coordinate; each region of the conversation is a scroll at its own",
        "multiversal phext coordinate (Singular atlas merge of the region's distinct words).",
        "",
        f"Method: prepass semantic regions (windowed centroid drift, W={PRE_W} sentences,",
        f"prominence >= {PRE_PROM}, min separation {PRE_MIN_SEP}, max region {PRE_MAX_LEN:.0f}s) ->",
        f"{len(regions)} regions; sentences at holographic positions; topics discovered inside",
        f"regions (cosine >= {TOPIC_COS}); combinations at cosine >= {COMB_COS} print new doodles",
        "over their sources, layers graded by alpha(L)=min(1,0.38+0.13L) and size 1+0.30L;",
        "captions on nodes at layer >= 3 (EE 1316). Companion film: cw452-session-01r3.mp4",
        "(15 fps, original audio + pencil/marker noise + sticky-note effects).",
        "",
        f"Session totals: {len(segments)} sentences · {total_topics} topics · "
        f"{total_combinations} combinations · max layer {global_max_layer} · "
        f"{len(captions)} captions.",
        "",
        "REGION MAP",
        *region_lines,
    ])
    scrolls[(1, 25, 1, 1, 1, 452, 1, 1, 1)] = index_text
    for r in regions:
        ri = r["index"]
        lines = [
            f"REGION {ri+1} — Crazy Wisdom #452 \"Text as Interface\"",
            f"coordinate {r['coord_str']} (multiversal phext: Singular atlas merge of this "
            f"region's {r['coverage']['distinct_words']} distinct words — {r['coverage']['cyoa']} "
            f"placed from CYOA, {r['coverage']['home']} at home, {r['coverage']['far']} at the far corner)",
            f"span {mss(r['t_start'])}-{mss(r['t_end'])} ({r['t_start']:.1f}s-{r['t_end']:.1f}s) · "
            f"{r['seg_b']-r['seg_a']} sentences · {len(r['topics'])} topics · "
            f"{r['combinations']} combinations · max layer {r['max_layer']} · "
            f"{len(r['visible'])} symbols visible at region end",
            f"top words: {', '.join(r['top_words'])}",
            f"projection scale: fx={r['fx']:.2f} fy={r['fy']:.2f} (per-region recentred holographic projection)",
            "",
            "TOPICS",
        ]
        for tid, tp in enumerate(r["topics"]):
            tw = ", ".join(w for w, _ in tp["words"].most_common(3))
            lines.append(f"T{tid+1} ({tp['count']} sentences) — {tw}")
        lines += ["", "COMBINATIONS (arrival order)"]
        rcombs = [c for c in model_combinations if c["region"] == ri + 1]
        if not rcombs:
            lines.append("(none)")
        for c in rcombs:
            cap = f" — caption: \"{c['caption']}\"" if c["caption"] else ""
            lines.append(f"[t={c['t']:.1f}s] layer {c['layer']} {c['tier']}{cap} — "
                         f"context: {' '.join(c['words'])}")
        lines += ["", "SENTENCES (episode order)"]
        for ms in model_sentences:
            if ms["region"] != ri + 1:
                continue
            comb = f" · combined -> layer {ms['combined_layer']}" if ms["combined_layer"] else ""
            lines.append(f"[{ms['t']:.1f}s · T{ms['topic']}{comb}] {sanitize(ms['text'])}")
        scrolls[r["coord"]] = "\n".join(lines)
    assert len(scrolls) == len(regions) + 1, "coordinate collision among scroll targets"
    order = sorted(scrolls.keys())
    out = bytearray()
    cur = [1] * 9
    for coord in order:
        C = list(coord)
        L = next(i for i in range(9) if C[i] != cur[i])
        assert C[L] > cur[L], (coord, cur)
        out += bytes([DELIMS[L]]) * (C[L] - cur[L])
        cur[L] = C[L]
        for j in range(L + 1, 9):
            cur[j] = 1
        for l in range(L + 1, 9):
            if C[l] > cur[l]:
                out += bytes([DELIMS[l]]) * (C[l] - cur[l])
                cur[l] = C[l]
                for j in range(l + 1, 9):
                    cur[j] = 1
        out += scrolls[coord].encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(bytes(out))
    return {"path": os.path.basename(path), "bytes": len(out),
            "scrolls": len(order),
            "sha256": hashlib.sha256(bytes(out)).hexdigest()}

phext_stats = build_phext(os.path.join(RUN, "cw452-session-01r3.phext"))
model_dump = {
    "episode": 452, "session": "1R3",
    "regions": [{"index": r["index"] + 1, "coordinate": r["coord_str"],
                 "t_start": r["t_start"], "t_end": r["t_end"],
                 "sentences": r["seg_b"] - r["seg_a"]} for r in regions],
    "sentences": model_sentences, "combinations": model_combinations,
    "captions": captions, "phext": phext_stats,
}
with open(os.path.join(RUN, "model.json"), "w") as fh:
    json.dump(model_dump, fh, indent=1)
print("phext:", phext_stats)

render_ms.sort()
def pct(p): return render_ms[min(len(render_ms)-1, int(p * len(render_ms)))] if render_ms else 0.0
metrics = {
    "episode": 452, "session": "1R3", "fps": FPS, "episode_runtime_s": EP_END,
    "segments_answered": len(segments),
    "sentences_per_episode_minute": len(segments) / (EP_END / 60.0),
    "prepass": {
        "signal": "windowed centroid drift: 1 - cos(mean vec of previous W sentences, mean vec of next W sentences), smoothed +-2",
        "window_sentences": PRE_W, "prominence": PRE_PROM,
        "min_separation_sentences": PRE_MIN_SEP, "max_region_seconds": PRE_MAX_LEN,
        "regions_found": len(regions),
    },
    "regions": [{
        "index": r["index"] + 1, "seg_a": r["seg_a"], "seg_b": r["seg_b"],
        "sentences": r["seg_b"] - r["seg_a"],
        "t_start": r["t_start"], "t_end": r["t_end"],
        "coordinate": r["coord_str"], "coverage": r["coverage"],
        "top_words": r["top_words"], "topics": len(r["topics"]),
        "scale_x": r["fx"], "scale_y": r["fy"],
        "topic_sizes": sorted([tp["count"] for tp in r["topics"]], reverse=True),
        "combinations": r["combinations"], "max_layer": r["max_layer"],
        "visible_at_end": len(r["visible"]),
        "drift_at_open": r["drift_at_open"],
    } for r in regions],
    "topics_discovered_total": total_topics,
    "topic_threshold_cosine": TOPIC_COS,
    "combination_threshold_cosine": COMB_COS,
    "combinations_formed": total_combinations,
    "combination_events": combination_events,
    "caption_rule_ee1316": "combined symbols at layer >= 3 (drawn note width >= ~118 px under the size law) receive a pencil caption naming their combined context (sources' shared words first, else the arriving sentence's first words + the source's first), set beneath the node (above it near the page foot)",
    "captions": captions,
    "captions_drawn": len(captions),
    "structures_by_layer": {str(k): v for k, v in sorted(structures_by_layer.items())},
    "max_layer": global_max_layer,
    "visible_at_end_total": sum(len(r["visible"]) for r in regions),
    "layer_laws": {
        "alpha": "alpha(L) = min(1, 0.38 + 0.13*L)",
        "size": "size multiplier 1 + 0.30*L on glyph radius; note w/h scale 1 + 0.30*(L-1)",
        "structures": "L1-2 sticky note; L3-4 framed note (double border + corner brackets); L>=5 panel (header context-glyph row + faint connectors to sources)",
    },
    "style_rule_ee1315": "bold text = thick marker pen: region titles width 4.6 kind=marker, montage title width 4.2 kind=marker (single heavy strokes, never doubled/outlined pencil); regular text stays pencil (width 2.2). Audio follows via stroke kind: bold passages render in marker grain.",
    "projection": "per-region recentred: x=640+(cos(v,P_X)-cos(centroid,P_X))*1500*fx, y=385+(cos(v,P_Y)-cos(centroid,P_Y))*950*fy, clamped to [40,1240]x[150,680]; fx/fy adaptive per region (2 sigma of projected offsets -> 500/235 px, factor clamped [0.8,3.5], recorded per region); coord = L2-normalised mean of 128-dim SHA-256 word vectors",
    "activity_bins_pencil": [round(x, 3) for x in act_pencil],
    "activity_bins_marker": [round(x, 3) for x in act_marker],
    "frames_total": n_frames, "frames_rendered": len(render_ms),
    "hold_frames_reused": n_frames - len(render_ms),
    "render_ms_mean": sum(render_ms) / len(render_ms) if render_ms else 0.0,
    "render_ms_p95": pct(0.95),
    "render_ms_max": render_ms[-1] if render_ms else 0.0,
    "render_ms_note": "frame-total cost (stroke increments + alpha composites + save); 1R2 measured copy+save only, so 1R3's figure is the stricter one",
    "frame_budget_ms": 1000.0 / FPS,
    "frames_within_budget_pct": (100.0 * sum(1 for x in render_ms if x <= 1000.0 / FPS)
                                 / len(render_ms)) if render_ms else 0.0,
    "worst_overrun_ms": max(0.0, (render_ms[-1] if render_ms else 0.0) - 1000.0 / FPS),
    "first_page_wall_s": first_page_wall,
    "phext": phext_stats,
    "wall_total_s": wall,
    "pages_exported": len(exported),
    "pages_per_hour": len(exported) / (wall / 3600.0) if wall else 0.0,
    "exported": exported,
}
with open(os.path.join(RUN, "metrics.json"), "w") as fh:
    json.dump(metrics, fh, indent=1)
print(json.dumps({k: v for k, v in metrics.items()
                  if k not in ("activity_bins_pencil", "activity_bins_marker",
                               "combination_events", "regions")}, indent=1))
print("regions:", len(regions), "topics:", total_topics,
      "combinations:", total_combinations, "max_layer:", global_max_layer)
print("RENDER DONE")
