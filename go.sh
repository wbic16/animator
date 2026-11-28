#!/bin/bash
# CW doodle practice session 1: render on aletheia-core (ranch-side).
cd ~/cw-doodle-01 || exit 1
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
if python3 -c "import PIL, fontTools" 2>/dev/null; then
  PY=python3
elif [ -x ~/cw-doodle-01/venv/bin/python ]; then
  PY=~/cw-doodle-01/venv/bin/python
else
  python3 -m venv ~/cw-doodle-01/venv 2>/dev/null && \
    ~/cw-doodle-01/venv/bin/pip install -q pillow fonttools && \
    PY=~/cw-doodle-01/venv/bin/python || {
      pip3 install --user --break-system-packages -q pillow fonttools
      PY=python3
    }
fi
echo "using $PY"
CW_FONT=$HOME/cw-doodle-01/Emise.ttf nohup $PY draw_cw01.py > render.log 2>&1 &
echo "render started pid $!"
