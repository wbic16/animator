#!/bin/bash
# CW doodle practice session 1R2: render on aletheia-core (ranch-side).
cd ~/cw-doodle-01r2 || exit 1
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
if [ -x ~/cw-doodle-01/venv/bin/python ]; then
  PY=~/cw-doodle-01/venv/bin/python
elif python3 -c "import PIL, fontTools" 2>/dev/null; then
  PY=python3
else
  echo "no suitable python" >&2; exit 1
fi
echo "using $PY"
CW_FONT=$HOME/cw-doodle-01r2/Emise.ttf CW_TRANSCRIPT=$HOME/cw-doodle-01r2/transcript.json nohup $PY draw_cw01r2.py > render.log 2>&1 &
echo "render started pid $!"
