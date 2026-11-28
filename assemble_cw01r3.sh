#!/bin/bash
# CW doodle practice session 1R3: assemble on aletheia-core (ranch-side).
# Video from concat frames; audio = original episode stream + effects
# track (pencil/marker noise + sticky-note effects), mixed under.
set -e
cd ~/cw-doodle-01r3
OUT=cw452-session-01r3.mp4
exec 9>"$OUT.lock"
flock -n 9 || { echo "another assembly is already writing $OUT" >&2; exit 1; }
PY=~/cw-doodle-01/venv/bin/python
$PY build_audio_01r3.py
ffmpeg -y -loglevel error -f concat -safe 0 -i concat.txt \
  -vsync cfr -r 15 -c:v libx264 -pix_fmt yuv420p -crf 20 \
  -movflags +faststart video-only.mp4
ffmpeg -y -loglevel error -i video-only.mp4 -i ep452.mp3 -i effects.wav \
  -filter_complex "[1:a]aresample=44100[vo];[2:a]aresample=44100[fx];[vo][fx]amix=inputs=2:duration=first:normalize=0[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 160k "$OUT"
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,sample_rate,channels \
  "$OUT"
sha256sum "$OUT"
sha256sum "$OUT"
echo "--- original audio levels"
ffmpeg -i ep452.mp3 -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume" || true
echo "--- mixed audio levels"
ffmpeg -i "$OUT" -map 0:a -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume" || true
