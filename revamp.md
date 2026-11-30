# Revamp — the CW film pass, revoked and accounted

*Filed EE 1644 (2026-11-29), after the wipe it describes. Fixture:
F-CW-4 in the acceptance registry. This article is the pass's
accounting: what it cost, what it made, why every film it made has
been deleted, and the law the next pass runs under.*

## The flaw

Every film the Crazy Wisdom render pass produced attributes its
speakers as **"Will" and "Stewart."** Will Bickford appears on
exactly one episode in the catalogue — #452. On the other
twenty-two completed films, the guest — a different person on every
episode — is drawn, coloured, and named as Will.

Will's words (2026-11-29 23:32–23:34 CST):

> "Critical Flaw in the current render path for
> https://cw.wishnode.net/ — All sessions are detected as 'Will'
> and 'Stewart' — but I only appear on episode 452. We need to
> simply identify each speaker — the person generating the videos
> can provide the speaker list."
>
> "The host is always Stewart — you should consistently identify
> him."
>
> "Only flag people who have been conclusively identified —
> 'Will Bickford' for Episode #452, for example."

## How it shipped

The pipeline's attribution stage did its narrow job: it diarized
each episode into two voices. The surviving outputs say so plainly —
`attribution.json` segments are labeled VOICE A and VOICE B. The
failure is in the naming layer above it. The reference episode,
#452 — the pilot, redone at every method change under the standing
rule — genuinely features Stewart (host) and Will Bickford
(guest). The standing colour canon (violet for Stewart, gold for
Will) and the episode register built around the pilot were applied
to every production as if the cast were a property of the format.
No step in the pipeline ever asked who was actually on an episode:
there was no speaker-list input to give it. So the diarizer's two
voices were baptised with the pilot's two names, 132 episodes deep.

The kept per-episode phexts show the naming in the durable record,
not just the films: "Will" appears 79 times in ep460's phext, 62 in
ep467, 61 in ep464, 57 in ep585, 50 in ep474 — none of those
episodes' guests is Will. Those phexts are kept as inputs, flagged
withdrawn (see below); the films, where the false attribution was
the product, are deleted.

A second, quieter shortfall rode along: even #452's film names its
guest "Will," where the law below requires the conclusive full
name. And the pass's flagship, Session 1R9, never met its own
legibility bar (22 of 31 closing headings cold-readable) — the
callout/displacement law that would close it was still awaiting
Will's ruling when the pass was revoked.

## What the pass cost

### Time

| Span | EE | Wall clock | What ran |
|---|---|---|---|
| Animator practice lineage | 1247–1457 | 2026-11-28 01:28 → 2026-11-29 ~01:54 CST (~24.5 h) | Sessions 1–5 (eps 452, 453, 455, 456, 457) and 1R–1R9 — nine method-change redos of #452 |
| Performance programme | 1575–1589, integrated 1610–1613 | 2026-11-29 afternoon–evening | The 10× pipeline optimization (below) |
| Omega View Explorer | 1575–1625 | 2026-11-29 afternoon–night | The interactive surface that presented the films |
| Catalogue gallery pass | 1544–1636 | 2026-11-29 11:59 → 22:52 CST (~10.7 h) | Census of 132 episodes (#452–#585); the production driver; 23 films listed, 13 episodes in flight at the stop |
| The flaw named | 1643 | 2026-11-29 23:32 CST | Will's report; fixture F-CW-4 filed before any fix |
| The wipe | 1644 | 2026-11-29 23:42 CST | Everything below, deleted |

The work was done by dispatched agents across the fleet and the
hub, in dozens of runs; the records support the EE spans above, and
this article does not invent an agent-hour figure finer than them.

### Compute — and the waste inside it

- The reference renderer made ~62,212 source draws per episode.
- Whisper transcription on the contended hub ran 1,889–1,930 s per
  episode; the same workload on a quiet ranch node measured 158.8 s.
- **Four first-wave renders (453, 455, 456, 457) each burned a full
  3,600 s timeout at 52–65% complete** — the render stage had
  inherited the transcription dispatcher's ceiling. The transcripts
  were checkpointed and reused; the render compute was not
  recoverable. (Manifest run_note, EE 1559.)
- **Two episodes (465, 467) died after transcription** on a
  sort-comparison `TypeError` at render.py:568 — same-timestamp
  events falling through to dict comparison. Fixed EE 1610 with a
  `(t, kind)` key; the fix is real and survives.
- **Eight episodes (476, 478–484) transcribed, then failed** when
  the gallery driver's timeout killed its wrapper and leaked the
  whisper children — a named driver defect, still open.
- **The product job a325839353aa20e4eacbdd61fcc01e12** ran a hub
  whisper for its full 3,600 s and failed at 22:47 CST on a file a
  fleet-class path had transcribed in 155.7 s the same noon.
- The pass's final hours ran into the hub load incident (load
  150.88 on 16 cores) and Will's stop-all at EE ~1636. The load
  discipline and the PEN ears that came out of that night are
  recorded elsewhere; they are consequences of this pass's tail,
  not credits against it.

### What it produced — all of it now deleted

23 completed films were listed in the gallery and served from the
Explorer (2,964,592,679 B in the served store; ≈7.05 GB of
completed-film bytes across every copy — served, work, staging,
session and share encodes), plus 13 episodes in flight, 35 episode
work directories (12.84 GB), and ~5.6 GB of frame caches in the hub
staging trees. The wipe (EE 1644) deleted ≈28 GB across the hub,
the build VM, and the awsbox docroot. The full pre-wipe inventory —
every film with its episode, size, sha256, and render date — is
kept with the task record; the films' inventory is their surviving
record.

## What was real in it

The revocation is of the attribution, not of all the engineering:

- **The performance programme's wins are real and survive.** The
  tier-2 exact-signature frame plan cut per-episode draws from
  62,212 to 11,191 (−82%) with a byte-identical rendition phext on
  the proof episode; the fleet render of ep585 took 108 s;
  end-to-end episode time fell to ~277 s (10.2×). Whisper `-t 12`
  was proven byte-identical before adoption, and parallel
  chunking that changed the words was rejected — the transcript
  feeds the phext, and the words are the product.
- **The census is real**: 132 episodes, #452–#585, with source
  audio and transcript stage records — kept.
- **The transcripts are real**: timestamped transcripts for 35
  episodes on disk, kept as the revamp's inputs. (Their diarized
  voice labels are not names and are no longer treated as any.)
- **The engine, the fast path, the Explorer, and the manifest**
  survive. The manifest's render/qc/gallery stages for the 23
  listed episodes were reset to pending at EE 1644 with the reason
  stamped in; the public Explorer now reports 0 ready shows.

## The speaker law (F-CW-4)

> For any rendered film, every attributed speaker appears on that
> job's provided speaker list; the host is labeled Stewart; any
> speaker not conclusively identified renders UNATTRIBUTED (never
> guessed into a name); episode #452's list is exactly
> {Stewart (host), Will Bickford}. A film attributing any other
> name, or attributing Will to any other episode, FAILS this
> fixture.

Attribution is an input now, not a detection. The person generating
a video provides the speaker list for that production; the pipeline
identifies speakers against the list and nothing else.

## The revamp's terms

Re-renders start from the kept transcripts and source audio. No
film is produced without its production's speaker list on record.
#452 is the first re-run, under the list above. The per-episode
phexts kept from the flawed pass carry a withdrawal flag
(`SPEAKER-LABELS-WITHDRAWN.md` beside them): their baked-in labels
must not be read as attribution by any future pass.

---

*Copyright © 2026 Phext, Inc.*
