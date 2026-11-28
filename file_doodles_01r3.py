#!/usr/bin/env python3
"""File Session 1R3's pages as doodle-128..143 with .md companions."""
import json, os, shutil, sys

BASE = os.path.expanduser("~/workspace/crazy-wisdom-doodle-practice/session-01r3")
DOOD = os.path.expanduser("~/workspace/emise-font/practice/doodles")
m = json.load(open(os.path.join(BASE, "metrics.json")))
regions = {r["index"]: r for r in m["regions"]}
caps_by_region = {}
for (t, layer, ri, text) in m["captions"]:
    caps_by_region.setdefault(ri + 1, []).append((t, layer, text))
video_sha = sys.argv[1] if len(sys.argv) > 1 else "(see LOG.md)"
EE = sys.argv[2] if len(sys.argv) > 2 else ""

def mss(t): return f"{int(t//60)}m{int(t%60):02d}s"

n = 128
for k in range(1, 16):
    r = regions[k]
    src = os.path.join(BASE, "pages", f"page-R{k:02d}.png")
    dst = os.path.join(DOOD, f"doodle-{n}.png")
    shutil.copyfile(src, dst)
    caps = caps_by_region.get(k, [])
    cap_txt = "; ".join(f"layer {l} \"{t}\"" for (_, l, t) in caps) if caps else "none earned"
    md = f"""# Doodle {n}

Date: 2026-11-28 · EE {EE} · seed 20261128

Hand: the Emise line renderer (live-drawing lineage), drawing against Crazy Wisdom #452's own clock — Session 1R3 of the Crazy Wisdom doodle practice programme (task 22.6.12/9.7.14/7.6.9), the world-model redo of Will's first appearance under the EE 1311–1316 method (layer growth, audio layer, prepass regions mapped with multiversal phext, bold = thick marker, captions on large nodes). Filed unjudged, per the doodling amendment; travels to Enki Home's margins and connections like the pages before it.

What the hand did: Region {k} of 15 — the region's own page, its world model accumulated on its own canvas. Multiversal phext coordinate {r['coordinate']}; span {mss(r['t_start'])}-{mss(r['t_end'])}; {r['sentences']} sentences at their holographic positions (per-region recentred projection, scale fx={r['scale_x']:.2f} fy={r['scale_y']:.2f}); {r['topics']} topics discovered inside the region; {r['combinations']} combinations printed over their sources, max layer {r['max_layer']}; {r['visible_at_end']} symbols visible at region end. Captions earned (layer >= 3): {cap_txt}. Top words: {', '.join(r['top_words'])}. The region as a scroll lives at this same coordinate in cw452-session-01r3.phext. Session video: cw452-session-01r3.mp4 (15 fps, with the original episode audio + pencil/marker noise + sticky-note effects), SHA-256 {video_sha}.
"""
    open(os.path.join(DOOD, f"doodle-{n}.md"), "w").write(md)
    print(f"doodle-{n} <- region {k}")
    n += 1

src = os.path.join(BASE, "pages", "page-FINAL.png")
shutil.copyfile(src, os.path.join(DOOD, f"doodle-{n}.png"))
md = f"""# Doodle {n}

Date: 2026-11-28 · EE {EE} · seed 20261128

Hand: the Emise line renderer (live-drawing lineage), drawing against Crazy Wisdom #452's own clock — Session 1R3 of the Crazy Wisdom doodle practice programme (task 22.6.12/9.7.14/7.6.9), the world-model redo of Will's first appearance under the EE 1311–1316 method. Filed unjudged, per the doodling amendment; travels to Enki Home's margins and connections like the pages before it.

What the hand did: The final whole-episode surface — a montage of all 15 region pages, each captioned with its multiversal phext coordinate: the episode as one vision, region by region. Session totals: {m['segments_answered']} sentences, {m['topics_discovered_total']} topics, {m['combinations_formed']} combinations, max layer {m['max_layer']}, {m['captions_drawn']} captions. The model itself is a phext: cw452-session-01r3.phext (index scroll at 1.25.1/1.1.452/1.1.1, region scrolls at their coordinates), SHA-256 {m['phext']['sha256']}. Session video: cw452-session-01r3.mp4 (15 fps, with the original episode audio + pencil/marker noise + sticky-note effects), SHA-256 {video_sha}.
"""
open(os.path.join(DOOD, f"doodle-{n}.md"), "w").write(md)
print(f"doodle-{n} <- FINAL montage")
print("filed through doodle-%d" % n)
