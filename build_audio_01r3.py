#!/usr/bin/env python3
"""Session 1R3 audio layer (PROGRAMME.md amendment EE 1312).

Builds effects.wav in the run dir: light pencil/marker drawing noise
keyed to the renderer's exported stroke-activity bins, plus a
sticky-note placement effect at every combination timestamp from
metrics.json. The original episode audio is NOT touched here —
assembly mixes it with this track (effects under the voices).

Levels (int16 peaks): pencil grain 620 (~-34 dBFS), marker grain 540,
note thock 3400 — sums stay far below clipping; the noise reads as
texture in the pauses and sits under speech.
"""
import array, audioop, json, math, os, random, wave

RUN = os.path.dirname(os.path.abspath(__file__))
SR = 22050
DUR = 3306.0
N = int(SR * DUR)
BIN_S = 0.1
BIN_N = int(SR * BIN_S)

with open(os.path.join(RUN, "metrics.json")) as fh:
    metrics = json.load(fh)
act_p = metrics["activity_bins_pencil"]
act_m = metrics["activity_bins_marker"]
events = metrics["combination_events"]

rng = random.Random(452)
def grain(kind):
    xs = [rng.uniform(-1.0, 1.0) for _ in range(SR)]
    lp = 0.0; out = []
    if kind == "pencil":   # highpassed: bright, scratchy
        for x in xs:
            lp += 0.32 * (x - lp)
            out.append(x - lp)
        peak = 620.0
    else:                  # marker: lowpassed, broad squeak body
        for x in xs:
            lp += 0.16 * (x - lp)
            out.append(lp)
        peak = 540.0
    m = max(abs(v) for v in out) or 1.0
    a = array.array("h", [int(v / m * peak) for v in out])
    return a.tobytes()

grain_p = grain("pencil")
grain_m = grain("marker")

# sticky-note thock: 90 ms pitch-falling thump + 6 ms click
th = []
phase = 0.0
for n in range(int(SR * 0.09)):
    t = n / SR
    f = 170.0 - 85.0 * (t / 0.09)
    phase += 2 * math.pi * f / SR
    val = math.sin(phase) * math.exp(-t / 0.022) * 3400.0
    if t < 0.006:
        val += rng.uniform(-1, 1) * 1400.0 * math.exp(-t / 0.002)
    th.append(int(max(-32767, min(32767, val))))
thock = array.array("h", th).tobytes()

track = bytearray(2 * N)

def add_at(sample_pos, frag):
    pos = sample_pos * 2
    end = pos + len(frag)
    if pos < 0 or end > len(track):
        frag = frag[:max(0, len(track) - pos)]
        end = pos + len(frag)
    if len(frag) == 0:
        return
    old = bytes(track[pos:end])
    track[pos:end] = audioop.add(old, frag, 2)

bins_used = 0
for i in range(min(len(act_p), int(DUR / BIN_S))):
    off = ((i * 997) % (SR - BIN_N)) * 2
    seg_len = BIN_N * 2
    if act_p[i] > 0.03:
        g = min(1.0, act_p[i] / 1.2) * 0.95
        add_at(i * BIN_N, audioop.mul(grain_p[off:off + seg_len], 2, g))
        bins_used += 1
    if act_m[i] > 0.03:
        g = min(1.0, act_m[i] / 1.2) * 0.95
        add_at(i * BIN_N, audioop.mul(grain_m[off:off + seg_len], 2, g))
        bins_used += 1

for (t, layer, region) in events:
    add_at(int(t * SR), thock)

out_path = os.path.join(RUN, "effects.wav")
with wave.open(out_path, "wb") as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes(bytes(track))
peak = audioop.max(bytes(track), 2)
print(f"effects.wav written: {os.path.getsize(out_path)} bytes, "
      f"active bins {bins_used}, note events {len(events)}, peak {peak}")
