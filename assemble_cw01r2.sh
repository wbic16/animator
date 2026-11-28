#!/bin/bash
# CW doodle practice session 1R2: assemble on aletheia-core (ranch-side).
set -e
cd ~/cw-doodle-01r2
OUT=cw452-session-01r2.mp4
exec 9>"$OUT.lock"
flock -n 9 || { echo "another assembly is already writing $OUT" >&2; exit 1; }
ffmpeg -y -loglevel error -f concat -safe 0 -i concat.txt \
  -vsync cfr -r 15 -c:v libx264 -pix_fmt yuv420p -crf 20 \
  -movflags +faststart "$OUT"
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames \
  "$OUT"
sha256sum "$OUT"
sha256sum "$OUT"
