# Animator

Draws audio, legibly.

The Animator is a world-model rendition engine. It takes an audio stream — a podcast episode, an interview, any recording with speech — transcribes it, and draws what was said as a living map: every sentence placed at its holographic position, topics gathering inside the conversation's natural regions, ideas combining into structures that grow, caption themselves, and finally print as a film. The film carries the original audio, with the sound of the drawing laid under the voices.

## What a rendition is

- **Transcription → sentences.** The episode's timestamped transcript is the sentence stream — the finest-grained text the audio offers, and the clock the drawing runs against.
- **Holographic positioning.** Each sentence is doodled at an accurate spot: its position is its holographic coordinate — the Singular atlas merge of the sentence's words — projected onto the canvas by a fixed projection. Placement is semantic, never sequential or decorative.
- **Natural semantic regions.** A prepass analyzer reads the whole stream first and finds its natural regions: where the discussion stays in one territory, and where it genuinely moves on. Each region is mapped with multiversal phext — its own coordinate, the atlas merge of its sentences — and drawn on its own page. The film moves region to region as the audio does.
- **Combination layers.** When symbols fall within semantic distance of each other, a new doodle carrying their combined context prints on a layer above them. Merges may cross layers; the working surface is always just what's visible, the top of the stack. Early layers are transparent and overlapping — a palimpsest. Higher layers obscure more and grow larger, because their complexity is higher:
  - opacity α(L) = min(1, 0.38 + 0.13·L)
  - size factor 1 + 0.30·L
  - structures: layers 1–2 are sticky notes; layers 3–4 are framed notes; layer 5 and above are panel architectures — higher-level structures, not just bigger notes.
- **Captions.** A node that grows large enough (layer ≥ 3) earns a caption naming what it is — its combined context rendered as words. Read together, the captions on the final surface should tell you what the discussion is about.
- **Bold is a thick marker pen.** The instruments carry semantic weight: pencil for light work, a thick marker for bold — in the drawing, and in its sound.
- **Two deliverables.** The 15 fps film — original audio, pencil/marker noise keyed to the drawing activity mixed under the voices, a sticky-note effect at every combination — and the phext the run generates: the world model itself, its regions as scrolls at their own coordinates, carrying their sentences, topics, combinations, and captions.

The success criterion is coherence: the final visible surface reads as one coherent vision of what the audio discusses.

## The lineage — Crazy Wisdom #452

The engine was developed as a practice programme against one reference episode: Crazy Wisdom #452, "Text as Interface: Rethinking Human-Computer Symbiosis" (2025-04-14). Each renderer in this repo is one generation of the method. Whenever the method changes, #452 is redone before the catalogue advances, and the new renderer takes its place in the line.

**Session 1 — `draw_cw01.py` (EE 1247).** One page per seed idea: a title page, a page at each of the episode's seed landmarks, margin doodles, a closing web — the seeds treated as separate claims and drawn as separate pages. This run set the latency baseline the programme still measures against: mean render 76.1 ms per frame against the 66.7 ms live budget at 15 fps, only 0.25% of frames inside budget at supersample 2.

**Session 1R — `draw_cw01r.py` (EE 1286).** Sentence detail. The canvas persists across the whole episode and every sentence adds one drawn element — a puzzle piece answering that sentence. The unit of response becomes the sentence rather than the segment, and the picture accumulates instead of resetting per page. The named latency lever lands here and in the runs around it: supersample 2→1, hold-frame reuse, pre-staged glyph outlines.

**Session 1R2 — `draw_cw01r2.py` (EE 1306).** The world model. Sentences settle at their holographic positions; topics are discovered by proximity in that space (66 of them in #452); combinations within semantic distance print new doodles on obscuring layers above their sources — 493 combinations, ten layers deep, the stack working like infinite sticky notes on a 3D printer. What you see at any moment is the top of the stack, and that is the working object.

**Session 1R3 — `draw_cw01r3.py` (EE 1311–1316).** The current method, complete: a prepass analyzer finds 15 natural semantic regions and maps each with multiversal phext; each region accumulates on its own page; layer growth gives transparency below and size, obscurity, and structure above; large nodes caption themselves; bold text is drawn and sounded in thick marker; the audio layer carries the original stream with drawing noise and sticky-note effects; and the run emits its phext as a second deliverable alongside the film. Latency: mean 21.7 ms per frame on a stricter measure than 1R2's, 100% inside the 66.7 ms budget — the full 55-minute episode drawn in about five wall minutes, at roughly eleven times real time.

## Running the current renderer

The renderer runs in a working directory holding its inputs; assembly runs on the same machine (video work is ranch-side in the programme that produced this). The 1R3 run scripts show the shape:

- `go1r3.sh` — starts the render: `draw_cw01r3.py` under Python 3 with Pillow and fontTools.
- `assemble_cw01r3.sh` — builds the effects track with `build_audio_01r3.py`, then assembles the film under a single-writer `flock`: frames concatenated at 15 fps, original episode audio mixed with the effects track, ffprobe and hash verification at the end.
- `file_doodles_01r3.py` — files the run's finished pages into the doodle series with their companion notes.

Inputs are named by environment variables, each defaulting to a file in the working directory:

- `CW_FONT` — the hand's font (default `Emise.ttf`)
- `CW_TRANSCRIPT` — the episode's timestamped transcript (default `transcript.json`)
- `CW_ATLAS` — the Singular atlas the holographic positions merge from (default `atlas.tsv`)

The run writes its metrics as it goes: regions and their coordinates, topics, combinations with their timestamps, the layer laws in force, and the latency figures — everything the film, the audio layer, and the phext deliverable are built from.
